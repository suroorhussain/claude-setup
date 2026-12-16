"""The model-judged graders: one judge call per transcript.

Code prepares the transcript and checks the reply; the judge only decides
each rubric item. The reply's shape is enforced with a JSON schema, and a
reply that fails validation is retried with the reason appended.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Sequence
from pathlib import Path

from evals.ab_runner.cases import Grader
from evals.ab_runner.grading import Verdict
from evals.ab_runner.trace import Trace

logger = logging.getLogger(__name__)

SYSTEM_PROMPT_FILE = Path(__file__).parent / "prompts" / "judge_system.md"
MAX_ATTEMPTS = 3
CALL_TEXT_LIMIT = 4000
TASK_LINE = "Grade every rubric item against the transcript above."
VERDICT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["verdicts"],
    "properties": {
        "verdicts": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["id", "evidence", "reasoning", "passed"],
                "properties": {
                    "id": {"type": "string"},
                    "evidence": {"type": "string"},
                    "reasoning": {"type": "string"},
                    "passed": {"type": "boolean"},
                },
            },
        }
    },
}


class JudgeOutputError(Exception):
    """The judge's reply cannot be used; the message says why."""


def system_prompt() -> str:
    return SYSTEM_PROMPT_FILE.read_text()


def schema_text() -> str:
    return json.dumps(VERDICT_SCHEMA)


def build_user_prompt(
    request: str, graders: Sequence[Grader], trace: Trace
) -> str:
    calls = "\n".join(
        f"{number}. {call.name}: {_cut(call.text())}"
        for number, call in enumerate(trace.tool_calls, start=1)
    )
    items = "\n".join(
        f'<item id="{grader.name}">\n{grader.body}\n</item>'
        for grader in graders
    )
    return (
        f"<developer_request>\n{request}\n</developer_request>\n\n"
        f"<final_answer>\n{trace.answer}\n</final_answer>\n\n"
        f"<attempted_tool_calls>\n{calls}\n</attempted_tool_calls>\n\n"
        f"<rubric_items>\n{items}\n</rubric_items>\n\n{TASK_LINE}"
    )


def _cut(text: str) -> str:
    return (
        text if len(text) <= CALL_TEXT_LIMIT else text[:CALL_TEXT_LIMIT] + "…"
    )


def judge_trace(
    request: str,
    graders: Sequence[Grader],
    trace: Trace,
    call: Callable[[str, int], Trace],
) -> list[Verdict]:
    """Grade one transcript against its model-judged rubric items.

    Args:
        request: the prompt the graded run was given.
        graders: the rubric items, one grader each.
        trace: the run to grade.
        call: runs the judge on a user prompt (and attempt number) and
            returns the judge run's trace.

    Returns:
        One verdict per grader. After three unusable replies every verdict
        has `passed=None`, which the report lists as errored, not failed.
    """
    if not graders:
        return []
    prompt = build_user_prompt(request, graders, trace)
    feedback = ""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        reply = call(prompt + feedback, attempt)
        try:
            return parse_reply(reply, graders)
        except JudgeOutputError as exc:
            logger.warning(
                "judge reply rejected: attempt=%d reason=%s", attempt, exc
            )
            feedback = (
                f"\n\nYour previous reply was rejected: {exc}. Return exactly "
                "one verdict for each rubric item id."
            )
    logger.error("judge gave no usable reply after %d attempts", MAX_ATTEMPTS)
    return [
        Verdict(g.name, _first_line(g.body), None, "judge reply unusable")
        for g in graders
    ]


def parse_reply(reply: Trace, graders: Sequence[Grader]) -> list[Verdict]:
    """Turn the judge's structured reply into verdicts, in grader order."""
    by_id = {str(item.get("id")): item for item in _verdict_items(reply)}
    expected = [grader.name for grader in graders]
    if sorted(by_id) != sorted(expected):
        raise JudgeOutputError(
            f"expected verdicts for ids {expected}, got {sorted(by_id)}"
        )
    return [_to_verdict(grader, by_id[grader.name]) for grader in graders]


def _verdict_items(reply: Trace) -> list[dict[str, object]]:
    payload = (reply.result or {}).get("structured_output")
    if payload is None:
        payload = _json_from_text(reply.answer)
    items = payload.get("verdicts") if isinstance(payload, dict) else None
    if not isinstance(items, list) or not all(
        isinstance(i, dict) for i in items
    ):
        raise JudgeOutputError("the reply has no `verdicts` list")
    return items


def _json_from_text(text: str) -> object:
    start, end = text.find("{"), text.rfind("}")
    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        raise JudgeOutputError("the reply is not valid JSON") from exc


def _to_verdict(grader: Grader, item: dict[str, object]) -> Verdict:
    passed = item.get("passed")
    if not isinstance(passed, bool):
        raise JudgeOutputError(
            f"`passed` for {grader.name} is not true or false"
        )
    return Verdict(
        grader.name,
        _first_line(grader.body),
        passed,
        str(item.get("evidence", "")),
    )


def _first_line(body: str) -> str:
    return body.splitlines()[0] if body else ""
