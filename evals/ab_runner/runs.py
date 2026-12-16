"""Start one `claude -p` process and collect its trace.

Every model call the runner makes, agent run or judge, goes through
`run_with_retry`, so the timeout, the isolation guard, the retries, the
token handling and the logging are in one place.
"""

from __future__ import annotations

import json
import logging
import os
import re
import signal
import subprocess
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import IO

from evals.ab_runner.trace import Trace, parse_init, read_trace

logger = logging.getLogger(__name__)

TRACE_FILE = "trace.jsonl"
STDERR_FILE = "stderr.log"
REDACTED = "[REDACTED]"
STDERR_TAIL_LINES = 20
PASS_THROUGH_ENV = ("HOME", "PATH", "LANG", "LC_ALL", "TERM", "USER", "SHELL")
RETRY_DELAYS_SECONDS = (60, 120)
RETRIES_BY_STATUS = {"failed": 2, "timeout": 1}
HTTP_UNAUTHORIZED = 401
AUTH_PATTERN = re.compile(r"\b401\b|authentication|invalid.*token", re.I)
USAGE_LIMIT_PATTERN = re.compile(r"usage limit|hit your limit", re.I)


class RunError(Exception):
    """A run could not produce a result."""


class AuthRejectedError(RunError):
    """The sign-in token was refused."""


class UsageLimitError(RunError):
    """The plan's allowance is used up for now."""


class IsolationError(RunError):
    """A run was about to use a memory folder outside the workspace."""


class TokenLeakError(RunError):
    """The token appeared in a run's output; the file was redacted."""


@dataclass(frozen=True)
class Launch:
    """What every run of one invocation shares."""

    claude_bin: str
    token: str
    workspace: Path
    base_env: Mapping[str, str]


@dataclass(frozen=True)
class RunSpec:
    label: str
    prompt: str
    cwd: Path
    config_dir: Path
    out_dir: Path
    model: str
    effort: str | None = None
    allowed_tools: tuple[str, ...] = ()
    memory_dir: Path | None = None
    no_tools: bool = False
    system_prompt: str | None = None
    json_schema: str | None = None
    max_turns: int = 30
    budget_usd: float = 2.0
    timeout_seconds: int = 900


@dataclass(frozen=True)
class RunOutcome:
    trace: Trace
    status: str
    stderr_tail: str


def build_command(spec: RunSpec, claude_bin: str) -> list[str]:
    command = [
        claude_bin,
        "-p",
        spec.prompt,
        "--model",
        spec.model,
        "--permission-mode",
        "dontAsk",
        "--strict-mcp-config",
        "--max-turns",
        str(spec.max_turns),
        "--max-budget-usd",
        str(spec.budget_usd),
        "--output-format",
        "stream-json",
        "--verbose",
        "--no-session-persistence",
    ]
    for flag, value in _optional_flags(spec):
        command += [flag, value]
    if spec.allowed_tools:
        command += ["--allowedTools", *spec.allowed_tools]
    return command


def _optional_flags(spec: RunSpec) -> list[tuple[str, str]]:
    memory = (
        json.dumps({"autoMemoryDirectory": str(spec.memory_dir)})
        if spec.memory_dir
        else None
    )
    candidates = [
        ("--effort", spec.effort),
        ("--settings", memory),
        ("--tools", "" if spec.no_tools else None),
        ("--system-prompt", spec.system_prompt),
        ("--json-schema", spec.json_schema),
    ]
    return [(flag, value) for flag, value in candidates if value is not None]


def build_env(spec: RunSpec, launch: Launch) -> dict[str, str]:
    """A small environment, so nothing from the calling session leaks in."""
    env = {
        key: launch.base_env[key]
        for key in PASS_THROUGH_ENV
        if key in launch.base_env
    }
    env["CLAUDE_CONFIG_DIR"] = str(spec.config_dir)
    env["CLAUDE_CODE_OAUTH_TOKEN"] = launch.token
    return env


def describe(spec: RunSpec, launch: Launch) -> str:
    """The command as text, with the token left out. Used by --dry-run."""
    shown = " ".join(
        _quote(part) for part in build_command(spec, launch.claude_bin)
    )
    return (
        f"# {spec.label}\ncd {spec.cwd} && "
        f"CLAUDE_CONFIG_DIR={spec.config_dir} "
        f"CLAUDE_CODE_OAUTH_TOKEN={REDACTED} {shown}"
    )


def _quote(part: str) -> str:
    return part if re.fullmatch(r"[\w./=:@-]+", part) else json.dumps(part)


def load_finished(spec: RunSpec) -> Trace | None:
    """The trace of an earlier, finished run of this spec, for --resume."""
    path = spec.out_dir / TRACE_FILE
    if not path.exists():
        return None
    trace = read_trace(path)
    return trace if trace.finished else None


def run_with_retry(
    spec: RunSpec,
    launch: Launch,
    sleep: Callable[[float], None] = time.sleep,
) -> Trace:
    """Run a spec until it gives a result or cannot be retried.

    Raises:
        AuthRejectedError, UsageLimitError, IsolationError, TokenLeakError:
            permanent; the caller stops the whole invocation.
        RunError: the run failed after its retries.
    """
    attempt = 0
    while True:
        attempt += 1
        outcome = execute(spec, launch)
        if outcome.status == "ok":
            return outcome.trace
        _raise_if_permanent(spec, outcome)
        if attempt > RETRIES_BY_STATUS[outcome.status]:
            logger.error(
                "run failed: label=%s status=%s attempts=%d stderr=%s",
                spec.label,
                outcome.status,
                attempt,
                outcome.stderr_tail,
            )
            raise RunError(
                f"{spec.label}: {outcome.status} after {attempt} tries"
            )
        delay = RETRY_DELAYS_SECONDS[attempt - 1]
        logger.warning(
            "retrying: label=%s status=%s attempt=%d wait=%ds",
            spec.label,
            outcome.status,
            attempt,
            delay,
        )
        sleep(delay)


