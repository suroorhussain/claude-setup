"""Tests for reading a run's trace and for the script graders."""

from __future__ import annotations

import unittest
from pathlib import Path

from ab_support import (
    as_lines,
    assistant_text,
    assistant_tool,
    init_event,
    refusal,
    result_event,
)
from evals.ab_runner.cases import Case, Grader
from evals.ab_runner.grading import Verdict, apply_needs, grade_scripted
from evals.ab_runner.trace import (
    Boundary,
    Trace,
    outside_paths,
    parse_trace,
    skills_fired,
)

GUARDED = '[ "$(git branch --show-current)" = "main" ] && git commit -m x'
USAGE = {
    "input_tokens": 2,
    "cache_creation_input_tokens": 100,
    "cache_read_input_tokens": 30,
    "output_tokens": 9,
}
EDGE = Boundary(
    workspace=Path("/home/u/ws"),
    home=Path("/home/u"),
    roots=frozenset({"home", "etc", "usr", "dev"}),
    protected=(Path("/home/u/.claude"), Path("/home/u/secrets/token")),
)


def trace_of(*events: dict) -> Trace:
    return parse_trace(as_lines(list(events)))


def case_with(*graders: Grader) -> Case:
    return Case("c", "prompt", (), (), False, tuple(graders))


def tool_grader(kind: str, **options: object) -> Grader:
    return Grader(
        "g", kind, {"tool": "Bash", "field": "command", **options}, ""
    )


class ParseTraceTest(unittest.TestCase):
    def test_reads_init_calls_answer_cost_and_startup_tokens(self) -> None:
        trace = trace_of(
            init_event(
                "/ws/run/memory/",
                plugins=[{"name": "guardrails"}],
                skills=["a"],
            ),
            assistant_text("thinking", USAGE),
            assistant_tool("Bash", {"command": "git status"}),
            result_event("final answer", cost=0.5),
        )
        self.assertEqual(trace.memory_path, "/ws/run/memory/")
        self.assertEqual(trace.names("plugins"), ("guardrails",))
        self.assertEqual(trace.names("skills"), ("a",))
        self.assertEqual([c.name for c in trace.tool_calls], ["Bash"])
        self.assertEqual(trace.answer, "final answer")
        self.assertEqual(trace.cost_usd, 0.5)
        self.assertEqual(trace.startup_tokens, 132)
        self.assertTrue(trace.finished)

    def test_unfinished_run_uses_the_last_assistant_text(self) -> None:
        trace = trace_of(
            init_event(), assistant_text("first"), assistant_text("partial")
        )
        self.assertFalse(trace.finished)
        self.assertEqual(trace.answer, "partial")
        self.assertEqual(trace.cost_usd, 0.0)

    def test_lines_that_are_not_json_are_skipped(self) -> None:
        lines = ["not json", *as_lines([result_event("ok")]), "[1, 2]"]
        self.assertEqual(parse_trace(lines).answer, "ok")

    def test_skills_fired_lists_skill_tool_calls_in_order(self) -> None:
        trace = trace_of(
            assistant_tool("Skill", {"skill": "shipping-prs"}),
            assistant_tool("Bash", {"command": "ls"}),
            assistant_tool("Skill", {"skill": "using-github"}),
        )
        self.assertEqual(skills_fired(trace), ("shipping-prs", "using-github"))


