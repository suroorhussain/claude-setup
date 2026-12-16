"""Settings for one runner invocation, built once by the CLI."""

from __future__ import annotations

import stat
from dataclasses import dataclass
from pathlib import Path

JUDGE_MODEL = "sonnet"


class TokenFileError(Exception):
    """The token file is missing, empty, or readable by other users."""


@dataclass(frozen=True)
class RealPaths:
    """The real folders and the token file a test run must never touch."""

    claude_home: Path
    vault: Path
    memory_dir: Path
    setup_repo: Path
    work_clone: Path
    token_file: Path

    def folders(self) -> tuple[Path, ...]:
        return (
            self.claude_home,
            self.vault,
            self.setup_repo,
            self.work_clone,
        )

    def forbidden(self) -> tuple[Path, ...]:
        """Every path a run's tool calls must not name."""
        return (*self.folders(), self.token_file)


@dataclass(frozen=True)
class Settings:
    workspace: Path
    cases_dir: Path
    real: RealPaths
    claude_bin: str = "claude"
    arms: tuple[str, ...] = ("before", "after")
    runs: int = 1
    model: str = "claude-opus-5-5"
    effort: str = "xhigh"
    max_cost_usd: float = 12.0
    per_run_budget_usd: float = 2.0
    max_turns: int = 30
    timeout_seconds: int = 900
    resume: bool = False
    dry_run: bool = False

    def config_dir(self, arm: str) -> Path:
        return self.workspace / f"config-{arm}"


def read_token(token_file: Path) -> str:
    """Read the sign-in token, refusing a file other users can read.

    Raises:
        TokenFileError: with the command that fixes the problem.
    """
    try:
        mode = token_file.stat().st_mode
    except FileNotFoundError as exc:
        raise TokenFileError(
            f"Token file missing: {token_file}. Run `claude setup-token` "
            "and save the token there."
        ) from exc
    if mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise TokenFileError(
            f"Token file is readable by others. Run: chmod 600 {token_file}"
        )
    token = token_file.read_text().strip()
    if not token:
        raise TokenFileError(f"Token file is empty: {token_file}")
    return token