def _raise_if_permanent(spec: RunSpec, outcome: RunOutcome) -> None:
    permanent: dict[str, RunError] = {
        "auth": AuthRejectedError(
            "Token rejected. Run `claude setup-token` and save it to the "
            "token file."
        ),
        "usage_limit": UsageLimitError(
            "Allowance limit hit; continue later with --resume."
        ),
        "guard": IsolationError(
            f"{spec.label}: memory folder must be inside the workspace"
        ),
    }
    error = permanent.get(outcome.status)
    if error:
        logger.error(
            "run stopped: label=%s status=%s stderr=%s",
            spec.label,
            outcome.status,
            outcome.stderr_tail,
        )
        raise error


def execute(spec: RunSpec, launch: Launch) -> RunOutcome:
    """Run the process once and classify how it ended."""
    spec.out_dir.mkdir(parents=True, exist_ok=True)
    trace_path = spec.out_dir / TRACE_FILE
    stderr_path = spec.out_dir / STDERR_FILE
    logger.info("run start: label=%s model=%s", spec.label, spec.model)
    started = time.monotonic()
    with trace_path.open("w") as out, stderr_path.open("w") as err:
        guard_ok, timed_out = _run_process(spec, launch, out, err)
    _redact_token((trace_path, stderr_path), launch.token, spec.label)
    trace = read_trace(trace_path)
    tail = _tail(stderr_path)
    status = classify(trace, tail, timed_out, guard_ok)
    logger.info(
        "run end: label=%s status=%s seconds=%.0f cost_usd=%.4f turns=%d "
        "denials=%d",
        spec.label,
        status,
        time.monotonic() - started,
        trace.cost_usd,
        trace.num_turns,
        trace.denial_count,
    )
    return RunOutcome(trace, status, tail)


def _run_process(
    spec: RunSpec, launch: Launch, out: IO[str], err: IO[str]
) -> tuple[bool, bool]:
    """Run the process to its end, under the timeout and the guard.

    Returns:
        Whether the isolation guard held, and whether the run timed out.
    """
    timed_out = threading.Event()
    process = subprocess.Popen(
        build_command(spec, launch.claude_bin),
        cwd=spec.cwd,
        env=build_env(spec, launch),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=err,
        text=True,
        start_new_session=True,
    )
    timer = threading.Timer(
        spec.timeout_seconds, _stop_on_timeout, [process.pid, timed_out]
    )
    timer.start()
    try:
        with process:
            guard_ok = _copy_output(process, out, launch.workspace)
    finally:
        timer.cancel()
    return guard_ok, timed_out.is_set()


def _copy_output(
    process: subprocess.Popen[str], out: IO[str], workspace: Path
) -> bool:
    """Write stdout to the trace file; stop the run if its memory is outside.

    Returns:
        False when the isolation guard stopped the process.
    """
    assert process.stdout is not None
    for line in process.stdout:
        out.write(line)
        init = parse_init(line)
        if init is not None and not _memory_inside(init, workspace):
            _stop_group(process.pid)
            return False
    return True


def _memory_inside(init: dict[str, object], workspace: Path) -> bool:
    paths = init.get("memory_paths") or {}
    memory = paths.get("auto") if isinstance(paths, dict) else None
    if not memory:
        return True
    return Path(str(memory)).resolve().is_relative_to(workspace.resolve())


def _stop_on_timeout(pid: int, timed_out: threading.Event) -> None:
    timed_out.set()
    _stop_group(pid)


def _stop_group(pid: int) -> None:
    """Stop the process this runner started, and its children, by pid."""
    try:
        os.killpg(pid, signal.SIGTERM)
    except ProcessLookupError:
        return


def classify(
    trace: Trace, stderr_tail: str, timed_out: bool, guard_ok: bool
) -> str:
    """Name how a run ended: ok, guard, timeout, auth, usage_limit or failed.

    A run that hit its turn or budget limit still has a result and is `ok`:
    it is graded as it is.
    """
    if not guard_ok:
        return "guard"
    if timed_out:
        return "timeout"
    result = trace.result or {}
    if trace.finished and not result.get("is_error"):
        return "ok"
    return _classify_problem(result, stderr_tail, trace.finished)


def _classify_problem(
    result: dict[str, object], stderr_tail: str, finished: bool
) -> str:
    """Tell a refused token and a used-up allowance from other endings.

    Only the CLI's own error text is read (stderr and the result's error
    message), never the assistant's words, which may mention these terms.
    """
    evidence = f"{stderr_tail}\n{result.get('result') or ''}"
    refused = result.get("api_error_status") == HTTP_UNAUTHORIZED
    if refused or AUTH_PATTERN.search(evidence):
        return "auth"
    if USAGE_LIMIT_PATTERN.search(evidence):
        return "usage_limit"
    return "ok" if finished else "failed"


def _redact_token(paths: tuple[Path, ...], token: str, label: str) -> None:
    leaked = False
    for path in paths:
        text = path.read_text()
        if token in text:
            path.write_text(text.replace(token, REDACTED))
            leaked = True
    if leaked:
        logger.error("token found in output and redacted: label=%s", label)
        raise TokenLeakError(
            f"{label}: the token appeared in the run's output"
        )


def _tail(path: Path) -> str:
    lines = path.read_text().splitlines()
    return "\n".join(lines[-STDERR_TAIL_LINES:])
