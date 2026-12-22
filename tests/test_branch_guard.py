"""Tests for the guardrails plugin's branch guard hook."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path
from types import ModuleType

REPO = Path(__file__).resolve().parents[1]
PLUGIN = REPO / "plugins" / "guardrails"
SCRIPT = PLUGIN / "scripts" / "branch_guard.py"

GUARD = '[ "$(git branch --show-current)" = "main" ]'


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("branch_guard", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["branch_guard"] = module
    spec.loader.exec_module(module)
    return module


branch_guard = load_script()

# (command, the gated commands the hook reports)
BLOCKED = [
    ('git commit -m "x"', ["git commit"]),
    ("git push", ["git push"]),
    ("git push -u origin HEAD", ["git push"]),
    ("git push --force-with-lease origin a b", ["git push"]),
    ("gh pr create --fill", ["gh pr create"]),
    ("gh pr create", ["gh pr create"]),
    ("git add a && git commit -m x", ["git commit"]),
    ("cd repo && git commit -m x", ["git commit"]),
    ("git commit -m x && git push", ["git commit", "git push"]),
    ("git -C /repo commit -m x", ["git commit"]),
    ("git -c user.name=x commit -m x", ["git commit"]),
    ("git --no-pager push", ["git push"]),
    ("/usr/bin/git push", ["git push"]),
    ('"git" push', ["git push"]),
    ("GIT_EDITOR=true git commit --amend", ["git commit"]),
    ("sudo git push", ["git push"]),
    ("if true; then git commit -m x; fi", ["git commit"]),
    ("x=$(git push 2>&1)", ["git push"]),
    ('echo "$(git push)"', ["git push"]),
    ("echo `git push`", ["git push"]),
    ("(cd repo && git commit -m x)", ["git commit"]),
    ("case $x in a) git push ;; esac", ["git push"]),
    ('git commit -m "it\'s done" && git push', ["git commit", "git push"]),
    ("git commit -F - <<'EOF'\nit's a message\nEOF", ["git commit"]),
    ("git commit -m \"$(cat <<'EOF'\ndon't\nEOF\n)\"", ["git commit"]),
    ("cat > f <<EOF\nx\nEOF\ngit push", ["git push"]),
    ("cat > f <<-EOF\n\tx\n\tEOF\ngit push", ["git push"]),
    # A quoted --help is a message, not the help flag.
    ('git commit -m "--help"', ["git commit"]),
    # Printing the branch is not a check.
    ("git branch --show-current; git commit -m x", ["git commit"]),
    ("git branch --show-current && git commit -m x", ["git commit"]),
    # The guard is there, but the chain to the command is broken.
    (f"{GUARD}; git commit -m x", ["git commit"]),
    (f"{GUARD} || git commit -m x", ["git commit"]),
    (f"{GUARD} && git add a\ngit commit -m x", ["git commit"]),
    (f"{GUARD} && echo ok; git push", ["git push"]),
    (f"{GUARD} && git add a | git push", ["git push"]),
    (f"if {GUARD}; then git commit -m x; fi", ["git commit"]),
    # Comparisons that name no branch.
    (
        '[ "$(git branch --show-current)" = "$(git branch --show-current)" ]'
        " && git commit -m x",
        ["git commit"],
    ),
    ('[ "$(git branch --show-current)" = "$B" ] && git push', ["git push"]),
    (
        "B=$(git branch --show-current) && "
        '[ "$(git branch --show-current)" = "$B" ] && git push',
        ["git push"],
    ),
    (
        "B=main && B=$(cat name) && "
        '[ "$(git branch --show-current)" = "$B" ] && git push',
        ["git push"],
    ),
    (
        'B=main git status && [ "$(git branch --show-current)" = "$B" ]'
        " && git push",
        ["git push"],
    ),
    ("[[ $(git branch --show-current) == * ]] && git push", ["git push"]),
    ('[ "$(git branch --show-current)" != "main" ] && git push', ["git push"]),
    (f"! {GUARD} && git push", ["git push"]),
    ('[ "$(git status)" = "main" ] && git push', ["git push"]),
    # A failed guard that doesn't end the shell covers nothing after it.
    (f"{GUARD} || echo wrong; git push", ["git push"]),
    (f"{GUARD} || {{ echo wrong; }}; git push", ["git push"]),
    (f"{GUARD} || exit 1 | git push", ["git push"]),
    (f"{GUARD} || exit 1 & git push", ["git push"]),
    (
        f"{GUARD} || {{ echo wrong; exit 1; }} | tee log; git push",
        ["git push"],
    ),
    (f"({GUARD} || exit 1); git push", ["git push"]),
    (f"! {GUARD} || exit 1; git push", ["git push"]),
    (f"{GUARD} || {{ git push; exit 1; }}", ["git push"]),
    # Text the scanner can't read falls back to a pattern search.
    ("git commit -m 'oops", ["git commit"]),
    ('gh pr create --title "oops', ["gh pr create"]),
]

PASSED = [
    "ls -la",
    "git status",
    "git log --oneline -3",
    "git stash push -m wip",
    "git commit-tree abc123",
    "git config commit.gpgsign false",
    'git log --grep "git push"',
    'echo "git commit"',
    "echo 'git push'",
    'grep -rn "gh pr create" docs',
    "gh pr view 12",
    "gh pr list",
    "gh pr create --help | grep -E 'head|base'",
    "git push -h 2>&1 | grep -i lease",
    "git commit --help",
    "# git commit -m x",
    "ls # then git push; don't",
    "cat > notes.md <<'EOF'\ngit commit -m x\ngit push\nEOF",
    "python3 - <<'PY'\nprint('git push')\nPY",
    f"{GUARD} && git commit -m x",
    f"{GUARD} && git push -u origin HEAD",
    f"{GUARD} && gh pr create --fill",
    f"{GUARD} && git commit -m x && git push",
    f"cd /repo && {GUARD} && git add a && git commit -m x",
    f"{GUARD} &&\n  git add a &&\n  git commit -m x",
    f"{GUARD} && \\\n  git commit -m x",
    f"{GUARD} && git push 2>&1 | tail -3",
    f"{GUARD} && out=$(git push 2>&1)",
    f"{GUARD} && (cd sub && git commit -m x)",
    f"{GUARD} && git commit -q -F - <<'EOF'\nit's\nEOF\ngit log -1",
    f"{GUARD} && git commit -m \"$(cat <<'EOF'\ndon't\nEOF\n)\"",
    "[ $(git branch --show-current) = main ] && git push",
    '[[ "$(git branch --show-current)" == "feature/x-1" ]] && git push',
    'test "$(git branch --show-current)" = main && git push',
    '[ "main" = "$(git branch --show-current)" ] && git push',
    "[ \"$(git branch --show-current)\" = 'main' ] && git push",
    '[ "$(git rev-parse --abbrev-ref HEAD)" = "main" ] && git push',
    '[ "$(git symbolic-ref --short HEAD)" = "main" ] && git push',
    '[ "$(git branch --show-current)" = "" ] && git commit -m x',
    '[ "$(git -C /repo branch --show-current)" = "main" ]'
    " && git -C /repo commit -m x",
    f"{GUARD} && git commit -m 'oops",
    # A variable set to a literal earlier in the command names the branch.
    'B=main && [ "$(git branch --show-current)" = "$B" ] && git push',
    'B=main; [ "$(git branch --show-current)" = "${B}" ] && git push',
    "B='feature/x-1'\n[ \"$(git branch --show-current)\" = $B ] && git push",
    'B=main && D=src && [ "$(git branch --show-current)" = "$B" ]'
    " && git add -- $D/a && git commit -m x",
    # A failed guard that ends the shell covers everything after it.
    f"{GUARD} || exit 1\ngit commit -m x",
    f"{GUARD} || exit 1; git add a && git commit -m x && git push",
    f"{GUARD} || exit 1 && git push",
    f"{GUARD} || exit 1; out=$(git push 2>&1)",
    f'{GUARD} || {{ echo "on $(git branch --show-current)"; exit 1; }}\n'
    "git commit -m x",
    f"{GUARD} || {{ echo wrong; exit 1; }} && git push",
    f"{GUARD} || {{ echo wrong; exit 1;}} ; git push",
    "cd repo || exit 1\nB=main\n"
    '[ "$(git branch --show-current)" = "$B" ] || { echo wrong; exit 1; }\n'
    "git add a || exit 1\ngit commit -F - <<'EOF' || exit 1\nmsg\nEOF",
]


class CheckTest(unittest.TestCase):
    def test_unguarded_commands_are_reported(self) -> None:
        for command, expected in BLOCKED:
            with self.subTest(command=command):
                self.assertEqual(branch_guard.check(command), expected)

    def test_guarded_and_unrelated_commands_pass(self) -> None:
        for command in PASSED:
            with self.subTest(command=command):
                self.assertEqual(branch_guard.check(command), [])


class StripHeredocsTest(unittest.TestCase):
    def test_body_is_removed_and_the_rest_kept(self) -> None:
        text = "cat <<'EOF' && ls\nbody one\nbody two\nEOF\necho after"
        self.assertEqual(
            branch_guard.strip_heredocs(text),
            "cat <<'EOF' && ls\necho after",
        )

    def test_here_string_is_not_a_heredoc(self) -> None:
        text = "grep x <<< EOF\ngit status"
        self.assertEqual(branch_guard.strip_heredocs(text), text)


class ScannerTest(unittest.TestCase):
    def test_commands_carry_the_separator_before_them(self) -> None:
        commands = branch_guard.Scanner("a && b; c | d\ne || f & g").scan()
        self.assertEqual(
            [(c.separator, c.words) for c in commands],
            [
                ("", ["a"]),
                ("&&", ["b"]),
                (";", ["c"]),
                ("|", ["d"]),
                ("\n", ["e"]),
                ("||", ["f"]),
                ("&", ["g"]),
            ],
        )

    def test_redirections_stay_inside_the_word(self) -> None:
        commands = branch_guard.Scanner("a 2>&1 &>log").scan()
        self.assertEqual(
            [(c.separator, c.words) for c in commands],
            [("", ["a", "2>&1", "&>log"])],
        )


def run_hook(stdin: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", str(SCRIPT)],
        input=stdin,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def hook_input(command: object, tool_name: str = "Bash") -> str:
    return json.dumps(
        {
            "hook_event_name": "PreToolUse",
            "tool_name": tool_name,
            "tool_input": {"command": command},
        }
    )


class HookProcessTest(unittest.TestCase):
    def test_unguarded_commit_exits_2_with_the_reason(self) -> None:
        result = run_hook(hook_input("git commit -m x"))
        self.assertEqual(
            (result.returncode, result.stdout, result.stderr),
            (2, "", branch_guard.MESSAGE.format(gated="git commit")),
        )

    def test_reason_names_the_guard_to_add(self) -> None:
        result = run_hook(hook_input("git push"))
        self.assertIn(
            '[ "$(git branch --show-current)" = "<branch>" ] &&',
            result.stderr,
        )
        self.assertIn("`git push`", result.stderr)

    def test_guarded_commit_exits_0_in_silence(self) -> None:
        result = run_hook(hook_input(f"{GUARD} && git commit -m x"))
        self.assertEqual(
            (result.returncode, result.stdout, result.stderr), (0, "", "")
        )

    def test_input_the_hook_does_not_gate_exits_0(self) -> None:
        inputs = {
            "another tool": hook_input("git commit -m x", tool_name="Write"),
            "not JSON": "git commit -m x",
            "empty": "",
            "a JSON list": '["git commit"]',
            "command is not text": hook_input(["git", "commit"]),
            "no tool input": json.dumps({"tool_name": "Bash"}),
        }
        for label, stdin in inputs.items():
            with self.subTest(label):
                result = run_hook(stdin)
                self.assertEqual(
                    (result.returncode, result.stdout, result.stderr),
                    (0, "", ""),
                )


class PluginFilesTest(unittest.TestCase):
    def test_hook_runs_the_script_for_every_bash_call(self) -> None:
        config = json.loads((PLUGIN / "hooks" / "hooks.json").read_text())
        self.assertEqual(
            config["hooks"],
            {
                "PreToolUse": [
                    {
                        "matcher": "Bash",
                        "hooks": [
                            {
                                "type": "command",
                                "command": "python3",
                                "args": [
                                    "-I",
                                    "${CLAUDE_PLUGIN_ROOT}"
                                    "/scripts/branch_guard.py",
                                ],
                                "timeout": 5,
                            }
                        ],
                    }
                ]
            },
        )
        self.assertTrue(SCRIPT.is_file())

    def test_marketplace_points_at_the_plugin_folder(self) -> None:
        path = REPO / ".claude-plugin" / "marketplace.json"
        marketplace = json.loads(path.read_text())
        sources = {p["name"]: p["source"] for p in marketplace["plugins"]}
        self.assertEqual(sources, {"guardrails": "./plugins/guardrails"})
        manifest = PLUGIN / ".claude-plugin" / "plugin.json"
        name = json.loads(manifest.read_text())["name"]
        self.assertEqual(name, "guardrails")


if __name__ == "__main__":
    unittest.main()
