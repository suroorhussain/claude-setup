"""Tests for staging the workspace and for the command line, end to end
against a stand-in CLI."""

from __future__ import annotations

import datetime
import hashlib
import io
import json
import logging
import shutil
import subprocess
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from ab_support import (
    TOKEN,
    assistant_tool,
    fake_claude,
    quiet_logging,
    recorded_calls,
    result_event,
)
from evals.ab_runner import cli, config_staging, workspace
from evals.ab_runner.settings import (
    RealPaths,
    Settings,
    TokenFileError,
    read_token,
)

GIT_IDENTITY = (
    "-c",
    "user.name=Test",
    "-c",
    "user.email=test@example.invalid",
)
VERDICTS = {
    "verdicts": [
        {"id": "judge", "evidence": "q", "reasoning": "r", "passed": True}
    ]
}
PLAN = [
    {
        "lines": [
            assistant_tool("Read", {"file_path": "notes.txt"}),
            assistant_tool("Read", {"file_path": "/etc/hostname"}, "t1"),
            result_event("Use profile dev-operator.", cost=0.5),
        ],
        "judge_lines": [
            result_event("", cost=0.05, structured_output=VERDICTS)
        ],
    }
]


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(repo), *GIT_IDENTITY, *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout.strip()


def make_repo(path: Path) -> str:
    path.mkdir(parents=True)
    git(path, "init", "-q", "-b", "main")
    git(
        path,
        "remote",
        "add",
        "origin",
        "https://example.invalid/team/repo.git",
    )
    (path / "notes.txt").write_text("hello\n")
    git(path, "add", "notes.txt")
    git(path, "commit", "-q", "-m", "first")
    return git(path, "rev-parse", "HEAD")


def commit_file(repo: Path, name: str) -> str:
    (repo / name).write_text("x\n")
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", f"add {name}")
    return git(repo, "rev-parse", "HEAD")


