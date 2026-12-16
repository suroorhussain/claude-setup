"""Tests for loading before/after test cases."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import ab_support  # noqa: F401 - puts the repo on sys.path
from evals.ab_runner.cases import (
    CaseError,
    load_case,
    load_cases,
    split_frontmatter,
)

PROMPT = """---
allowed_tools: [Read, "Bash(git log:*)"]
source_memories: [feedback-one, feedback-two]
control: false
max_turns: 12
base_ref: 'abc123'
upstream_ref: 'def456'
---

Commit this change.
"""

REGEX_GRADER = "---\ntype: regex\n---\n\n(?i)profile-name\n"
JUDGE_GRADER = (
    "---\ntype: llm\n---\n\nPASS if it has a summary.\nFAIL otherwise.\n"
)
TOOL_GRADER = (
    "---\ntype: tool_first\ntool: Bash\nfield: command\n"
    "select: 'git commit'\ninput_match: 'show-current'\n---\n"
)


def write_case(
    root: Path, name: str, graders: dict[str, str], prompt: str = PROMPT
) -> Path:
    folder = root / name
    (folder / "graders").mkdir(parents=True)
    (folder / "prompt.md").write_text(prompt)
    for grader_name, text in graders.items():
        (folder / "graders" / f"{grader_name}.md").write_text(text)
    return folder


class SplitFrontmatterTest(unittest.TestCase):
    def test_reads_lists_booleans_numbers_and_quoted_strings(self) -> None:
        fields, body = split_frontmatter(PROMPT)
        self.assertEqual(fields["allowed_tools"], ["Read", "Bash(git log:*)"])
        self.assertIs(fields["control"], False)
        self.assertEqual(fields["max_turns"], 12)
        self.assertEqual(fields["base_ref"], "abc123")
        self.assertEqual(body, "Commit this change.")

    def test_text_without_frontmatter_is_all_body(self) -> None:
        self.assertEqual(
            split_frontmatter("Just a prompt.\n"), ({}, "Just a prompt.")
        )

    def test_nested_yaml_is_refused(self) -> None:
        with self.assertRaisesRegex(CaseError, "flat keys only"):
            split_frontmatter("---\ncontext:\n  add_dirs: [a]\n---\nbody\n")

    def test_unclosed_frontmatter_is_refused(self) -> None:
        with self.assertRaisesRegex(CaseError, "not closed"):
            split_frontmatter("---\nkey: value\nbody\n")


class LoadCaseTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_loads_prompt_fields_and_graders(self) -> None:
        graders = {
            "a-regex": REGEX_GRADER,
            "b-judge": JUDGE_GRADER,
            "c-tool": TOOL_GRADER,
        }
        case = load_case(write_case(self.root, "commit", graders))
        self.assertEqual(case.name, "commit")
        self.assertEqual(case.prompt, "Commit this change.")
        self.assertEqual(case.allowed_tools, ("Read", "Bash(git log:*)"))
        self.assertEqual(
            case.source_memories, ("feedback-one", "feedback-two")
        )
        self.assertFalse(case.control)
        self.assertEqual([g.name for g in case.judged()], ["b-judge"])
        self.assertEqual(
            [g.name for g in case.scripted()], ["a-regex", "c-tool"]
        )
        self.assertEqual(case.graders[2].options["select"], "git commit")
        self.assertEqual(
            (case.base_ref, case.upstream_ref), ("abc123", "def456")
        )

    def test_needs_must_name_another_grader_of_the_case(self) -> None:
        gated = "---\ntype: llm\nneeds: {}\n---\n\nPASS if x.\n"
        good = {"gate": REGEX_GRADER, "item": gated.format("gate")}
        loaded = load_case(write_case(self.root, "good", good))
        self.assertEqual(loaded.graders[1].options, {"needs": "gate"})
        for name in ("missing", "item"):
            graders = {"gate": REGEX_GRADER, "item": gated.format(name)}
            folder = write_case(self.root, f"bad-{name}", graders)
            with self.assertRaisesRegex(CaseError, "names no other grader"):
                load_case(folder)

    def test_case_without_graders_fails_at_load(self) -> None:
        with self.assertRaisesRegex(CaseError, "at least one grader"):
            load_case(write_case(self.root, "empty", {}))

    def test_bad_pattern_fails_at_load(self) -> None:
        bad = "---\ntype: regex\n---\n\n(unclosed\n"
        with self.assertRaisesRegex(CaseError, "bad pattern"):
            load_case(write_case(self.root, "bad", {"g": bad}))

    def test_unsupported_grader_type_fails_at_load(self) -> None:
        other = "---\ntype: file_exists\n---\n\npath\n"
        with self.assertRaisesRegex(CaseError, "unsupported type"):
            load_case(write_case(self.root, "other", {"g": other}))

    def test_grader_options_with_a_fixed_set_of_values_are_checked(
        self,
    ) -> None:
        bad = {
            "expect": "---\ntype: regex\nexpect: missing\n---\n\nx\n",
            "scope": "---\ntype: regex\nscope: everything\n---\n\nx\n",
            "min_count": "---\ntype: tool_used\ntool: B\nmin_count: 0\n---\n",
        }
        for option, text in bad.items():
            folder = write_case(self.root, f"bad-{option}", {"g": text})
            with self.assertRaisesRegex(CaseError, f"`{option}` must be"):
                load_case(folder)
        good = (
            "---\ntype: regex\nexpect: absent\nscope: transcript\n---\n\nx\n"
        )
        loaded = load_case(write_case(self.root, "good-options", {"g": good}))
        self.assertEqual(
            loaded.graders[0].options,
            {"expect": "absent", "scope": "transcript"},
        )

    def test_tool_grader_needs_a_tool(self) -> None:
        no_tool = "---\ntype: tool_used\n---\n"
        with self.assertRaisesRegex(CaseError, "missing `tool`"):
            load_case(write_case(self.root, "notool", {"g": no_tool}))

    def test_prompt_must_list_allowed_tools(self) -> None:
        folder = write_case(
            self.root, "open", {"g": REGEX_GRADER}, "Just ask.\n"
        )
        with self.assertRaisesRegex(CaseError, "allowed_tools"):
            load_case(folder)

    def test_load_cases_filters_by_name(self) -> None:
        write_case(self.root, "one", {"g": REGEX_GRADER})
        write_case(self.root, "two", {"g": REGEX_GRADER})
        self.assertEqual(
            [c.name for c in load_cases(self.root)], ["one", "two"]
        )
        self.assertEqual(
            [c.name for c in load_cases(self.root, ("two",))], ["two"]
        )

    def test_load_cases_refuses_an_unknown_name(self) -> None:
        write_case(self.root, "one", {"g": REGEX_GRADER})
        with self.assertRaisesRegex(CaseError, "no such case"):
            load_cases(self.root, ("missing",))


if __name__ == "__main__":
    unittest.main()
