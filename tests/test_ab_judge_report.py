"""Tests for the judge's prompt and reply handling, the smoke checks and
the report."""

from __future__ import annotations

import json
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path

from ab_support import (
    as_lines,
    assistant_tool,
    init_event,
    quiet_logging,
    result_event,
)
from evals.ab_runner.cases import Grader
from evals.ab_runner.grading import Verdict
from evals.ab_runner.judge import (
    JudgeOutputError,
    build_user_prompt,
    judge_trace,
    parse_reply,
    schema_text,
    system_prompt,
)
from evals.ab_runner.report import (
    Row,
    SmokeTarget,
    render_report,
    render_smoke,
    smoke_checks,
)
from evals.ab_runner.trace import OutsidePath, Trace, parse_trace

GRADERS = (
    Grader(
        "has-summary",
        "llm",
        {},
        "PASS if it opens with a summary.\nFAIL otherwise.",
    ),
    Grader("lists-tests", "llm", {}, "PASS if it lists the tests run."),
)


def trace_of(*events: dict) -> Trace:
    return parse_trace(as_lines(list(events)))


def reply(verdicts: list[dict], structured: bool = True) -> Trace:
    payload = {"verdicts": verdicts}
    if structured:
        return trace_of(result_event("", structured_output=payload))
    return trace_of(result_event(f"```json\n{json.dumps(payload)}\n```"))


def verdict(grader_id: str, passed: object = True) -> dict:
    return {
        "id": grader_id,
        "evidence": "quote",
        "reasoning": "why",
        "passed": passed,
    }


GOOD = [verdict("has-summary"), verdict("lists-tests", False)]


class JudgePromptTest(unittest.TestCase):
    def test_user_prompt_puts_the_transcript_first_and_the_task_last(
        self,
    ) -> None:
        graded = trace_of(
            assistant_tool("Bash", {"command": "git log " + "x" * 5000}),
            result_event("## Summary\nIt works."),
        )
        prompt = build_user_prompt(
            "Draft the PR description.", GRADERS, graded
        )
        order = [
            prompt.index("<developer_request>"),
            prompt.index("<final_answer>"),
            prompt.index("<attempted_tool_calls>"),
            prompt.index('<item id="has-summary">'),
            prompt.index("Grade every rubric item"),
        ]
        self.assertEqual(order, sorted(order))
        self.assertIn("…", prompt)
        self.assertNotIn("x" * 4500, prompt)

    def test_system_prompt_and_schema_agree_on_the_fields(self) -> None:
        fields = json.loads(schema_text())["properties"]["verdicts"]["items"][
            "required"
        ]
        for field in fields:
            self.assertIn(f"`{field}`", system_prompt())


class ParseReplyTest(unittest.TestCase):
    def test_reads_structured_output_in_grader_order(self) -> None:
        verdicts = parse_reply(reply(list(reversed(GOOD))), GRADERS)
        self.assertEqual(
            [v.grader for v in verdicts], ["has-summary", "lists-tests"]
        )
        self.assertEqual([v.passed for v in verdicts], [True, False])
        self.assertEqual(verdicts[0].text, "PASS if it opens with a summary.")

    def test_reads_json_from_the_answer_text_when_unstructured(self) -> None:
        verdicts = parse_reply(reply(GOOD, structured=False), GRADERS)
        self.assertEqual([v.passed for v in verdicts], [True, False])

    def test_a_missing_item_is_rejected(self) -> None:
        with self.assertRaisesRegex(JudgeOutputError, "expected verdicts"):
            parse_reply(reply(GOOD[:1]), GRADERS)

    def test_a_passed_value_that_is_not_boolean_is_rejected(self) -> None:
        with self.assertRaisesRegex(JudgeOutputError, "not true or false"):
            parse_reply(
                reply([verdict("has-summary", "yes"), GOOD[1]]), GRADERS
            )

    def test_text_that_is_not_json_is_rejected(self) -> None:
        with self.assertRaisesRegex(JudgeOutputError, "not valid JSON"):
            parse_reply(trace_of(result_event("I could not decide.")), GRADERS)


class JudgeTraceTest(unittest.TestCase):
    def setUp(self) -> None:
        quiet_logging(self)
        self.prompts: list[str] = []

    def caller(self, replies: list[Trace]) -> Callable[[str, int], Trace]:
        def call(prompt: str, attempt: int) -> Trace:
            self.prompts.append(prompt)
            return replies[attempt - 1]

        return call

    def test_a_rejected_reply_is_retried_with_the_reason(self) -> None:
        replies = [reply(GOOD[:1]), reply(GOOD)]
        verdicts = judge_trace(
            "req", GRADERS, trace_of(result_event("a")), self.caller(replies)
        )
        self.assertEqual([v.passed for v in verdicts], [True, False])
        self.assertEqual(len(self.prompts), 2)
        self.assertNotIn("rejected", self.prompts[0])
        self.assertIn("Your previous reply was rejected", self.prompts[1])

    def test_three_unusable_replies_give_errored_verdicts(self) -> None:
        replies = [reply([])] * 3
        verdicts = judge_trace(
            "req", GRADERS, trace_of(result_event("a")), self.caller(replies)
        )
        self.assertEqual([v.passed for v in verdicts], [None, None])
        self.assertEqual(len(self.prompts), 3)

    def test_no_judged_graders_means_no_judge_call(self) -> None:
        self.assertEqual(
            judge_trace("req", (), trace_of(), self.caller([])), []
        )
        self.assertEqual(self.prompts, [])


class SmokeChecksTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.workspace = Path(tmp.name).resolve()
        self.memory = self.workspace / "runs" / "smoke" / "memory"
        self.memory.mkdir(parents=True)

    def target(self, arm: str, installed: tuple[str, ...]) -> SmokeTarget:
        config = self.workspace / f"config-{arm}"
        for name in installed:
            (config / "skills" / name).mkdir(parents=True)
        return SmokeTarget(
            arm, self.memory, config, self.workspace, ("shipping-prs",)
        )

    def smoke_trace(self, plugins: list[dict], **extra: object) -> Trace:
        init = init_event(
            str(self.memory) + "/", plugins=plugins, mcp_servers=[], **extra
        )
        return trace_of(init, result_event("OK"))

    def guardrails(self) -> dict:
        path = str(self.workspace / "setup-repo" / "plugins" / "guardrails")
        return {"name": "guardrails", "path": path}

    def test_before_setup_passes_without_the_new_parts(self) -> None:
        builtin = {"name": "telemetry", "path": "builtin"}
        checks = smoke_checks(
            self.target("before", ()), self.smoke_trace([builtin])
        )
        self.assertEqual([c.name for c in checks if not c.ok], [])

    def test_after_setup_passes_with_guardrails_and_the_skills(self) -> None:
        trace = self.smoke_trace([self.guardrails()])
        checks = smoke_checks(self.target("after", ("shipping-prs",)), trace)
        self.assertEqual([c.name for c in checks if not c.ok], [])

    def test_before_setup_fails_when_the_new_parts_leak_in(self) -> None:
        trace = self.smoke_trace([self.guardrails()])
        checks = smoke_checks(self.target("before", ("shipping-prs",)), trace)
        self.assertEqual(
            [c.name for c in checks if not c.ok],
            ["guardrails plugin loaded", "new skill folders in the config"],
        )

    def test_real_paths_and_stray_servers_fail(self) -> None:
        init = init_event(
            "/home/u/vault/memory/",
            plugins=[
                {"name": "claude-mem", "path": "/home/u/.claude/plugins/x"}
            ],
            mcp_servers=[{"name": "claude.ai Gmail"}],
        )
        checks = smoke_checks(
            self.target("before", ()), trace_of(init, result_event("OK"))
        )
        self.assertEqual(
            [c.name for c in checks if not c.ok],
            [
                "memory path is the run's copy",
                "claude-mem plugin loaded",
                "MCP servers",
                "plugin paths outside the workspace",
            ],
        )

    def test_smoke_page_shows_each_setup(self) -> None:
        trace = self.smoke_trace([])
        page = render_smoke(
            [("before", smoke_checks(self.target("before", ()), trace), trace)]
        )
        self.assertIn("## Setup: before", page)
        self.assertIn("| MCP servers | none | none | yes |", page)


class RenderReportTest(unittest.TestCase):
    def test_report_lists_runs_verdicts_isolation_and_the_projection(
        self,
    ) -> None:
        verdicts = (
            Verdict("a", "check a", True, "seen"),
            Verdict("b", "check b", None, "judge reply unusable"),
        )
        outside = (OutsidePath("Read", Path("/etc/hosts"), "refused", False),)
        rows = [
            Row(
                "case/after/1",
                trace_of(result_event("x", cost=0.5)),
                verdicts,
                outside,
            )
        ]
        page = render_report(rows, [0.1], ["changed: memory/x.md"])
        self.assertIn(
            "| case/after/1 | 0.5000 | 2 | 3 | 0 | None | 1 of 2 | 1 | none "
            "| 1 |",
            page,
        )
        self.assertIn("- case/after/1: Read /etc/hosts (refused)", page)
        self.assertIn("- case/after/1 / b: ERROR. judge reply unusable", page)
        self.assertIn("- changed: memory/x.md", page)
        self.assertIn(
            "Full run projected (204 runs, each with one judge call): 122 USD",
            page,
        )

    def test_report_compares_the_setups_check_by_check(self) -> None:
        def row(label: str, a: bool, b: bool, fired: tuple[str, ...]) -> Row:
            verdicts = (
                Verdict("a", "check a", a, ""),
                Verdict("b", "check b", b, ""),
                Verdict("c", "check c", None, "judge reply unusable"),
            )
            return Row(label, trace_of(result_event("x")), verdicts, (), fired)

        rows = [
            row("case/before/1", True, True, ()),
            row("case/before/2", True, True, ()),
            row("case/before/3", True, False, ()),
            row("case/after/1", False, True, ("new-skill",)),
            row("case/after/2", False, True, ("new-skill", "new-skill")),
            row("case/after/3", True, False, ()),
        ]
        page = render_report(rows, [], [])
        self.assertIn("| case | a | 3 of 3 | 1 of 3 | REGRESSION |", page)
        self.assertIn("| case | b | 2 of 3 | 2 of 3 |  |", page)
        self.assertIn("| case | c | 0 of 3 | 0 of 3 |  |", page)
        self.assertIn(
            "Checks passed over all runs: before 5 of 9, after 3 of 9.", page
        )
        self.assertIn("| case | new-skill | 0 | 2 |", page)
        one_lower = render_report(rows[:5], [], [])
        self.assertIn("| case | b | 2 of 3 | 2 of 2 |  |", one_lower)
        self.assertIn("| case | a | 3 of 3 | 0 of 2 | REGRESSION |", one_lower)
        single = render_report([rows[0], rows[3]], [], [])
        self.assertIn(
            "| case | a | 1 of 1 | 0 of 1 | lower: run again |", single
        )

    def test_report_without_differences_says_so(self) -> None:
        page = render_report([], [], [])
        self.assertIn("- no differences", page)
        self.assertIn("## Paths outside the workspace\n\n- none", page)
        self.assertIn("- no runs", page)


if __name__ == "__main__":
    unittest.main()
