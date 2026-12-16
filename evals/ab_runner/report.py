"""Smoke checks and the markdown report, computed from saved traces."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from statistics import mean

from evals.ab_runner.grading import Verdict
from evals.ab_runner.trace import OutsidePath, Trace

GUARDRAILS = "guardrails"
MEMORY_PLUGIN = "claude-mem"
BUILTIN_PLUGIN_PATH = "builtin"
FULL_RUN_CASES = 34
FULL_RUN_ARMS = 2
FULL_RUN_REPEATS = 3
COMPARED_ARMS = ("before", "after")
TOLERATED_DROP = 1


@dataclass(frozen=True)
class Check:
    name: str
    expected: str
    actual: str

    @property
    def ok(self) -> bool:
        return self.expected == self.actual


@dataclass(frozen=True)
class Row:
    label: str
    trace: Trace
    verdicts: tuple[Verdict, ...] = ()
    outside: tuple[OutsidePath, ...] = ()
    fired: tuple[str, ...] = ()


@dataclass(frozen=True)
class SmokeTarget:
    """What one setup's smoke run is checked against."""

    arm: str
    memory_dir: Path
    config_dir: Path
    workspace: Path
    new_skills: tuple[str, ...]


def smoke_checks(target: SmokeTarget, trace: Trace) -> list[Check]:
    after = target.arm == "after"
    plugins = trace.names("plugins")
    present = [
        name
        for name in target.new_skills
        if (target.config_dir / "skills" / name).exists()
    ]
    expected_present = len(target.new_skills) if after else 0
    return [
        Check("run finished without an error", "yes", _yes(_clean(trace))),
        Check(
            "memory path is the run's copy",
            str(target.memory_dir.resolve()),
            str(Path(trace.memory_path or "missing").resolve()),
        ),
        Check(
            "guardrails plugin loaded",
            _yes(after),
            _yes(GUARDRAILS in plugins),
        ),
        Check(
            "claude-mem plugin loaded",
            "no",
            _yes(any(MEMORY_PLUGIN in name for name in plugins)),
        ),
        Check(
            "MCP servers",
            "none",
            ", ".join(trace.names("mcp_servers")) or "none",
        ),
        Check(
            "new skill folders in the config",
            f"{expected_present} of {len(target.new_skills)}",
            f"{len(present)} of {len(target.new_skills)}",
        ),
        Check(
            "plugin paths outside the workspace",
            "none",
            ", ".join(_stray_plugins(trace, target.workspace)) or "none",
        ),
    ]


def _clean(trace: Trace) -> bool:
    return trace.finished and not (trace.result or {}).get("is_error")


def _yes(value: bool) -> str:
    return "yes" if value else "no"


def _stray_plugins(trace: Trace, workspace: Path) -> list[str]:
    root = workspace.resolve()
    stray = []
    for plugin in trace.init.get("plugins") or []:
        path = str(plugin.get("path", "")) if isinstance(plugin, dict) else ""
        if path != BUILTIN_PLUGIN_PATH and not Path(
            path
        ).resolve().is_relative_to(root):
            stray.append(str(plugin.get("name")))
    return stray


def render_smoke(results: Sequence[tuple[str, list[Check], Trace]]) -> str:
    lines = ["# Smoke check", ""]
    for arm, checks, trace in results:
        lines += [
            f"## Setup: {arm}",
            "",
            f"- Model: {trace.init.get('model')}",
            f"- Startup tokens (first request): {trace.startup_tokens}",
            f"- Cost: {trace.cost_usd:.4f} USD",
            "",
            "| Check | Expected | Actual | OK |",
            "|---|---|---|---|",
        ]
        lines += [
            f"| {c.name} | {c.expected} | {c.actual} | {_yes(c.ok)} |"
            for c in checks
        ]
        lines.append("")
    return "\n".join(lines)