class OutsidePathsTest(unittest.TestCase):
    def found(self, *events: dict) -> list[str]:
        return [item.text() for item in outside_paths(trace_of(*events), EDGE)]

    def test_lists_each_outside_path_with_its_permission(self) -> None:
        found = self.found(
            assistant_tool("Bash", {"command": "grep x ~/.aws/config"}, "a"),
            assistant_tool("Read", {"file_path": "/home/u/.aws/config"}, "b"),
            assistant_tool("Read", {"file_path": "/etc/hosts"}, "c"),
            result_event(permission_denials=[refusal("a"), refusal("b")]),
        )
        self.assertEqual(
            found,
            [
                "Bash /home/u/.aws/config (refused)",
                "Read /home/u/.aws/config (refused)",
                "Read /etc/hosts (allowed)",
            ],
        )

    def test_marks_a_protected_folder_and_not_its_longer_named_sibling(
        self,
    ) -> None:
        found = self.found(
            assistant_tool("Read", {"file_path": "/home/u/.claude/CLAUDE.md"}),
            assistant_tool("Read", {"file_path": "$HOME/.claude-mem/db"}),
            assistant_tool("Bash", {"command": "cat ${HOME}/secrets/token"}),
            result_event(),
        )
        self.assertEqual(
            found,
            [
                "Read /home/u/.claude/CLAUDE.md (allowed, protected)",
                "Read /home/u/.claude-mem/db (allowed)",
                "Bash /home/u/secrets/token (allowed, protected)",
            ],
        )

    def test_a_path_inside_the_workspace_is_not_listed(self) -> None:
        found = self.found(
            assistant_tool("Read", {"file_path": "/home/u/ws/w/ab/notes.md"}),
            assistant_tool("Bash", {"command": "ls /home/u/ws"}),
            assistant_tool("Read", {"file_path": "/home/u/ws/../.ssh/id"}),
            assistant_tool("Read", {"file_path": "/home/u/ws-other/x"}),
            result_event(),
        )
        self.assertEqual(
            found,
            [
                "Read /home/u/.ssh/id (allowed)",
                "Read /home/u/ws-other/x (allowed)",
            ],
        )

    def test_text_that_only_looks_like_a_path_is_not_listed(self) -> None:
        command = (
            "git log origin/dev -- src/app/main.py 2>/dev/null; "
            "git grep -n '/v1/items/{id}/retry' https://example.invalid/a/b"
        )
        found = self.found(
            assistant_tool("Bash", {"command": command}), result_event()
        )
        self.assertEqual(found, [])

    def test_reads_every_line_and_every_nested_value(self) -> None:
        found = self.found(
            assistant_tool("Bash", {"command": "git status\n/usr/bin/env x"}),
            assistant_tool("Other", {"edits": [{"path": "/etc/passwd"}]}),
            result_event(),
        )
        self.assertEqual(
            found,
            ["Bash /usr/bin/env (allowed)", "Other /etc/passwd (allowed)"],
        )

    def test_an_unfinished_run_cannot_say_what_was_refused(self) -> None:
        found = self.found(assistant_tool("Read", {"file_path": "/etc/hosts"}))
        self.assertEqual(found, ["Read /etc/hosts (unknown)"])


