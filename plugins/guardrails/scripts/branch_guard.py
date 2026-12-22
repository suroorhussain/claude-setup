"""Block git commit, git push and gh pr create that lack a branch guard.

A PreToolUse hook for the Bash tool. It reads the hook input on stdin and
exits 2, with the reason on stderr, when the command runs one of the gated
commands without a branch guard before it in the same && chain:

    [ "$(git branch --show-current)" = "<branch>" ] && git commit ...

The branch may also be a variable set to a literal earlier in the command,
and a guard followed by `|| exit 1` or `|| { ...; exit 1; }` covers every
command after it, because the shell has ended when the branch is wrong.

The hook reads the command text only and never runs git. It can't know
which branch is meant. It makes the caller name that branch in the command,
so the shell checks it at the moment the command runs.

Any failure of the hook itself ends with an exit code other than 2, which
lets the command run. A broken guard must not stop all work.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from typing import TextIO

BLOCK = 2

# A command with none of these words can't hold a gated command.
HINTS = ("commit", "push", "pr")

# Words that may stand before the program name in a simple command.
PREFIX_WORDS = frozenset(
    {
        "sudo",
        "command",
        "builtin",
        "exec",
        "env",
        "nohup",
        "time",
        "if",
        "then",
        "elif",
        "else",
        "while",
        "until",
        "do",
        "{",
        "}",
    }
)
ASSIGNMENT = re.compile(r"[A-Za-z_]\w*=")
GIT_OPTIONS_WITH_VALUE = frozenset(
    {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}
)
GATED_GIT_SUBCOMMANDS = ("commit", "push")
# With one of these the command prints its help and does nothing else.
HELP_FLAGS = frozenset({"--help", "-h"})

HEREDOC = re.compile(
    r"""(?<!<)<<(?!<)(-?)\s*(?:(['"])(.*?)\2|\\?([A-Za-z_][\w.-]*))"""
)
UNESCAPED_BACKTICK = re.compile(r"(?<!\\)`")

BRANCH = (
    r"\$\(\s*git\s+(?:-C\s+\S+\s+)?"
    r"(?:branch\s+--show-current|rev-parse\s+--abbrev-ref\s+HEAD"
    r"|symbolic-ref\s+--short\s+HEAD)\s*\)"
)
BRANCH_SIDE = rf'(?:"{BRANCH}"|{BRANCH})'
# A literal only: a side that holds $ or a backtick compares the branch
# with something computed, which names no branch.
LITERAL_SIDE = r"""(?:"[^"$`\\]*"|'[^']*'|[\w./@+%,-]+)"""
GUARD_PATTERN = (
    rf"(?:\[\[?|test)\s+(?:{BRANCH_SIDE}\s+==?\s+{LITERAL_SIDE}"
    rf"|{LITERAL_SIDE}\s+==?\s+{BRANCH_SIDE})(?:\s+\]\]?)?"
)
GUARD = re.compile(GUARD_PATTERN)
VARIABLE = re.compile(r'"?\$(?:(\w+)|\{(\w+)\})"?')
LITERAL_VALUE = re.compile(r"[\w./@+%,-]*")
# An exit followed by one of these runs in a subshell and ends only that.
SUBSHELL_AFTER = frozenset({"|", "&"})

# Used only on text the scanner can't read, such as an unclosed quote.
FALLBACK_GATED = re.compile(
    r"\bgit\b[^;&|\n]*?\s(commit|push)\b|\bgh\s+pr\s+create\b"
)
FALLBACK_GUARD = re.compile(GUARD_PATTERN + r"\s*&&")

MESSAGE = """\
guardrails: `{gated}` runs here without a branch guard in the same command.
Start the command with the branch you mean to be on, joined with &&:
  [ "$(git branch --show-current)" = "<branch>" ] && <the rest>
On a detached HEAD compare with "". If the checkout is on another branch,
stop and tell the user which one. Don't switch branches yourself, before
the guard or after it fails. The user decides.
"""


class ScanError(ValueError):
    """The text has an unclosed quote, backtick or bracket."""


@dataclass
class SimpleCommand:
    """One command between separators.

    Attributes:
        separator: What came before it: "", "&&", "||", ";", "|", "&"
            or a newline.
        words: Its words as typed, quotes included.
        nested: The text inside each $( ), backtick pair and ( ) it holds.
    """

    separator: str
    words: list[str] = field(default_factory=list)
    nested: list[str] = field(default_factory=list)


def strip_heredocs(text: str) -> str:
    """Remove heredoc bodies, which are data and not commands."""
    kept: list[str] = []
    pending: list[tuple[str, bool]] = []
    for line in text.split("\n"):
        if pending:
            delimiter, strip_tabs = pending[0]
            if (line.lstrip("\t") if strip_tabs else line) == delimiter:
                pending.pop(0)
            continue
        kept.append(line)
        for match in HEREDOC.finditer(line):
            delimiter = match.group(3) or match.group(4) or ""
            pending.append((delimiter, bool(match.group(1))))
    return "\n".join(kept)


def skip_single(text: str, start: int) -> int:
    """Return the index after the single-quoted string that opens at start."""
    end = text.find("'", start + 1)
    if end < 0:
        raise ScanError("unclosed single quote")
    return end + 1


def skip_backtick(text: str, start: int) -> int:
    """Return the index after the backtick pair that opens at start."""
    match = UNESCAPED_BACKTICK.search(text, start + 1)
    if match is None:
        raise ScanError("unclosed backtick")
    return match.end()


def skip_parens(text: str, start: int) -> int:
    """Return the index after the ) that closes the ( at start."""
    depth = 0
    index = start
    while index < len(text):
        char = text[index]
        if char == "\\":
            index += 2
        elif char == "'":
            index = skip_single(text, index)
        elif char == '"':
            index = skip_double(text, index, [])
        elif char == "`":
            index = skip_backtick(text, index)
        else:
            depth += (char == "(") - (char == ")")
            index += 1
            if depth == 0:
                return index
    raise ScanError("unclosed bracket")


def skip_substitution(text: str, start: int, nested: list[str]) -> int:
    """Skip a $( ) or backtick pair that opens at start.

    Args:
        text: The command text.
        start: Index of a $ or a backtick.
        nested: Receives the text inside the substitution.

    Returns:
        The index after the substitution, or 0 when none opens at start.
    """
    if text.startswith("$(", start):
        end = skip_parens(text, start + 1)
        nested.append(text[start + 2 : end - 1])
        return end
    if text[start] == "`":
        end = skip_backtick(text, start)
        nested.append(text[start + 1 : end - 1])
        return end
    return 0


def skip_double(text: str, start: int, nested: list[str]) -> int:
    """Return the index after the double-quoted string that opens at start.

    Command substitutions still run inside double quotes, so their text is
    added to nested.
    """
    index = start + 1
    while index < len(text):
        if text[index] == '"':
            return index + 1
        if text[index] == "\\":
            index += 2
        else:
            index = skip_substitution(text, index, nested) or index + 1
    raise ScanError("unclosed double quote")


class Scanner:
    """Split shell text into simple commands, with quotes respected."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.pos = 0
        self.word = ""
        self.current = SimpleCommand("")
        self.commands: list[SimpleCommand] = []

    def scan(self) -> list[SimpleCommand]:
        """Return the simple commands in the text, in order."""
        while self.pos < len(self.text):
            handler = self._HANDLERS.get(self.text[self.pos])
            if handler is None:
                self._take(self.pos + 1)
            else:
                handler(self)
        self._end_command("")
        return self.commands

    def _take(self, end: int) -> None:
        """Add the text up to end to the current word."""
        self.word += self.text[self.pos : end]
        self.pos = end

    def _end_word(self) -> None:
        if self.word:
            self.current.words.append(self.word)
            self.word = ""

    def _end_command(self, separator: str) -> None:
        self._end_word()
        if self.current.words or self.current.nested:
            self.commands.append(self.current)
            self.current = SimpleCommand(separator)
        elif separator != "\n":
            self.current.separator = separator
        # A newline after && or | continues the chain, so an empty command
        # that ends at a newline keeps the separator it already has.

    def _backslash(self) -> None:
        escaped = self.text[self.pos + 1 : self.pos + 2]
        if escaped != "\n":
            self.word += "\\" + escaped
        self.pos += 2

    def _single_quote(self) -> None:
        self._take(skip_single(self.text, self.pos))

    def _double_quote(self) -> None:
        self._take(skip_double(self.text, self.pos, self.current.nested))

    def _substitution(self) -> None:
        end = skip_substitution(self.text, self.pos, self.current.nested)
        self._take(end or self.pos + 1)

    def _open_paren(self) -> None:
        end = skip_parens(self.text, self.pos)
        self.current.nested.append(self.text[self.pos + 1 : end - 1])
        self._take(end)

    def _close_paren(self) -> None:
        # A ) with no ( before it ends a case pattern.
        self.pos += 1
        self._end_command(";")

    def _space(self) -> None:
        self._end_word()
        self.pos += 1

    def _newline(self) -> None:
        self.pos += 1
        self._end_command("\n")

    def _semicolon(self) -> None:
        self.pos += 1
        self._end_command(";")

    def _ampersand(self) -> None:
        if self.text.startswith("&&", self.pos):
            self.pos += 2
            self._end_command("&&")
        elif self._in_redirection():
            self._take(self.pos + 1)
        else:
            self.pos += 1
            self._end_command("&")

    def _in_redirection(self) -> bool:
        """Say whether the & at pos belongs to 2>&1, <&3 or &>file."""
        after = self.text.startswith("&>", self.pos)
        return after or self.word.endswith((">", "<"))

    def _pipe(self) -> None:
        operator = "||" if self.text.startswith("||", self.pos) else "|"
        self.pos += len(operator)
        if operator == "|" and self.text.startswith("&", self.pos):
            self.pos += 1
        self._end_command(operator)

    def _hash(self) -> None:
        if self.word:
            self._take(self.pos + 1)
            return
        end = self.text.find("\n", self.pos)
        self.pos = len(self.text) if end < 0 else end

    _HANDLERS = {
        "\\": _backslash,
        "'": _single_quote,
        '"': _double_quote,
        "$": _substitution,
        "`": _substitution,
        "(": _open_paren,
        ")": _close_paren,
        " ": _space,
        "\t": _space,
        "\n": _newline,
        ";": _semicolon,
        "&": _ampersand,
        "|": _pipe,
        "#": _hash,
    }


def plain(word: str) -> str:
    """Drop quotes and backslashes, so "git" and \\git read as git."""
    return re.sub(r"""['"\\]""", "", word)


def is_prefix(word: str) -> bool:
    return word in PREFIX_WORDS or ASSIGNMENT.match(word) is not None


def command_words(words: list[str]) -> list[str]:
    """Drop leading assignments and words such as sudo, then and {."""
    index = 0
    while index < len(words) and is_prefix(words[index]):
        index += 1
    return words[index:]


def git_subcommand(words: list[str]) -> str:
    """Return the first word after git that is not a global option."""
    skip_next = False
    for word in words[1:]:
        if skip_next:
            skip_next = False
        elif word in GIT_OPTIONS_WITH_VALUE:
            skip_next = True
        elif not word.startswith("-"):
            return plain(word)
    return ""


def gated_command(words: list[str]) -> str:
    """Name the gated command these words run, or return ""."""
    if not words or HELP_FLAGS.intersection(words):
        return ""
    program = plain(words[0]).rsplit("/", 1)[-1]
    if program == "git":
        subcommand = git_subcommand(words)
        if subcommand in GATED_GIT_SUBCOMMANDS:
            return "git " + subcommand
    arguments = [plain(word) for word in words[1:] if word[:1] != "-"]
    if program == "gh" and arguments[:2] == ["pr", "create"]:
        return "gh pr create"
    return ""


def literal_assignments(words: list[str]) -> dict[str, str | None]:
    """Read a command made only of assignments, such as B=main.

    Returns:
        Each name with its value, or with None when the value is computed
        or holds a space, so the name no longer stands for a literal. An
        empty dict when the command does more than assign.
    """
    if not words or not all(ASSIGNMENT.match(word) for word in words):
        return {}
    values: dict[str, str | None] = {}
    for word in words:
        name, value = word.split("=", 1)
        literal = plain(value)
        values[name] = literal if LITERAL_VALUE.fullmatch(literal) else None
    return values


def resolve(word: str, known: dict[str, str]) -> str:
    """Replace a variable set to a literal with that literal, quoted."""
    match = VARIABLE.fullmatch(word)
    if match is None:
        return word
    name = match.group(1) or match.group(2)
    return f'"{known[name]}"' if name in known else word


def is_guard(words: list[str], known: dict[str, str] | None = None) -> bool:
    """Say whether the words compare the current branch with a literal."""
    resolved = [resolve(word, known or {}) for word in words]
    return GUARD.fullmatch(" ".join(resolved)) is not None


def count_leading(words: list[str], brace: str) -> int:
    count = 0
    while count < len(words) and words[count] == brace:
        count += 1
    return count


class Coverage:
    """Follow which commands of one level of shell text a guard covers.

    Attributes:
        outer: Whether a guard in the enclosing command covers the text.
        known: Variables set to a literal so far, by name.
        chain: Whether a guard earlier in the current && chain covers it.
        held: Whether a guard that ends the shell when it fails came
            earlier. It covers every later command at this level.
    """

    def __init__(self, outer: bool, known: dict[str, str]) -> None:
        self.outer = outer
        self.known = dict(known)
        self.chain = outer
        self.held = False
        self._after_guard = False
        self._exit_ahead = False
        self._group_depth = 0
        self._group_exits = False

    @property
    def covered(self) -> bool:
        return self.chain or self.held

    def visit(self, command: SimpleCommand) -> list[str]:
        """Take the next command and list its gated commands left bare."""
        self._start(command.separator)
        found: list[str] = []
        for inner in command.nested:
            found += unguarded(inner, self.covered, self.known)
        words = command_words(command.words)
        self._track_exit(command, words)
        self._learn(command.words)
        if is_guard(words, self.known):
            self.chain = self._after_guard = True
        elif not self.covered and gated_command(words):
            found.append(gated_command(words))
        return found

    def _start(self, separator: str) -> None:
        if self._exit_ahead:
            self.held = self.held or separator not in SUBSHELL_AFTER
            self._exit_ahead = False
        if separator != "&&":
            self.chain = self.outer

    def _track_exit(self, command: SimpleCommand, words: list[str]) -> None:
        """Note an exit that runs only when the guard before it fails."""
        if self._group_depth:
            self._track_group(command.words, words, command.separator)
        elif self._after_guard and command.separator == "||":
            if command.words[:1] == ["{"]:
                self._group_exits = False
                self._track_group(command.words, words, "")
            elif words[:1] == ["exit"]:
                self._exit_ahead = True
        self._after_guard = False

    def _track_group(
        self, raw: list[str], words: list[str], separator: str
    ) -> None:
        """Follow a { } group after a guard, and whether it always exits."""
        self._group_depth += count_leading(raw, "{")
        top_level = self._group_depth == 1 and separator in ("", ";", "\n")
        if top_level and words[:1] == ["exit"]:
            self._group_exits = True
        closed = count_leading(raw, "}")
        self._group_depth = max(0, self._group_depth - closed)
        if not self._group_depth:
            self._exit_ahead = self._group_exits

    def _learn(self, raw: list[str]) -> None:
        """Remember the variables a plain assignment sets to a literal."""
        for name, value in literal_assignments(raw).items():
            if value is None:
                self.known.pop(name, None)
            else:
                self.known[name] = value


def unguarded(
    text: str, guarded: bool = False, known: dict[str, str] | None = None
) -> list[str]:
    """List the gated commands in the text that no branch guard covers.

    Args:
        text: Shell text with heredoc bodies already removed.
        guarded: Whether a guard in the enclosing command covers the text.
        known: Variables the enclosing command set to a literal, by name.

    Returns:
        The gated commands, such as "git push", in the order they appear.
    """
    coverage = Coverage(guarded, known or {})
    found: list[str] = []
    for command in Scanner(text).scan():
        found += coverage.visit(command)
    return found


def unguarded_by_pattern(text: str) -> list[str]:
    """Do the same check, by pattern, on text the scanner can't read."""
    match = FALLBACK_GATED.search(text)
    if match is None:
        return []
    if FALLBACK_GUARD.search(text, 0, match.start()):
        return []
    subcommand = match.group(1)
    return ["git " + subcommand if subcommand else "gh pr create"]


def check(command: str) -> list[str]:
    """List the gated commands in a Bash command that have no guard."""
    if not any(hint in command for hint in HINTS):
        return []
    text = strip_heredocs(command)
    try:
        return unguarded(text)
    except ScanError:
        return unguarded_by_pattern(text)


def read_command(stream: TextIO) -> str:
    """Return the Bash command in the hook input, or "" when it has none."""
    try:
        payload = json.load(stream)
    except ValueError:
        return ""
    if not isinstance(payload, dict) or payload.get("tool_name") != "Bash":
        return ""
    tool_input = payload.get("tool_input")
    command = tool_input.get("command") if isinstance(tool_input, dict) else ""
    return command if isinstance(command, str) else ""


def main() -> int:
    found = check(read_command(sys.stdin))
    if not found:
        return 0
    sys.stderr.write(MESSAGE.format(gated=found[0]))
    return BLOCK


if __name__ == "__main__":
    sys.exit(main())
