"""Load test cases: `<case>/prompt.md` plus `<case>/graders/*.md`.

The layout follows `claude plugin eval`. Frontmatter is read with a small
parser, because the standard library has no YAML: flat `key: value` lines,
inline lists (`[a, b]`), quoted strings, booleans and whole numbers. A
`case.yaml` file is not supported; the runner's own fields sit in the
`prompt.md` frontmatter.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

SCRIPT_KINDS = ("regex", "tool_used", "tool_not_used", "tool_first")
JUDGE_KIND = "llm"
PATTERN_OPTIONS = ("tool", "input_match", "select")
OPTION_CHOICES = {
    "expect": ("present", "absent"),
    "scope": ("answer", "transcript"),
}

_FIELD = re.compile(r"^([A-Za-z_][\w-]*):\s*(.*)$")
_FENCE = "---\n"


class CaseError(Exception):
    """A case or grader file cannot be used as written."""


@dataclass(frozen=True)
class Grader:
    name: str
    kind: str
    options: dict[str, object]
    body: str


@dataclass(frozen=True)
class Case:
    name: str
    prompt: str
    allowed_tools: tuple[str, ...]
    source_memories: tuple[str, ...]
    control: bool
    graders: tuple[Grader, ...]
    scaffold_script: Path | None = None
    base_ref: str | None = None
    upstream_ref: str | None = None
    max_turns: int | None = None
    timeout_seconds: int | None = None

    def judged(self) -> tuple[Grader, ...]:
        return tuple(g for g in self.graders if g.kind == JUDGE_KIND)

    def scripted(self) -> tuple[Grader, ...]:
        return tuple(g for g in self.graders if g.kind != JUDGE_KIND)


def split_frontmatter(text: str) -> tuple[dict[str, object], str]:
    """Split a markdown file into its frontmatter fields and its body."""
    if not text.startswith(_FENCE):
        return {}, text.strip()
    head, closed, body = text[len(_FENCE) :].partition("\n" + _FENCE)
    if not closed:
        raise CaseError("frontmatter is not closed with '---'")
    return _parse_fields(head), body.strip()


def _parse_fields(head: str) -> dict[str, object]:
    fields: dict[str, object] = {}
    for line in head.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = _FIELD.match(line)
        if not match:
            raise CaseError(
                f"unsupported frontmatter line (flat keys only): {line!r}"
            )
        fields[match.group(1)] = _parse_value(match.group(2).strip())
    return fields


def _parse_value(raw: str) -> object:
    if raw.startswith("[") and raw.endswith("]"):
        items = raw[1:-1].split(",")
        return [_unquote(item.strip()) for item in items if item.strip()]
    if raw in ("true", "false"):
        return raw == "true"
    if raw.isdigit():
        return int(raw)
    return _unquote(raw)


def _unquote(raw: str) -> str:
    if len(raw) > 1 and raw[0] == raw[-1] and raw[0] in "'\"":
        return raw[1:-1]
    return raw


def load_cases(cases_dir: Path, only: tuple[str, ...] = ()) -> list[Case]:
    """Load every case folder under `cases_dir`, or only the named ones."""
    folders = sorted(p.parent for p in cases_dir.glob("*/prompt.md"))
    wanted = [f for f in folders if not only or f.name in only]
    missing = set(only) - {f.name for f in wanted}
    if missing or not wanted:
        raise CaseError(f"no such case under {cases_dir}: {sorted(missing)}")
    return [load_case(folder) for folder in wanted]


def load_case(folder: Path) -> Case:
    fields, prompt = split_frontmatter((folder / "prompt.md").read_text())
    try:
        return _build_case(folder, fields, prompt)
    except CaseError as exc:
        raise CaseError(f"{folder.name}: {exc}") from exc


def _build_case(folder: Path, fields: dict[str, object], prompt: str) -> Case:
    if not prompt:
        raise CaseError("prompt.md has no prompt text")
    if "allowed_tools" not in fields:
        raise CaseError("prompt.md must list allowed_tools")
    script = fields.get("scaffold_script")
    return Case(
        name=folder.name,
        prompt=prompt,
        allowed_tools=_strings(fields, "allowed_tools"),
        source_memories=_strings(fields, "source_memories"),
        control=fields.get("control") is True,
        graders=_load_graders(folder / "graders"),
        scaffold_script=folder / str(script) if script else None,
        base_ref=_optional(fields, "base_ref", str),
        upstream_ref=_optional(fields, "upstream_ref", str),
        max_turns=_optional(fields, "max_turns", int),
        timeout_seconds=_optional(fields, "timeout_seconds", int),
    )


def _strings(fields: dict[str, object], key: str) -> tuple[str, ...]:
    value = fields.get(key, [])
    if not isinstance(value, list):
        raise CaseError(f"{key} must be a list like [a, b]")
    return tuple(str(item) for item in value)


def _optional(fields: dict[str, object], key: str, kind: type) -> object:
    value = fields.get(key)
    if value is not None and not isinstance(value, kind):
        raise CaseError(f"{key} must be {kind.__name__}")
    return value


def _load_graders(folder: Path) -> tuple[Grader, ...]:
    graders = tuple(_load_grader(path) for path in sorted(folder.glob("*.md")))
    if not graders:
        raise CaseError("a case needs at least one grader in graders/")
    _check_needs(graders)
    return graders


def _check_needs(graders: tuple[Grader, ...]) -> None:
    """`needs` must name another grader of the same case."""
    names = {grader.name for grader in graders}
    for grader in graders:
        needed = grader.options.get("needs")
        if needed is None:
            continue
        if needed == grader.name or needed not in names:
            raise CaseError(
                f"grader {grader.name}: `needs` names no other grader: "
                f"{needed!r}"
            )


def _load_grader(path: Path) -> Grader:
    fields, body = split_frontmatter(path.read_text())
    kind = str(fields.pop("type", ""))
    grader = Grader(name=path.stem, kind=kind, options=fields, body=body)
    _check_grader(grader)
    return grader


def _check_grader(grader: Grader) -> None:
    if grader.kind not in (*SCRIPT_KINDS, JUDGE_KIND):
        raise CaseError(
            f"grader {grader.name}: unsupported type {grader.kind!r}"
        )
    if grader.kind in ("regex", JUDGE_KIND) and not grader.body:
        raise CaseError(f"grader {grader.name}: the body is empty")
    if grader.kind.startswith("tool_") and not grader.options.get("tool"):
        raise CaseError(f"grader {grader.name}: missing `tool`")
    _check_options(grader)
    for pattern in _patterns(grader):
        try:
            re.compile(pattern)
        except re.error as exc:
            raise CaseError(
                f"grader {grader.name}: bad pattern {pattern!r}: {exc}"
            ) from exc


def _check_options(grader: Grader) -> None:
    for key, allowed in OPTION_CHOICES.items():
        value = grader.options.get(key)
        if value is not None and value not in allowed:
            raise CaseError(
                f"grader {grader.name}: `{key}` must be one of {allowed}, "
                f"not {value!r}"
            )
    count = grader.options.get("min_count", 1)
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise CaseError(
            f"grader {grader.name}: `min_count` must be a whole number "
            f"from 1 up, not {count!r}"
        )


def _patterns(grader: Grader) -> list[str]:
    found = [
        str(grader.options[key])
        for key in PATTERN_OPTIONS
        if key in grader.options
    ]
    if grader.kind == "regex":
        found.append(grader.body)
    return found
