"""Tests for starting a run: the command, the environment, the guard,
the timeout, the retries and the token handling."""

from __future__ import annotations

import json
import tempfile
import time
import unittest
from pathlib import Path

from ab_support import (
    TOKEN,
    assistant_text,
    fake_claude,
    quiet_logging,
    recorded_calls,
    result_event,
)
from evals.ab_runner.runs import (
    REDACTED,
    STDERR_FILE,
    TRACE_FILE,
    AuthRejectedError,
    IsolationError,
    Launch,
    RunError,
    RunSpec,
    TokenLeakError,
    UsageLimitError,
    build_command,
    build_env,
    describe,
    execute,
    load_finished,
    run_with_retry,
)

OK_STEP = {"lines": [assistant_text("hello"), result_event("done", cost=0.4)]}
NO_RESULT_STEP = {"lines": [assistant_text("hello")], "exit": 1}


class RunTestCase(unittest.TestCase):
    def setUp(self) -> None:
        quiet_logging(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.workspace = self.root / "ws"
        self.bin_dir = self.root / "bin"
        (self.workspace / "repo").mkdir(parents=True)
        self.delays: list[float] = []

    def spec(self, **changes: object) -> RunSpec:
        fields = {
            "label": "case/before/1",
            "prompt": "Do the thing.",
            "cwd": self.workspace / "repo",
            "config_dir": self.workspace / "config-before",
            "out_dir": self.workspace / "runs" / "case" / "before" / "1",
            "model": "claude-opus-5-5",
            "memory_dir": self.workspace / "runs" / "memory",
            **changes,
        }
        return RunSpec(**fields)

    def launch(self, plan: list[dict]) -> Launch:
        script = fake_claude(self.bin_dir, plan)
        env = {
            "HOME": str(self.root),
            "PATH": "/usr/bin:/bin",
            "ANTHROPIC_API_KEY": "k",
        }
        return Launch(str(script), TOKEN, self.workspace, env)

    def run_spec(self, plan: list[dict], **changes: object) -> object:
        return run_with_retry(
            self.spec(**changes), self.launch(plan), self.delays.append
        )


class BuildCommandTest(RunTestCase):
    def test_agent_run_has_the_isolation_and_limit_flags(self) -> None:
        spec = self.spec(
            effort="xhigh", allowed_tools=("Read", "Bash(git log:*)")
        )
        command = build_command(spec, "claude")
        self.assertEqual(command[:3], ["claude", "-p", "Do the thing."])
        for flag in (
            "--strict-mcp-config",
            "--verbose",
            "--no-session-persistence",
        ):
            self.assertIn(flag, command)
        self.assertEqual(
            command[command.index("--permission-mode") + 1], "dontAsk"
        )
        self.assertEqual(command[command.index("--effort") + 1], "xhigh")
        settings = json.loads(command[command.index("--settings") + 1])
        self.assertEqual(
            settings, {"autoMemoryDirectory": str(spec.memory_dir)}
        )
        self.assertEqual(
            command[-3:], ["--allowedTools", "Read", "Bash(git log:*)"]
        )
        self.assertNotIn("--bare", command)

    def test_judge_run_has_no_tools_and_a_schema(self) -> None:
        spec = self.spec(
            memory_dir=None,
            no_tools=True,
            system_prompt="role",
            json_schema="{}",
        )
        command = build_command(spec, "claude")
        self.assertEqual(command[command.index("--tools") + 1], "")
        self.assertEqual(command[command.index("--system-prompt") + 1], "role")
        self.assertEqual(command[command.index("--json-schema") + 1], "{}")
        for absent in ("--effort", "--settings", "--allowedTools"):
            self.assertNotIn(absent, command)

    def test_environment_holds_only_what_the_run_needs(self) -> None:
        env = build_env(self.spec(), self.launch([OK_STEP]))
        self.assertEqual(
            sorted(env),
            ["CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CONFIG_DIR", "HOME", "PATH"],
        )
        self.assertEqual(
            env["CLAUDE_CONFIG_DIR"], str(self.workspace / "config-before")
        )

    def test_dry_run_text_never_shows_the_token(self) -> None:
        text = describe(self.spec(), self.launch([OK_STEP]))
        self.assertNotIn(TOKEN, text)
        self.assertIn(f"CLAUDE_CODE_OAUTH_TOKEN={REDACTED}", text)
        self.assertIn('"Do the thing."', text)


class ExecuteTest(RunTestCase):
    def test_a_finished_run_is_saved_and_returned(self) -> None:
        trace = self.run_spec([OK_STEP])
        self.assertEqual(trace.answer, "done")
        self.assertEqual(trace.cost_usd, 0.4)
        self.assertEqual(self.delays, [])
        call = recorded_calls(self.bin_dir)[0]
        self.assertEqual(call["cwd"], str(self.workspace / "repo"))
        self.assertNotIn("ANTHROPIC_API_KEY", call["env"])
        self.assertTrue((self.spec().out_dir / TRACE_FILE).exists())

    def test_memory_outside_the_workspace_stops_the_run(self) -> None:
        outside = {
            "memory": str(self.root / "real-vault" / "memory"),
            "sleep": 30,
        }
        started = time.monotonic()
        with self.assertRaisesRegex(IsolationError, "inside the workspace"):
            self.run_spec([{**OK_STEP, **outside}])
        self.assertLess(time.monotonic() - started, 10)
        self.assertEqual(self.delays, [])

    def test_a_run_past_its_timeout_is_stopped_and_retried_once(self) -> None:
        slow = {"lines": [assistant_text("working")], "sleep": 30}
        with self.assertRaisesRegex(RunError, "timeout after 2 tries"):
            self.run_spec([slow], timeout_seconds=1)
        self.assertEqual(self.delays, [60])
        self.assertEqual(len(recorded_calls(self.bin_dir)), 2)

    def test_a_run_without_a_result_is_retried_then_succeeds(self) -> None:
        trace = self.run_spec([NO_RESULT_STEP, OK_STEP])
        self.assertEqual(trace.answer, "done")
        self.assertEqual(self.delays, [60])

    def test_three_failures_raise_after_two_retries(self) -> None:
        with self.assertRaisesRegex(RunError, "failed after 3 tries"):
            self.run_spec([NO_RESULT_STEP])
        self.assertEqual(self.delays, [60, 120])

    def test_a_rejected_token_is_not_retried(self) -> None:
        rejected = {
            "lines": [],
            "stderr": "API Error: 401 authentication_error",
            "exit": 1,
        }
        with self.assertRaisesRegex(AuthRejectedError, "setup-token"):
            self.run_spec([rejected])
        self.assertEqual(len(recorded_calls(self.bin_dir)), 1)

    def test_a_usage_limit_stops_with_the_resume_hint(self) -> None:
        limited = {
            "lines": [],
            "stderr": "Claude usage limit reached",
            "exit": 1,
        }
        with self.assertRaisesRegex(UsageLimitError, "--resume"):
            self.run_spec([limited])
        self.assertEqual(self.delays, [])

    def test_a_run_that_hit_its_turn_limit_is_graded_as_it_is(self) -> None:
        capped = result_event("", subtype="error_max_turns", is_error=True)
        outcome = execute(self.spec(), self.launch([{"lines": [capped]}]))
        self.assertEqual(outcome.status, "ok")

    def test_a_clean_answer_about_sign_in_errors_is_not_an_error(self) -> None:
        answer = "The 401 authentication error means you hit your limit."
        step = {"lines": [result_event(answer)], "stderr": "warning: slow"}
        outcome = execute(self.spec(), self.launch([step]))
        self.assertEqual(outcome.status, "ok")

    def test_a_token_in_the_output_is_redacted_and_reported(self) -> None:
        with self.assertRaises(TokenLeakError):
            self.run_spec([{**OK_STEP, "print_token": True}])
        stderr = (self.spec().out_dir / STDERR_FILE).read_text()
        self.assertNotIn(TOKEN, stderr)
        self.assertIn(REDACTED, stderr)


class LoadFinishedTest(RunTestCase):
    def test_returns_none_until_a_run_has_a_result(self) -> None:
        spec = self.spec()
        self.assertIsNone(load_finished(spec))
        execute(spec, self.launch([NO_RESULT_STEP]))
        self.assertIsNone(load_finished(spec))
        execute(spec, self.launch([OK_STEP]))
        self.assertEqual(load_finished(spec).answer, "done")


if __name__ == "__main__":
    unittest.main()
