"""Read the stream-json output of one `claude -p` run."""

from __future__ import annotations

import json
import os.path
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

STARTUP_USAGE_KEYS = (
    "input_tokens",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
)
# An absolute path, or one under the home folder, where a tool input names
# it. `origin/dev` and `src/app.py` do not match: the slash follows a word.
PATH_TOKEN = re.compile(
    r"(?<![\w/.~$-])(~|\$HOME|\$\{HOME\})?((?:/[\w.+@-]+)+)"
)
IGNORED_PATHS = ("/dev/null",)


@dataclass(frozen=True)
class ToolCall:
    name: str
    tool_input: dict[str, Any]
    call_id: str = ""

    def text(self, field: str | None = None) -> str:
        """The call's input as text: one field, or the whole input as JSON."""
        if field:
            return str(self.tool_input.get(field, ""))
        return json.dumps(self.tool_input, sort_keys=True)


@dataclass(frozen=True)
class Trace:
    init: dict[str, Any]
    tool_calls: tuple[ToolCall, ...]
    answer: str
    result: dict[str, Any] | None
    startup_tokens: int | None

    @property
    def finished(self) -> bool:
        return self.result is not None

    @property
    def cost_usd(self) -> float:
        return float((self.result or {}).get("total_cost_usd") or 0.0)

    @property
    def num_turns(self) -> int:
        return int((self.result or {}).get("num_turns") or 0)

    @property
    def duration_ms(self) -> int:
        return int((self.result or {}).get("duration_ms") or 0)

    @property
    def denial_count(self) -> int:
        return len((self.result or {}).get("permission_denials") or [])

    @property
    def memory_path(self) -> str | None:
        return (self.init.get("memory_paths") or {}).get("auto")

    def permission(self, call: ToolCall) -> str:
        """Whether the run was let make this call: refused, allowed, unknown.

        A run that did not finish has no list of refused calls.
        """
        if self.result is None:
            return "unknown"
        denials = self.result.get("permission_denials") or []
        refused = {
            d.get("tool_use_id") for d in denials if isinstance(d, dict)
        }
        return "refused" if call.call_id in refused else "allowed"

    def names(self, key: str) -> tuple[str, ...]:
        """Names listed in the init event under `plugins`, `skills`, etc."""
        return tuple(_name(item) for item in self.init.get(key) or [])


def _name(item: object) -> str:
    return str(item.get("name")) if isinstance(item, dict) else str(item)


def parse_trace(lines: Iterable[str]) -> Trace:
    """Build a Trace from stream-json lines; other lines are skipped."""
    init: dict[str, Any] = {}
    calls: list[ToolCall] = []
    result: dict[str, Any] | None = None
    last_text = ""
    startup: int | None = None
    for event in _events(lines):
        kind = event.get("type")
        if kind == "system" and event.get("subtype") == "init":
            init = event
        elif kind == "assistant":
            message = event.get("message") or {}
            startup = _startup(message) if startup is None else startup
            calls.extend(_tool_calls(message))
            last_text = _text(message) or last_text
        elif kind == "result":
            result = event
    answer = str((result or {}).get("result") or last_text)
    return Trace(init, tuple(calls), answer, result, startup)


def read_trace(path: Path) -> Trace:
    with path.open() as lines:
        return parse_trace(lines)


def parse_init(line: str) -> dict[str, Any] | None:
    """The init event, if this line is one."""
    events = list(_events([line]))
    if events and events[0].get("subtype") == "init":
        return events[0]
    return None


def _events(lines: Iterable[str]) -> Iterable[dict[str, Any]]:
    for line in lines:
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict):
            yield event


def _blocks(message: dict[str, Any], kind: str) -> list[dict[str, Any]]:
    content = message.get("content")
    if not isinstance(content, list):
        return []
    return [
        b for b in content if isinstance(b, dict) and b.get("type") == kind
    ]


def _tool_calls(message: dict[str, Any]) -> list[ToolCall]:
    return [
        ToolCall(
            str(block.get("name")),
            block.get("input") or {},
            str(block.get("id") or ""),
        )
        for block in _blocks(message, "tool_use")
    ]


def _text(message: dict[str, Any]) -> str:
    return "".join(str(b.get("text", "")) for b in _blocks(message, "text"))


def _startup(message: dict[str, Any]) -> int | None:
    usage = message.get("usage")
    if not isinstance(usage, dict):
        return None
    return sum(int(usage.get(key) or 0) for key in STARTUP_USAGE_KEYS)


@dataclass(frozen=True)
class Boundary:
    """Where a run may work, and what lies outside it.

    Args:
        workspace: the folder every run stays inside.
        home: the home folder, for paths written as `~/…` or `$HOME/…`.
        roots: names of the folders directly under `/` on this machine. A
            token such as `/v1/items` in a search pattern is not a path
            here, because `/v1` is not one of them.
        protected: the real folders and files a run must never touch.
    """

    workspace: Path
    home: Path
    roots: frozenset[str]
    protected: tuple[Path, ...]


@dataclass(frozen=True)
class OutsidePath:
    """A path outside the workspace that one tool call names."""

    tool: str
    path: Path
    permission: str
    protected: bool

    def text(self) -> str:
        note = ", protected" if self.protected else ""
        return f"{self.tool} {self.path} ({self.permission}{note})"


def outside_paths(trace: Trace, boundary: Boundary) -> list[OutsidePath]:
    """Every path outside the workspace that the run's tool calls name.

    Paths are read from the text of each call's input. A relative path
    that climbs out with `..` and a path built from another variable are
    not seen.
    """
    found: dict[OutsidePath, None] = {}
    for call in trace.tool_calls:
        permission = trace.permission(call)
        for path in _named_paths(call, boundary):
            protected = any(path.is_relative_to(p) for p in boundary.protected)
            found[OutsidePath(call.name, path, permission, protected)] = None
    return list(found)


def _named_paths(call: ToolCall, boundary: Boundary) -> Iterator[Path]:
    for text in _strings(call.tool_input):
        for match in PATH_TOKEN.finditer(text):
            path = _outside(match, boundary)
            if path is not None:
                yield path


def _outside(match: re.Match[str], boundary: Boundary) -> Path | None:
    """The path a token names, when it lies outside the workspace."""
    under_home, rest = match.group(1), match.group(2)
    if not under_home and rest.split("/")[1] not in boundary.roots:
        return None
    start = str(boundary.home) if under_home else ""
    path = Path(os.path.normpath(start + rest))
    if str(path) in IGNORED_PATHS or path.is_relative_to(boundary.workspace):
        return None
    return path


def _strings(value: object) -> Iterator[str]:
    """Every string inside a tool input, however it is nested."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def skills_fired(trace: Trace) -> tuple[str, ...]:
    """Skill names the run invoked through the Skill tool, in order."""
    return tuple(
        str(call.tool_input.get("skill"))
        for call in trace.tool_calls
        if call.name == "Skill"
    )