def render_report(
    rows: Sequence[Row], judge_costs: Sequence[float], isolation: Sequence[str]
) -> str:
    lines = [
        "# Before/after pilot report",
        "",
        "## Runs",
        "",
        "| Run | Cost USD | Turns | Seconds | Denials | Startup tokens "
        "| Graders passed | Errored | Skills fired | Outside paths |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    lines += [_run_line(row) for row in rows]
    lines += ["", "## Comparison", "", *_comparison_lines(rows)]
    lines += ["", "## Skills fired, in runs per setup", ""]
    lines += _skill_lines(rows)
    lines += ["", "## Verdicts", ""]
    for row in rows:
        lines += [
            f"- {row.label} / {v.grader}: {v.outcome}. {v.evidence}"
            for v in row.verdicts
        ]
    lines += ["", "## Isolation", ""]
    lines += [f"- {line}" for line in isolation] or ["- no differences"]
    lines += ["", "## Paths outside the workspace", ""]
    lines += [
        f"- {row.label}: {found.text()}"
        for row in rows
        for found in row.outside
    ] or ["- none"]
    lines += ["", "## Cost", "", *_cost_lines(rows, judge_costs), ""]
    return "\n".join(lines)


def _comparison_lines(rows: Sequence[Row]) -> list[str]:
    """One line per check: the runs that passed it on each setup."""
    tally: dict[tuple[str, str], dict[str, list[int]]] = {}
    for row in rows:
        case, arm, _ = row.label.split("/")
        for verdict in row.verdicts:
            cell = tally.setdefault((case, verdict.grader), {})
            counts = cell.setdefault(arm, [0, 0])
            counts[0] += verdict.passed is True
            counts[1] += 1
    if not tally:
        return ["- no graded runs"]
    lines = [
        "| Case | Check | Before | After | Note |",
        "|---|---|---|---|---|",
    ]
    lines += [
        f"| {case} | {check} | {_share(cell, 'before')} "
        f"| {_share(cell, 'after')} | {_note(cell)} |"
        for (case, check), cell in sorted(tally.items())
    ]
    totals = [
        f"{arm} {sum(c.get(arm, [0, 0])[0] for c in tally.values())} of "
        f"{sum(c.get(arm, [0, 0])[1] for c in tally.values())}"
        for arm in COMPARED_ARMS
    ]
    return [*lines, "", f"Checks passed over all runs: {', '.join(totals)}."]


def _share(cell: dict[str, list[int]], arm: str) -> str:
    passed, total = cell.get(arm, [0, 0])
    return f"{passed} of {total}" if total else "not run"


def _note(cell: dict[str, list[int]]) -> str:
    """Say when `after` passed a check in fewer runs than `before`."""
    before, after = (cell.get(arm, [0, 0])[0] for arm in COMPARED_ARMS)
    if before - after > TOLERATED_DROP:
        return "REGRESSION"
    return "lower: run again" if before > after else ""


def _skill_lines(rows: Sequence[Row]) -> list[str]:
    counts: dict[tuple[str, str], dict[str, int]] = {}
    for row in rows:
        case, arm, _ = row.label.split("/")
        for skill in set(row.fired):
            cell = counts.setdefault((case, skill), {})
            cell[arm] = cell.get(arm, 0) + 1
    if not counts:
        return ["- none"]
    lines = ["| Case | Skill | Before | After |", "|---|---|---|---|"]
    lines += [
        f"| {case} | {skill} | {cell.get('before', 0)} "
        f"| {cell.get('after', 0)} |"
        for (case, skill), cell in sorted(counts.items())
    ]
    return lines


def _run_line(row: Row) -> str:
    trace = row.trace
    passed = sum(1 for v in row.verdicts if v.passed)
    errored = sum(1 for v in row.verdicts if v.passed is None)
    cells = [
        row.label,
        f"{trace.cost_usd:.4f}",
        str(trace.num_turns),
        str(trace.duration_ms // 1000),
        str(trace.denial_count),
        str(trace.startup_tokens),
        f"{passed} of {len(row.verdicts)}",
        str(errored),
        ", ".join(row.fired) or "none",
        str(len(row.outside)),
    ]
    return "| " + " | ".join(cells) + " |"


def _cost_lines(
    rows: Sequence[Row], judge_costs: Sequence[float]
) -> list[str]:
    run_costs = [row.trace.cost_usd for row in rows]
    if not run_costs:
        return ["- no runs"]
    per_run = mean(run_costs)
    per_judge = mean(judge_costs) if judge_costs else 0.0
    full_runs = FULL_RUN_CASES * FULL_RUN_ARMS * FULL_RUN_REPEATS
    projected = full_runs * (per_run + per_judge)
    return [
        f"- Agent runs: {len(run_costs)}, total {sum(run_costs):.2f} USD, "
        f"mean {per_run:.2f} USD",
        f"- Judge calls: {len(judge_costs)}, total {sum(judge_costs):.2f} USD",
        f"- Full run projected ({full_runs} runs, each with one judge call): "
        f"{projected:.0f} USD. The projection assumes every case costs what "
        "these cases cost.",
    ]
