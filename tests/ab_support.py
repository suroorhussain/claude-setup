"""Shared helpers for the before/after runner's tests.

The tests make no model call: `fake_claude` writes a small executable that
stands in for the `claude` CLI and replays a plan of canned outputs.
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

TOKEN = "test-token-value"


def quiet_logging(test: object) -> None:
    """Silence the runner's log lines for one test and close its log file."""
    logging.disable(logging.CRITICAL)
    test.addCleanup(logging.disable, logging.NOTSET)
    test.addCleanup(_close_root_handlers)


def _close_root_handlers() -> None:
    root = logging.getLogger()
    for handler in list(root.handlers):
        root.removeHandler(handler)
        handler.close()


FAKE_CLAUDE = """#!/usr/bin/env python3
import json, os, sys, time
from pathlib import Path

here = Path(__file__).parent
plan = json.loads((here / "plan.json").read_text())
counter = here / "count"
index = int(counter.read_text()) if counter.exists() else 0
counter.write_text(str(index + 1))
step = plan[min(index, len(plan) - 1)]
argv = sys.argv[1:]
with (here / "calls.jsonl").open("a") as calls:
    record = {"argv": argv, "cwd": os.getcwd(), "env": sorted(os.environ)}
    calls.write(json.dumps(record) + "\\n")
is_judge = "--json-schema" in argv
lines = step.get("judge_lines") if is_judge else step.get("lines")
memory = step.get("memory")
if memory is None and "--settings" in argv:
    settings = json.loads(argv[argv.index("--settings") + 1])
    memory = settings.get("autoMemoryDirectory")
if step.get("init", True):
    init = {"type": "system", "subtype": "init", "model": "fake",
            "memory_paths": {"auto": memory}, "mcp_servers": [],
            "plugins": step.get("plugins", []), "skills": []}
    print(json.dumps(init), flush=True)
for line in lines or []:
    print(json.dumps(line), flush=True)
if step.get("print_token"):
    sys.stderr.write(os.environ.get("CLAUDE_CODE_OAUTH_TOKEN", "") + "\\n")
sys.stderr.write(step.get("stderr", ""))
sys.stderr.flush()
time.sleep(step.get("sleep", 0))
sys.exit(step.get("exit", 0))
"""


def fake_claude(folder: Path, plan: list[dict[str, Any]]) -> Path:
    """Write the stand-in CLI and its plan; returns the executable's path."""
    folder.mkdir(parents=True, exist_ok=True)
    script = folder / "claude"
    script.write_text(FAKE_CLAUDE)
    script.chmod(0o755)
    (folder / "plan.json").write_text(json.dumps(plan))
    return script


def recorded_calls(folder: Path) -> list[dict[str, Any]]:
    path = folder / "calls.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines()]


def init_event(memory: str | None = None, **extra: object) -> dict[str, Any]:
    return {
        "type": "system",
        "subtype": "init",
        "memory_paths": {"auto": memory},
        **extra,
    }


def assistant_text(
    text: str, usage: dict[str, int] | None = None
) -> dict[str, Any]:
    message: dict[str, Any] = {"content": [{"type": "text", "text": text}]}
    if usage:
        message["usage"] = usage
    return {"type": "assistant", "message": message}


def assistant_tool(
    name: str, tool_input: dict[str, Any], call_id: str = ""
) -> dict[str, Any]:
    block = {
        "type": "tool_use",
        "name": name,
        "input": tool_input,
        "id": call_id,
    }
    return {"type": "assistant", "message": {"content": [block]}}


def refusal(call_id: str) -> dict[str, str]:
    """One entry of a result event's `permission_denials`."""
    return {"tool_use_id": call_id}


def result_event(
    answer: str = "done", cost: float = 0.25, **extra: object
) -> dict[str, Any]:
    return {
        "type": "result",
        "subtype": "success",
        "is_error": False,
        "result": answer,
        "total_cost_usd": cost,
        "num_turns": 2,
        "duration_ms": 3000,
        "permission_denials": [],
        **extra,
    }


def as_lines(events: list[dict[str, Any]]) -> list[str]:
    return [json.dumps(event) for event in events]
