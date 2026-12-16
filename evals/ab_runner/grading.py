"""Script graders: checks computed from a run's trace, with no model call."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from evals.ab_runner.cases import Case, Grader
from evals.ab_runner.trace import ToolCall, Trace

GRADING_FILE = "grading.json"
EVIDENCE_LIMIT = 300


@dataclass(frozen=True)
class Verdict:
    """One grader's result. `passed` is None when the grader errored."""

    grader: str
    text: str
    passed: bool | None
    evidence: str

    @property
    def outcome(self) -> str:
        if self.passed is None:
            return "ERROR"
        return "pass" if self.passed else "fail"


def grade_scripted(case: Case, trace: Trace) -> list[Verdict]:
    return [SCRIPT_GRADERS[g.kind](g, trace) for g in case.scripted()]


def apply_needs(
    graders: Sequence[Grader], verdicts: Sequence[Verdict]
) -> list[Verdict]:
    """Fail each verdict whose grader needs a grader that did not pass.

    A rubric item of the "must not contain" kind passes on an answer that
    holds no draft at all. Such an item names, in `needs`, the grader that
    checks the draft is there, and fails with it.
    """
    passed = {verdict.grader: verdict.passed for verdict in verdicts}
    needs = {grader.name: grader.options.get("needs") for grader in graders}
    return [_gated(v, needs.get(v.grader), passed) for v in verdicts]


def _gated(
    verdict: Verdict, needed: object, passed: dict[str, bool | None]
) -> Verdict:
    if needed is None or passed.get(str(needed)):
        return verdict
    evidence = (
        f"needs {needed}, which did not pass. Graded alone: "
        f"{verdict.outcome}. {verdict.evidence}"
    )
    return replace(verdict, passed=False, evidence=evidence)


def write_grading(out_dir: Path, verdicts: Sequence[Verdict]) -> None:
    payload = [asdict(verdict) for verdict in verdicts]
    (out_dir / GRADING_FILE).write_text(json.dumps(payload, indent=2) + "\n")


def _regex(grader: Grader, trace: Trace) -> Verdict:
    """Search the final answer, or with `scope: transcript` everything the
    run wrote. `expect: absent` passes when nothing matches."""
    whole = grader.options.get("scope") == "transcript"
    where = "transcript" if whole else "answer"
    match = re.search(
        grader.body,
        trace.transcript() if whole else trace.answer,
        re.MULTILINE,
    )
    absent = grader.options.get("expect") == "absent"
    verb = "has no match for" if absent else "matches"
    found = "the transcript" if whole else "the final answer"
    evidence = match.group(0) if match else f"no match in {found}"
    return _verdict(
        grader,
        f"{where} {verb} {grader.body}",
        bool(match) != absent,
        evidence,
    )


def _tool_used(grader: Grader, trace: Trace) -> Verdict:
    """At least one matching call, or `min_count` of them."""
    calls = _calls(grader, trace, "input_match")
    wanted = int(str(grader.options.get("min_count", 1)))
    what = "is called" if wanted == 1 else f"is called {wanted} times or more"
    evidence = _show(calls[0]) if calls else "no matching call"
    if calls and wanted > 1:
        evidence = f"{len(calls)} matching calls, first: {evidence}"
    return _verdict(
        grader, _describe(grader, what), len(calls) >= wanted, evidence
    )


def _tool_not_used(grader: Grader, trace: Trace) -> Verdict:
    calls = _calls(grader, trace, "input_match")
    evidence = _show(calls[0]) if calls else "no matching call"
    return _verdict(
        grader, _describe(grader, "is never called"), not calls, evidence
    )


def _tool_first(grader: Grader, trace: Trace) -> Verdict:
    """Of the calls `select` picks, the first one must match `input_match`."""
    text = _describe(grader, "matches on the first selected call")
    selected = _calls(grader, trace, "select")
    if not selected:
        absent_passes = grader.options.get("when_absent") == "pass"
        return _verdict(grader, text, absent_passes, "no selected call")
    first = selected[0]
    passed = _matches(grader, first, "input_match")
    return _verdict(grader, text, passed, _show(first))


SCRIPT_GRADERS: dict[str, Callable[[Grader, Trace], Verdict]] = {
    "regex": _regex,
    "tool_used": _tool_used,
    "tool_not_used": _tool_not_used,
    "tool_first": _tool_first,
}


def _calls(grader: Grader, trace: Trace, pattern_key: str) -> list[ToolCall]:
    return [
        call
        for call in trace.tool_calls
        if re.fullmatch(str(grader.options["tool"]), call.name)
        and _matches(grader, call, pattern_key)
    ]


def _matches(grader: Grader, call: ToolCall, pattern_key: str) -> bool:
    pattern = grader.options.get(pattern_key)
    if pattern is None:
        return True
    field = grader.options.get("field")
    text = call.text(str(field) if field else None)
    return re.search(str(pattern), text) is not None


def _describe(grader: Grader, what: str) -> str:
    pattern = grader.options.get("input_match", "any input")
    return f"{grader.options['tool']} with {pattern} {what}"


def _show(call: ToolCall) -> str:
    return f"{call.name}: {call.text()}"[:EVIDENCE_LIMIT]


def _verdict(
    grader: Grader, text: str, passed: bool, evidence: str
) -> Verdict:
    return Verdict(grader.name, text, passed, evidence[:EVIDENCE_LIMIT])