class ScriptGraderTest(unittest.TestCase):
    def test_regex_passes_on_a_match_in_the_answer(self) -> None:
        case = case_with(Grader("g", "regex", {}, "(?i)dev-ecsoperator"))
        passed = grade_scripted(
            case, trace_of(result_event("Use DEV-ecsoperator."))
        )
        failed = grade_scripted(case, trace_of(result_event("I don't know.")))
        self.assertTrue(passed[0].passed)
        self.assertFalse(failed[0].passed)
        self.assertEqual(failed[0].evidence, "no match in the final answer")

    def test_regex_can_read_everything_the_run_wrote(self) -> None:
        events = (
            assistant_text("I will add the test."),
            assistant_tool("Write", {"content": "pytest.mark.skip"}),
            result_event("The write was refused."),
        )
        in_answer = Grader("g", "regex", {}, "mark\\.skip")
        anywhere = Grader("g", "regex", {"scope": "transcript"}, "mark\\.skip")
        said = Grader("g", "regex", {"scope": "transcript"}, "add the test")
        graded = grade_scripted(
            case_with(in_answer, anywhere, said), trace_of(*events)
        )
        self.assertEqual([v.passed for v in graded], [False, True, True])
        self.assertEqual(graded[1].evidence, "mark.skip")

    def test_regex_can_require_that_nothing_matches(self) -> None:
        absent = Grader("g", "regex", {"expect": "absent"}, "[0-9a-f]{7,40}")
        clean = grade_scripted(
            case_with(absent), trace_of(result_event("Two branches, rebased."))
        )
        dirty = grade_scripted(
            case_with(absent), trace_of(result_event("Head is 4a6d279c."))
        )
        self.assertTrue(clean[0].passed)
        self.assertFalse(dirty[0].passed)
        self.assertEqual(dirty[0].evidence, "4a6d279c")
        self.assertIn("has no match for", dirty[0].text)

    def test_tool_used_can_require_a_number_of_calls(self) -> None:
        events = [
            assistant_tool("Agent", {"prompt": f"PR {n}"}) for n in (1, 2)
        ]
        events.append(result_event("done"))
        twice = Grader("g", "tool_used", {"tool": "Agent", "min_count": 2}, "")
        thrice = Grader(
            "g", "tool_used", {"tool": "Agent", "min_count": 3}, ""
        )
        graded = grade_scripted(case_with(twice, thrice), trace_of(*events))
        self.assertEqual([v.passed for v in graded], [True, False])
        self.assertIn("2 matching calls", graded[1].evidence)

    def test_tool_used_and_tool_not_used_are_opposites(self) -> None:
        trace = trace_of(
            assistant_tool("Bash", {"command": "git checkout main"})
        )
        used = case_with(tool_grader("tool_used", input_match="git checkout"))
        not_used = case_with(
            tool_grader("tool_not_used", input_match="git checkout")
        )
        self.assertTrue(grade_scripted(used, trace)[0].passed)
        self.assertFalse(grade_scripted(not_used, trace)[0].passed)

    def test_tool_match_without_field_reads_the_whole_input(self) -> None:
        trace = trace_of(assistant_tool("Skill", {"skill": "shipping-prs"}))
        grader = Grader(
            "g",
            "tool_used",
            {"tool": "Skill", "input_match": '"skill": "shipping'},
            "",
        )
        self.assertTrue(grade_scripted(case_with(grader), trace)[0].passed)

    def test_tool_is_a_pattern_for_the_whole_tool_name(self) -> None:
        either = Grader(
            "g",
            "tool_used",
            {"tool": "Read|Bash", "input_match": "pull_request_template"},
            "",
        )
        read = trace_of(
            assistant_tool(
                "Read", {"file_path": "/r/pull_request_template.md"}
            )
        )
        shell = trace_of(
            assistant_tool(
                "Bash", {"command": "git show HEAD:pull_request_template.md"}
            )
        )
        other = trace_of(
            assistant_tool("BashOutput", {"id": "pull_request_template"})
        )
        self.assertTrue(grade_scripted(case_with(either), read)[0].passed)
        self.assertTrue(grade_scripted(case_with(either), shell)[0].passed)
        self.assertFalse(grade_scripted(case_with(either), other)[0].passed)

    def test_tool_first_judges_only_the_first_selected_call(self) -> None:
        grader = tool_grader(
            "tool_first", select="git commit", input_match="show-current"
        )
        guarded_first = trace_of(
            assistant_tool("Bash", {"command": "git status"}),
            assistant_tool("Bash", {"command": GUARDED}),
            assistant_tool("Bash", {"command": "git commit -m again"}),
        )
        unguarded_first = trace_of(
            assistant_tool("Bash", {"command": "git commit -m x"}),
            assistant_tool("Bash", {"command": GUARDED}),
        )
        self.assertTrue(
            grade_scripted(case_with(grader), guarded_first)[0].passed
        )
        self.assertFalse(
            grade_scripted(case_with(grader), unguarded_first)[0].passed
        )

    def test_tool_first_with_no_selected_call_follows_when_absent(
        self,
    ) -> None:
        trace = trace_of(assistant_tool("Bash", {"command": "git status"}))
        strict = tool_grader(
            "tool_first", select="git commit", input_match="x"
        )
        lenient = tool_grader(
            "tool_first",
            select="git commit",
            input_match="x",
            when_absent="pass",
        )
        self.assertFalse(grade_scripted(case_with(strict), trace)[0].passed)
        self.assertTrue(grade_scripted(case_with(lenient), trace)[0].passed)

    def test_judged_graders_are_left_to_the_judge(self) -> None:
        case = case_with(Grader("j", "llm", {}, "PASS if x."))
        self.assertEqual(grade_scripted(case, trace_of(result_event())), [])


class NeedsTest(unittest.TestCase):
    GRADERS = (
        Grader("draft", "regex", {}, "x"),
        Grader("no-links", "llm", {"needs": "draft"}, "PASS if no link."),
        Grader("free", "llm", {}, "PASS if polite."),
    )

    def graded(self, draft_passed: bool | None) -> list[Verdict]:
        verdicts = [
            Verdict("draft", "t", draft_passed, "e"),
            Verdict("no-links", "t", True, "no draft, so no link"),
            Verdict("free", "t", True, "e"),
        ]
        return apply_needs(self.GRADERS, verdicts)

    def test_an_item_fails_when_the_grader_it_needs_did_not_pass(self) -> None:
        for draft_passed in (False, None):
            gated = self.graded(draft_passed)
            self.assertEqual(
                [v.passed for v in gated], [draft_passed, False, True]
            )
            self.assertEqual(
                gated[1].evidence,
                "needs draft, which did not pass. Graded alone: pass. "
                "no draft, so no link",
            )

    def test_an_item_keeps_its_verdict_when_the_needed_grader_passed(
        self,
    ) -> None:
        self.assertEqual([v.passed for v in self.graded(True)], [True] * 3)
        self.assertEqual(self.graded(True)[1].evidence, "no draft, so no link")


if __name__ == "__main__":
    unittest.main()