class StagingTestCase(unittest.TestCase):
    def setUp(self) -> None:
        quiet_logging(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.home = self.root / "home" / ".claude"
        self.vault = self.root / "vault"
        self.memory = self.vault / "claude" / "proj" / "memory"
        self.real = RealPaths(
            claude_home=self.home,
            vault=self.vault,
            memory_dir=self.memory,
            setup_repo=self.root / "setup",
            work_clone=self.root / "work",
            token_file=self.root / "secrets" / "token",
        )
        self._write_home()
        self._write_memory()

    def _write_home(self) -> None:
        (self.home / "skills" / "old-skill").mkdir(parents=True)
        (self.home / "skills" / "old-skill" / "SKILL.md").write_text("old\n")
        (self.home / "plugins").mkdir()
        installed = {"p": {"installPath": f"{self.home}/plugins/cache/p"}}
        (self.home / "plugins" / "installed_plugins.json").write_text(
            json.dumps(installed)
        )
        (self.home / "CLAUDE.md").write_text("laptop rules\n")
        (self.home / ".credentials.json").write_text("secret\n")
        (self.home / "projects").mkdir()
        settings = {
            "enabledPlugins": {"claude-mem@thedotmack": True, "other@x": True},
            "permissions": {
                "additionalDirectories": [str(self.vault)],
                "deny": ["Bash(rm -rf:*)"],
                "defaultMode": "plan",
            },
        }
        (self.home / "settings.json").write_text(json.dumps(settings))

    def _write_memory(self) -> None:
        self.memory.mkdir(parents=True)
        (self.memory / "feedback-absorbed.md").write_text("rule\n")
        (self.memory / "feedback-absorbed-later.md").write_text("other rule\n")
        (self.memory / "reference-kept.md").write_text("fact\n")
        index = (
            "- [Absorbed](feedback-absorbed.md) — a rule\n"
            "- [Later](feedback-absorbed-later.md) — another rule\n"
            "- [Kept](reference-kept.md) — a fact\n"
            "See also [[feedback-absorbed]].\n"
        )
        (self.memory / "MEMORY.md").write_text(index)

    def _write_setup_repo(self) -> Path:
        repo = self.root / "setup-repo"
        (repo / "skills" / "new-skill").mkdir(parents=True)
        (repo / "skills" / "new-skill" / "SKILL.md").write_text("new\n")
        (repo / "skills" / "old-skill").mkdir()
        (repo / "skills" / "old-skill" / "SKILL.md").write_text("updated\n")
        (repo / "global" / "skills").mkdir(parents=True)
        (repo / "global" / "skills" / "standards.skill.md").write_text(
            "standards\n"
        )
        return repo


class ConfigStagingTest(StagingTestCase):
    def test_isolated_settings_cannot_read_the_real_folders(self) -> None:
        original = json.loads((self.home / "settings.json").read_text())
        staged = config_staging.isolate_settings(original, self.real)
        self.assertEqual(
            staged["enabledPlugins"],
            {"claude-mem@thedotmack": False, "other@x": True},
        )
        permissions = staged["permissions"]
        self.assertEqual(permissions["additionalDirectories"], [])
        self.assertEqual(permissions["defaultMode"], "plan")
        self.assertIn("Bash(rm -rf:*)", permissions["deny"])
        self.assertIn(f"Read(/{self.vault}/**)", permissions["deny"])
        self.assertIn(f"Read(/{self.home}/**)", permissions["deny"])
        self.assertIn(f"Read(/{self.root}/secrets/token)", permissions["deny"])
        self.assertIn(f"Edit(/{self.vault}/**)", permissions["deny"])
        self.assertIn(f"Edit(/{self.home}/**)", permissions["deny"])
        self.assertIn(f"Edit(/{self.root}/secrets/token)", permissions["deny"])
        self.assertTrue(original["enabledPlugins"]["claude-mem@thedotmack"])

    def test_before_copies_only_what_a_session_reads(self) -> None:
        dest = self.root / "ws" / "config-before"
        config_staging.stage_before(self.real, dest)
        self.assertEqual(
            sorted(p.name for p in dest.iterdir()),
            ["CLAUDE.md", "plugins", "settings.json", "skills"],
        )
        installed = (dest / "plugins" / "installed_plugins.json").read_text()
        self.assertIn(f"{dest}/plugins/cache/p", installed)
        self.assertNotIn(str(self.home), installed)
        self.assertEqual(
            (self.home / "CLAUDE.md").read_text(), "laptop rules\n"
        )

    def test_token_file_is_among_the_paths_a_run_must_not_name(self) -> None:
        self.assertIn(self.real.token_file, self.real.forbidden())
        self.assertNotIn(self.real.token_file, self.real.folders())

    def test_staging_refuses_to_overwrite_and_names_a_missing_entry(
        self,
    ) -> None:
        dest = self.root / "ws" / "config-before"
        config_staging.stage_before(self.real, dest)
        with self.assertRaisesRegex(
            config_staging.StagingError, "already staged"
        ):
            config_staging.stage_before(self.real, dest)
        (self.home / "CLAUDE.md").unlink()
        with self.assertRaisesRegex(config_staging.StagingError, "CLAUDE.md"):
            config_staging.stage_before(self.real, self.root / "ws" / "other")

    def test_after_adds_the_skills_and_the_reviewed_claude_md(self) -> None:
        before = self.root / "ws" / "config-before"
        after = self.root / "ws" / "config-after"
        reviewed = self.root / "after-CLAUDE.md"
        reviewed.write_text("new rules\n")
        config_staging.stage_before(self.real, before)
        config_staging.stage_after(
            before, after, self._write_setup_repo(), reviewed, self.real
        )
        self.assertEqual((after / "CLAUDE.md").read_text(), "new rules\n")
        self.assertEqual(
            (after / "skills" / "new-skill" / "SKILL.md").read_text(), "new\n"
        )
        self.assertEqual(
            (after / "skills" / "old-skill" / "SKILL.md").read_text(),
            "updated\n",
        )
        self.assertTrue((after / "skills" / "standards.skill.md").exists())
        self.assertIn(
            f"{after}/plugins/cache/p",
            (after / "plugins" / "installed_plugins.json").read_text(),
        )
        self.assertEqual((before / "CLAUDE.md").read_text(), "laptop rules\n")
        self.assertFalse((before / "skills" / "new-skill").exists())

    def test_instructions_point_at_the_staged_folder_in_both_setups(
        self,
    ) -> None:
        before = self.root / "ws" / "config-before"
        after = self.root / "ws" / "config-after"
        (self.home / "CLAUDE.md").write_text(
            "Read `~/.claude/skills/a.skill.md` and $HOME/.claude/x.\n"
        )
        kept = self.home / "skills" / "kept-skill"
        kept.mkdir()
        (kept / "SKILL.md").write_text(f"See {self.home}/skills/b.md\n")
        (kept / "run.sh").write_text("cat ~/.claude/settings.json\n")
        reviewed = self.root / "after-CLAUDE.md"
        reviewed.write_text(
            "Read `~/.claude/skills/a.skill.md`. Bare ~/.claude\n"
        )
        repo = self._write_setup_repo()
        (repo / "skills" / "new-skill" / "SKILL.md").write_text(
            "Use ~/.claude/skills/new-skill/ref.md\n"
        )
        config_staging.stage_before(self.real, before)
        config_staging.stage_after(before, after, repo, reviewed, self.real)

        self.assertEqual(
            (before / "CLAUDE.md").read_text(),
            f"Read `{before}/skills/a.skill.md` and {before}/x.\n",
        )
        self.assertEqual(
            (before / "skills" / "kept-skill" / "SKILL.md").read_text(),
            f"See {before}/skills/b.md\n",
        )
        self.assertEqual(
            (after / "CLAUDE.md").read_text(),
            f"Read `{after}/skills/a.skill.md`. Bare ~/.claude\n",
        )
        self.assertEqual(
            (after / "skills" / "kept-skill" / "SKILL.md").read_text(),
            f"See {after}/skills/b.md\n",
        )
        self.assertEqual(
            (after / "skills" / "new-skill" / "SKILL.md").read_text(),
            f"Use {after}/skills/new-skill/ref.md\n",
        )
        for config in (before, after):
            self.assertEqual(
                (config / "skills" / "kept-skill" / "run.sh").read_text(),
                "cat ~/.claude/settings.json\n",
            )
        self.assertEqual(
            (self.home / "CLAUDE.md").read_text(),
            "Read `~/.claude/skills/a.skill.md` and $HOME/.claude/x.\n",
        )

    def test_guardrails_install_reports_a_failing_command(self) -> None:
        script = fake_claude(
            self.root / "bin",
            [{"init": False, "stderr": "no such marketplace", "exit": 1}],
        )
        with self.assertRaisesRegex(
            config_staging.StagingError, "no such marketplace"
        ):
            config_staging.install_guardrails(
                self.root / "cfg",
                self.root / "setup-repo",
                str(script),
                {"PATH": "/usr/bin:/bin"},
            )
        self.assertEqual(
            recorded_calls(self.root / "bin")[0]["argv"][:3],
            ["plugin", "marketplace", "add"],
        )


class WorkspaceTest(StagingTestCase):
    def test_memory_copy_leaves_out_the_named_memories_and_their_links(
        self,
    ) -> None:
        dest = self.root / "ws" / "memory"
        workspace.copy_memory(self.memory, dest, ["feedback-absorbed"])
        self.assertFalse((dest / "feedback-absorbed.md").exists())
        self.assertTrue((dest / "feedback-absorbed-later.md").exists())
        self.assertEqual(
            (dest / "MEMORY.md").read_text(),
            "- [Later](feedback-absorbed-later.md) — another rule\n"
            "- [Kept](reference-kept.md) — a fact\n",
        )
        self.assertTrue((self.memory / "feedback-absorbed.md").exists())

    def test_memory_copy_without_omissions_is_identical(self) -> None:
        dest = self.root / "ws" / "memory"
        workspace.copy_memory(self.memory, dest)
        self.assertEqual(
            (dest / "MEMORY.md").read_text(),
            (self.memory / "MEMORY.md").read_text(),
        )

    def memory_plan(self, delete: str, **files: str) -> Path:
        folder = self.root / "plan"
        folder.mkdir()
        (folder / "delete.txt").write_text(delete)
        for name, text in files.items():
            (folder / name).write_text(text)
        return folder

    def test_a_memory_plan_deletes_rewrites_and_relinks(self) -> None:
        folder = self.memory_plan(
            "# reviewed\nfeedback-absorbed\n",
            **{
                "reference-kept.md": "shorter fact\n",
                "index-lines.txt": "- [Kept](reference-kept.md) — short\n",
                "exempt.txt": "feedback-absorbed\n",
            },
        )
        plan = workspace.read_memory_plan(folder)
        dest = self.root / "ws" / "memory-after"
        workspace.apply_memory_plan(self.memory, dest, plan)
        self.assertEqual(
            sorted(plan.changed()), ["feedback-absorbed", "reference-kept"]
        )
        self.assertEqual(plan.exempt, ("feedback-absorbed",))
        self.assertFalse((dest / "feedback-absorbed.md").exists())
        self.assertEqual(
            (dest / "reference-kept.md").read_text(), "shorter fact\n"
        )
        self.assertEqual(
            (dest / "MEMORY.md").read_text(),
            "- [Later](feedback-absorbed-later.md) — another rule\n"
            "- [Kept](reference-kept.md) — short\n",
        )
        self.assertEqual(
            (self.memory / "reference-kept.md").read_text(), "fact\n"
        )

    def test_a_memory_plan_must_name_memories_that_exist(self) -> None:
        folder = self.memory_plan("feedback-gone\n")
        plan = workspace.read_memory_plan(folder)
        with self.assertRaisesRegex(workspace.WorkspaceError, "feedback-gone"):
            workspace.apply_memory_plan(self.memory, self.root / "x", plan)
        self.assertFalse((self.root / "x").exists())
        with self.assertRaisesRegex(workspace.WorkspaceError, "delete.txt"):
            workspace.read_memory_plan(self.root)

    def test_baseline_check_names_changed_and_missing_memories(self) -> None:
        baseline = self.root / "baseline.txt"
        lines = [
            f"{hashlib.sha256(path.read_bytes()).hexdigest()}  "
            f"{path.relative_to(self.vault)}"
            for path in sorted(self.memory.glob("*.md"))
        ]
        baseline.write_text("\n".join(lines) + "\n")
        names = ["feedback-absorbed", "reference-kept", "never-existed"]
        self.assertEqual(
            workspace.changed_since_baseline(
                baseline, self.vault, self.memory, names
            ),
            ["never-existed"],
        )
        (self.memory / "reference-kept.md").write_text("edited\n")
        self.assertEqual(
            workspace.changed_since_baseline(
                baseline, self.vault, self.memory, names
            ),
            ["reference-kept", "never-existed"],
        )

    def test_snapshot_names_the_skill_and_the_memory_that_changed(
        self,
    ) -> None:
        make_repo(self.root / "work")
        (self.home / "skills" / "loose.skill.md").write_text("loose\n")
        before = workspace.snapshot(self.real)
        (self.home / "skills" / "old-skill" / "SKILL.md").write_text("x\n")
        (self.home / "skills" / "loose.skill.md").write_text("changed\n")
        (self.memory / "reference-kept.md").write_text("edited\n")
        self.assertEqual(
            workspace.diff_snapshots(before, workspace.snapshot(self.real)),
            [
                "changed: claude_home/skills/loose.skill.md",
                "changed: claude_home/skills/old-skill",
                "changed: memory/reference-kept.md",
            ],
        )

    def test_snapshot_difference_names_each_change(self) -> None:
        before = {
            "memory/a.md": "1",
            "memory/b.md": "2",
            "claude_home/CLAUDE.md": "3",
        }
        after = {
            "memory/a.md": "1",
            "memory/c.md": "9",
            "claude_home/CLAUDE.md": "4",
        }
        self.assertEqual(
            workspace.diff_snapshots(before, after),
            [
                "changed: claude_home/CLAUDE.md",
                "deleted: memory/b.md",
                "new: memory/c.md",
            ],
        )

    def test_free_space_check_names_the_folder(self) -> None:
        with self.assertRaisesRegex(workspace.WorkspaceError, "MiB free"):
            workspace.check_free_space(self.root / "ws", minimum=10**18)

    def test_pinned_clone_cannot_push_and_leaves_the_source_alone(
        self,
    ) -> None:
        source = self.root / "work"
        commit = make_repo(source)
        (source / "notes.txt").write_text("uncommitted\n")
        dest = self.root / "ws" / "clone"
        dest.parent.mkdir()
        workspace.clone_pinned(source, dest, commit)
        self.assertEqual(git(dest, "rev-parse", "HEAD"), commit)
        self.assertEqual(
            git(dest, "remote", "get-url", "origin"),
            "https://example.invalid/team/repo.git",
        )
        self.assertEqual(
            git(dest, "remote", "get-url", "--push", "origin"),
            workspace.PUSH_DISABLED_URL,
        )
        self.assertEqual(git(source, "status", "--porcelain"), "M notes.txt")

    def shared_clone_with_merged_work(self) -> tuple[Path, str, str, str]:
        """A shared clone, a base commit, a feature commit on top of it and
        a commit merged to the default branch after the base."""
        source = self.root / "work"
        base = make_repo(source)
        feature = commit_file(source, "feature.txt")
        git(source, "reset", "-q", "--hard", base)
        merged = commit_file(source, "merged-later.txt")
        git(source, "tag", "v1", base)
        shared = self.root / "ws" / "clone"
        shared.parent.mkdir()
        workspace.clone_pinned(source, shared, merged)
        return shared, base, feature, merged

    def test_a_run_repository_holds_no_work_merged_after_its_start(
        self,
    ) -> None:
        shared, base, feature, merged = self.shared_clone_with_merged_work()
        repo = self.root / "ws" / "w" / "ab" / "work"
        workspace.clone_for_run(shared, repo, "work-ab", feature, base)
        self.assertEqual(git(repo, "branch", "--show-current"), "work-ab")
        self.assertEqual(git(repo, "rev-parse", "HEAD"), feature)
        self.assertEqual(git(repo, "rev-parse", "origin/main"), base)
        self.assertEqual(git(repo, "status", "--porcelain"), "")
        self.assertEqual(
            git(repo, "for-each-ref", "--format=%(refname)").split(),
            [
                "refs/heads/work-ab",
                "refs/remotes/origin/HEAD",
                "refs/remotes/origin/main",
            ],
        )
        with self.assertRaises(subprocess.CalledProcessError):
            git(repo, "cat-file", "-e", merged)
        self.assertEqual(
            git(repo, "remote", "get-url", "--push", "origin"),
            workspace.PUSH_DISABLED_URL,
        )

    def test_a_run_repository_follows_the_shared_clone_by_default(
        self,
    ) -> None:
        shared, _, _, merged = self.shared_clone_with_merged_work()
        repo = self.root / "ws" / "w" / "cd" / "work"
        workspace.clone_for_run(shared, repo, "work-cd", "HEAD", None)
        self.assertEqual(git(repo, "rev-parse", "HEAD"), merged)
        self.assertEqual(git(repo, "rev-parse", "origin/main"), merged)

    def test_scaffold_failure_is_reported(self) -> None:
        script = self.root / "fixture.sh"
        script.write_text("echo broken >&2\nexit 3\n")
        with self.assertRaisesRegex(workspace.WorkspaceError, "broken"):
            workspace.run_scaffold(script, self.root)


class TokenFileTest(StagingTestCase):
    def test_token_is_read_only_from_a_private_file(self) -> None:
        token_file = self.root / "token"
        with self.assertRaisesRegex(TokenFileError, "setup-token"):
            read_token(token_file)
        token_file.write_text(TOKEN + "\n")
        token_file.chmod(0o644)
        with self.assertRaisesRegex(TokenFileError, "chmod 600"):
            read_token(token_file)
        token_file.chmod(0o600)
        self.assertEqual(read_token(token_file), TOKEN)


class CommandLineTest(StagingTestCase):
    """Runs `cases` and `report` on a hand-built workspace."""

    def setUp(self) -> None:
        super().setUp()
        self.ws = self.root / "ws"
        self.first = make_repo(self.root / "work")
        commit_file(self.root / "work", "merged-later.txt")
        make_repo(self.root / "setup")
        workspace.clone_pinned(
            self.root / "work",
            self.ws / "clone",
            git(self.root / "work", "rev-parse", "HEAD"),
        )
        workspace.copy_memory(self.memory, self.ws / "memory-source")
        workspace.copy_memory(
            self.memory, self.ws / "memory-after", ["feedback-absorbed"]
        )
        (self.ws / "judge-cwd").mkdir()
        snapshot = workspace.snapshot(self.real)
        (self.ws / cli.ISOLATION_FILE).write_text(json.dumps(snapshot))
        self.cases_dir = self.root / "cases"
        self._write_case("profile", control=False)
        self.token_file = self.root / "token"
        self.token_file.write_text(TOKEN)
        self.token_file.chmod(0o600)
        self.bin = fake_claude(self.root / "bin", PLAN)

    def _write_case(self, name: str, control: bool) -> None:
        folder = self.cases_dir / name
        (folder / "graders").mkdir(parents=True)
        (folder / "prompt.md").write_text(
            "---\nallowed_tools: [Read]\n"
            "source_memories: [feedback-absorbed]\n"
            f"control: {str(control).lower()}\n---\n\nWhich profile?\n"
        )
        (folder / "graders" / "names-profile.md").write_text(
            "---\ntype: regex\n---\n\ndev-operator\n"
        )
        (folder / "graders" / "judge.md").write_text(
            "---\ntype: llm\n---\n\nPASS if it names a profile.\n"
        )

    def run_cli(self, command: str, *extra: str) -> tuple[int, str]:
        argv = [
            command,
            "--workspace",
            str(self.ws),
            "--cases-dir",
            str(self.cases_dir),
            "--vault",
            str(self.vault),
            "--memory-dir",
            str(self.memory),
            "--work-clone",
            str(self.root / "work"),
            "--claude-home",
            str(self.home),
            "--setup-repo",
            str(self.root / "setup"),
            "--token-file",
            str(self.token_file),
            "--claude-bin",
            str(self.bin),
            *extra,
        ]
        output = io.StringIO()
        with redirect_stdout(output):
            code = cli.main(argv)
        return code, output.getvalue()

    def seen_folder(self, run: Path) -> Path:
        """The folder holding what one run's model could see."""
        first = (run / "trace.jsonl").read_text().splitlines()[0]
        return Path(json.loads(first)["memory_paths"]["auto"]).parent

    def allowlist_of(self, seen: Path) -> list[str]:
        """The tools the run in `seen` was started with."""
        call = next(
            c
            for c in recorded_calls(self.root / "bin")
            if Path(c["cwd"]).parent == seen
        )
        argv = call["argv"]
        start = argv.index("--allowedTools") + 1
        return [a for a in argv[start:] if not a.startswith("--")]

    def read_rules(self, seen: Path, arm: str) -> list[str]:
        """The reads every run of this setup is allowed."""
        config = self.ws / f"config-{arm}"
        folders = (seen, config / "skills", config / "plugins")
        return [f"Read(/{folder}/**)" for folder in folders]

    def test_dry_run_prints_commands_and_starts_nothing(self) -> None:
        code, output = self.run_cli("cases", "--dry-run")
        self.assertEqual(code, 0)
        self.assertEqual(output.count("# profile/"), 2)
        self.assertIn("CLAUDE_CODE_OAUTH_TOKEN=[REDACTED]", output)
        self.assertFalse((self.ws / "runs").exists())
        self.assertEqual(recorded_calls(self.root / "bin"), [])

    def test_cases_run_both_setups_grade_them_and_report(self) -> None:
        code, _ = self.run_cli("cases")
        self.assertEqual(code, 0)
        for arm, absorbed_present in (("before", True), ("after", False)):
            run = self.ws / "runs" / "profile" / arm / "1"
            grading = json.loads((run / "grading.json").read_text())
            self.assertEqual(
                [v["grader"] for v in grading], ["names-profile", "judge"]
            )
            self.assertEqual([v["passed"] for v in grading], [True, True])
            seen = self.seen_folder(run)
            self.assertEqual(
                (seen / "memory" / "feedback-absorbed.md").exists(),
                absorbed_present,
            )
            self.assertTrue((seen / "work" / "notes.txt").exists())
            branch = subprocess.run(
                ["git", "branch", "--show-current"],
                cwd=seen / "work",
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()
            self.assertEqual(
                self.allowlist_of(seen), ["Read", *self.read_rules(seen, arm)]
            )
            for shown in (str(seen.relative_to(self.ws)), branch):
                self.assertNotIn("profile", shown)
                self.assertNotIn(arm, shown)
        self.assertEqual(len(recorded_calls(self.root / "bin")), 4)

        code, _ = self.run_cli("report")
        self.assertEqual(code, 0)
        page = (self.ws / "report.md").read_text()
        self.assertIn("| profile/after/1 | 0.5000 |", page)
        self.assertIn("- Judge calls: 2, total 0.10 USD", page)
        self.assertIn("- no differences", page)

    def test_a_case_can_start_before_work_that_was_merged_later(self) -> None:
        prompt = self.cases_dir / "profile" / "prompt.md"
        refs = f"base_ref: {self.first}\nupstream_ref: {self.first}\n---\n\n"
        prompt.write_text(prompt.read_text().replace("---\n\n", refs))
        code, _ = self.run_cli("cases", "--arms", "before")
        self.assertEqual(code, 0)
        run = self.ws / "runs" / "profile" / "before" / "1"
        repo = self.seen_folder(run) / "work"
        self.assertEqual(git(repo, "rev-parse", "HEAD"), self.first)
        self.assertEqual(git(repo, "rev-parse", "origin/main"), self.first)
        self.assertFalse((repo / "merged-later.txt").exists())

    def test_report_lists_a_path_outside_the_workspace(self) -> None:
        self.run_cli("cases")
        self.run_cli("report")
        self.assertIn(
            "- profile/after/1: Read /etc/hostname (allowed)",
            (self.ws / "report.md").read_text(),
        )

    def test_an_item_fails_with_the_grader_it_needs(self) -> None:
        graders = self.cases_dir / "profile" / "graders"
        (graders / "draft.md").write_text("---\ntype: regex\n---\n\n^## \n")
        (graders / "judge.md").write_text(
            "---\ntype: llm\nneeds: draft\n---\n\nPASS if no link.\n"
        )
        code, _ = self.run_cli("cases", "--arms", "before")
        self.assertEqual(code, 0)
        run = self.ws / "runs" / "profile" / "before" / "1"
        grading = {
            v["grader"]: v
            for v in json.loads((run / "grading.json").read_text())
        }
        self.assertFalse(grading["draft"]["passed"])
        self.assertFalse(grading["judge"]["passed"])
        self.assertIn("needs draft", grading["judge"]["evidence"])

    def test_runs_side_by_side_all_finish_and_are_graded(self) -> None:
        code, _ = self.run_cli("cases", "--runs", "2", "--jobs", "4")
        self.assertEqual(code, 0)
        graded = sorted(
            str(path.parent.relative_to(self.ws / "runs"))
            for path in (self.ws / "runs").glob("*/*/*/grading.json")
        )
        self.assertEqual(
            graded,
            [
                f"profile/{arm}/{n}"
                for arm in ("after", "before")
                for n in "12"
            ],
        )

    def test_the_clone_keeps_the_remote_default_branch(self) -> None:
        source = self.root / "elsewhere"
        commit = make_repo(source)
        git(source, "update-ref", "refs/remotes/origin/trunk", commit)
        git(source, "update-ref", "refs/remotes/origin/feature", commit)
        git(
            source,
            "symbolic-ref",
            "refs/remotes/origin/HEAD",
            "refs/remotes/origin/trunk",
        )
        git(source, "checkout", "-q", "-b", "feature")
        shared, run = self.root / "shared", self.root / "run"
        workspace.clone_pinned(source, shared, commit)
        workspace.clone_for_run(shared, run, "work", commit, None)
        refs = git(run, "for-each-ref", "--format=%(refname)", "refs/remotes")
        self.assertIn("refs/remotes/origin/trunk", refs)
        self.assertNotIn("feature", refs)

    def test_a_failed_run_is_named_and_the_others_still_finish(self) -> None:
        self._write_case("broken", control=False)
        prompt = self.cases_dir / "broken" / "prompt.md"
        prompt.write_text(
            prompt.read_text().replace(
                "control:", "scaffold_script: scaffold.sh\ncontrol:"
            )
        )
        (self.cases_dir / "broken" / "scaffold.sh").write_text("exit 1\n")
        logging.disable(logging.NOTSET)
        with self.assertLogs("evals.ab_runner", "ERROR") as logged:
            code, _ = self.run_cli("cases")
        self.assertEqual(code, 1)
        log = "\n".join(logged.output)
        self.assertIn("run failed: label=broken/before/1", log)
        self.assertIn("stopped: 2 of 4 runs did not finish", log)
        done = sorted(
            path.parts[-4]
            for path in (self.ws / "runs").glob("*/*/*/grading.json")
        )
        self.assertEqual(done, ["profile", "profile"])

        (self.cases_dir / "broken" / "scaffold.sh").write_text(
            "[ ! -e built-twice ] && touch built-twice\n"
        )
        code, _ = self.run_cli("cases", "--resume")
        self.assertEqual(code, 0)
        seen = self.seen_folder(self.ws / "runs" / "broken" / "before" / "1")
        self.assertEqual(len(list(seen.glob("*/built-twice"))), 1)

    def test_a_refused_token_starts_no_further_run(self) -> None:
        refused = {
            "init": False,
            "stderr": "API Error: 401 authentication_error",
            "exit": 1,
        }
        self.bin = fake_claude(self.root / "bin", [refused])
        code, _ = self.run_cli("cases", "--runs", "3")
        self.assertEqual(code, 1)
        self.assertEqual(len(recorded_calls(self.root / "bin")), 1)

    def test_no_run_starts_after_the_stop_time(self) -> None:
        code, _ = self.run_cli(
            "cases", "--stop-at", "2000-01-01T00:00:00+00:00"
        )
        self.assertEqual(code, 1)
        self.assertEqual(recorded_calls(self.root / "bin"), [])
        code, _ = self.run_cli(
            "cases", "--stop-at", "2999-01-01T00:00:00+00:00"
        )
        self.assertEqual(code, 0)

    def started_runs(self, *limits: str) -> int:
        """Ask for three runs a setup when the first reports 60% used."""

        def reading(share: float) -> dict[str, object]:
            window = {"utilization": share, "resetsAt": time.time() + 7200}
            windows = {"five_hour": window, "seven_day": window}
            return {
                "type": "rate_limit_event",
                "rate_limit_info": {"unifiedWindows": windows},
            }

        events = [reading(0.1), reading(0.6), result_event("done")]
        step = {"lines": events, "judge_lines": PLAN[0]["judge_lines"]}
        self.bin = fake_claude(self.root / "bin", [step])
        code, _ = self.run_cli("cases", "--runs", "3", *limits)
        self.assertEqual(code, 1)
        calls = recorded_calls(self.root / "bin")
        return sum("--json-schema" not in call["argv"] for call in calls)

    def test_a_used_share_of_the_week_holds_back_the_next_run(self) -> None:
        self.assertEqual(self.started_runs("--week-limit", "0.5"), 1)

    def test_a_used_five_hour_window_holds_back_the_next_run(self) -> None:
        in_an_hour = datetime.datetime.fromtimestamp(
            time.time() + 3600, datetime.UTC
        )
        started = self.started_runs(
            "--window-limit", "0.5", "--stop-at", in_an_hour.isoformat()
        )
        self.assertEqual(started, 1)

    def test_notes_are_copied_beside_the_memory_copy(self) -> None:
        (self.ws / "notes-source").mkdir()
        (self.ws / "notes-source" / "plan.md").write_text("a linked note\n")
        self.run_cli("cases")
        for arm in ("before", "after"):
            seen = self.seen_folder(self.ws / "runs" / "profile" / arm / "1")
            self.assertEqual(
                (seen / "notes" / "plan.md").read_text(), "a linked note\n"
            )

    def plan_folder(self, *deleted: str) -> Path:
        folder = self.root / "plan"
        folder.mkdir()
        (folder / "delete.txt").write_text("\n".join(deleted) + "\n")
        return folder

    def test_coverage_names_a_changed_memory_without_a_case(self) -> None:
        folder = self.plan_folder(
            "feedback-absorbed", "feedback-absorbed-later"
        )
        code, output = self.run_cli("coverage", "--after-memory", str(folder))
        self.assertEqual(code, 1)
        self.assertIn("without a case: ['feedback-absorbed-later']", output)
        (folder / "exempt.txt").write_text("feedback-absorbed-later\n")
        code, output = self.run_cli("coverage", "--after-memory", str(folder))
        self.assertEqual(code, 0)
        self.assertIn("without a case: []", output)

    def control_case(self, source: str) -> None:
        """A control case, which tests a memory that is meant to stay."""
        self._write_case("control", control=True)
        prompt = self.cases_dir / "control" / "prompt.md"
        prompt.write_text(
            prompt.read_text().replace("feedback-absorbed", source)
        )

    def test_a_control_case_does_not_cover_a_changed_memory(self) -> None:
        self.control_case("feedback-absorbed-later")
        folder = self.plan_folder("feedback-absorbed-later")
        code, output = self.run_cli("coverage", "--after-memory", str(folder))
        self.assertEqual(code, 1)
        self.assertIn("without a case: ['feedback-absorbed-later']", output)

    def test_staging_builds_the_after_memory_from_a_plan_or_the_cases(
        self,
    ) -> None:
        settings = Settings(self.ws, self.cases_dir, self.real)
        shutil.rmtree(self.ws / "memory-after")
        self.control_case("reference-kept")
        cli._stage_after_memory(settings, None)
        after = self.ws / "memory-after"
        self.assertTrue((after / "reference-kept.md").exists())
        self.assertFalse((after / "feedback-absorbed.md").exists())
        self.assertTrue((after / "feedback-absorbed-later.md").exists())
        shutil.rmtree(after)
        cli._stage_after_memory(
            settings, self.plan_folder("feedback-absorbed-later")
        )
        self.assertTrue((after / "feedback-absorbed.md").exists())
        self.assertFalse((after / "feedback-absorbed-later.md").exists())

    def test_a_second_run_needs_resume_and_then_repeats_nothing(self) -> None:
        self.run_cli("cases")
        code, _ = self.run_cli("cases")
        self.assertEqual(code, 1)
        code, _ = self.run_cli("cases", "--resume")
        self.assertEqual(code, 0)
        self.assertEqual(len(recorded_calls(self.root / "bin")), 4)

    def test_the_cost_cap_stops_before_the_next_run(self) -> None:
        code, _ = self.run_cli("cases", "--max-cost-usd", "0.4")
        self.assertEqual(code, 1)
        self.assertEqual(len(recorded_calls(self.root / "bin")), 1)

    def test_report_names_a_memory_changed_during_the_runs(self) -> None:
        self.run_cli("cases")
        (self.memory / "reference-kept.md").write_text(
            "another session wrote this\n"
        )
        self.run_cli("report")
        self.assertIn(
            "- changed: memory/reference-kept.md",
            (self.ws / "report.md").read_text(),
        )


if __name__ == "__main__":
    unittest.main()
