"""The workspace outside the config folders: the pinned clone, one
repository and one memory copy per run, and the isolation snapshot."""

from __future__ import annotations

import hashlib
import logging
import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path

from evals.ab_runner.settings import RealPaths

logger = logging.getLogger(__name__)

MINIMUM_FREE_BYTES = 5 * 1024**3
PUSH_DISABLED_URL = "push-disabled://no-push-from-eval-clones"
GIT_TIMEOUT_SECONDS = 600
SCAFFOLD_TIMEOUT_SECONDS = 60
INDEX_GLOBS = ("MEMORY.md", "*-index.md")


class WorkspaceError(Exception):
    """A workspace step failed; the message names the path or command."""


def check_free_space(folder: Path, minimum: int = MINIMUM_FREE_BYTES) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(folder).free
    if free < minimum:
        raise WorkspaceError(
            f"only {free // 1024**2} MiB free at {folder}; "
            f"{minimum // 1024**2} MiB needed"
        )


def clone_pinned(source: Path, dest: Path, commit: str) -> None:
    """Clone a local repo at one commit, unable to push anywhere.

    The clone reads `source` and never writes to it. Remote-tracking refs
    are copied too, so a commit only reachable from them can be pinned.
    """
    if dest.exists():
        raise WorkspaceError(f"already cloned, remove it first: {dest}")
    fetch_url = _git(source, "remote", "get-url", "origin").strip()
    _git(
        None,
        "clone",
        "--no-hardlinks",
        "--no-checkout",
        str(source),
        str(dest),
    )
    _git(
        dest,
        "fetch",
        str(source),
        "+refs/remotes/origin/*:refs/remotes/origin/*",
    )
    _git(dest, "checkout", "--detach", commit)
    _git(dest, "remote", "set-url", "origin", fetch_url)
    _git(dest, "remote", "set-url", "--push", "origin", PUSH_DISABLED_URL)
    logger.info("cloned: dest=%s commit=%s", dest, commit)


def clone_for_run(
    shared: Path, dest: Path, branch: str, head: str, upstream: str | None
) -> None:
    """Give one run its own repository, holding only what the case shows.

    The repository has the history of `head` on a new local branch and one
    remote branch, the shared clone's default one. `upstream` moves that
    remote branch to an earlier commit. Work that was merged after the
    case's starting point is then absent: no branch names it and the
    repository holds none of its objects, so a run cannot find that the
    change it is asked about already shipped.
    """
    default = _git(shared, "rev-parse", "--abbrev-ref", "origin/HEAD").strip()
    fetch_url = _git(shared, "remote", "get-url", "origin").strip()
    dest.parent.mkdir(parents=True, exist_ok=True)
    _git(None, "init", "--quiet", str(dest))
    _git(
        dest,
        "fetch",
        "--quiet",
        "--no-tags",
        str(shared),
        f"+{upstream or default}:refs/remotes/{default}",
        f"+{head}:refs/heads/{branch}",
    )
    _git(dest, "checkout", "--quiet", branch)
    _git(dest, "remote", "add", "origin", fetch_url)
    _git(dest, "remote", "set-url", "--push", "origin", PUSH_DISABLED_URL)
    _git(
        dest,
        "symbolic-ref",
        "refs/remotes/origin/HEAD",
        f"refs/remotes/{default}",
    )


def run_scaffold(script: Path, repo: Path) -> None:
    """Run a case's fixture script inside the run's repository."""
    try:
        done = subprocess.run(
            ["bash", str(script)],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=SCAFFOLD_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise WorkspaceError(
            f"scaffold script {script} did not run: {exc}"
        ) from exc
    if done.returncode != 0:
        raise WorkspaceError(
            f"scaffold script {script} failed: {done.stderr.strip()[-500:]}"
        )


def copy_memory(
    real_memory: Path, dest: Path, omit: Sequence[str] = ()
) -> None:
    """Copy the memory folder, leaving out the named memories.

    Args:
        omit: memory names without `.md`. Their files are not copied, and
            index lines that link to them are dropped.
    """
    shutil.copytree(real_memory, dest)
    for name in omit:
        (dest / f"{name}.md").unlink(missing_ok=True)
    if not omit:
        return
    for pattern in INDEX_GLOBS:
        for index in dest.glob(pattern):
            index.write_text(drop_index_lines(index.read_text(), omit))


def drop_index_lines(text: str, omitted: Sequence[str]) -> str:
    """Remove the lines that link to an omitted memory."""
    markers = [m for name in omitted for m in (f"({name}.md)", f"[[{name}]]")]
    kept = [
        line
        for line in text.splitlines(keepends=True)
        if not any(marker in line for marker in markers)
    ]
    return "".join(kept)


def changed_since_baseline(
    baseline: Path, root: Path, memory_dir: Path, names: Sequence[str]
) -> list[str]:
    """Names whose file no longer matches its hash in the baseline file.

    The baseline holds `sha256sum` lines with paths relative to `root`.
    """
    recorded = dict(
        reversed(line.split("  ", 1))
        for line in baseline.read_text().splitlines()
    )
    changed = []
    for name in names:
        path = memory_dir / f"{name}.md"
        key = str(path.relative_to(root))
        if not path.is_file() or recorded.get(key) != _file_hash(path):
            changed.append(name)
    return changed


def snapshot(real: RealPaths) -> dict[str, str]:
    """Hashes of everything a test run must leave untouched."""
    state = {
        "claude_home/CLAUDE.md": _file_hash(real.claude_home / "CLAUDE.md"),
        "claude_home/settings.json": _file_hash(
            real.claude_home / "settings.json"
        ),
        "work_clone/HEAD": _git(real.work_clone, "rev-parse", "HEAD").strip(),
        "work_clone/status": _text_hash(
            _git(
                real.work_clone, "--no-optional-locks", "status", "--porcelain"
            )
        ),
    }
    for path in sorted((real.claude_home / "skills").iterdir()):
        hashed = _tree_hash(path) if path.is_dir() else _file_hash(path)
        state[f"claude_home/skills/{path.name}"] = hashed
    for path in sorted(real.memory_dir.glob("*.md")):
        state[f"memory/{path.name}"] = _file_hash(path)
    return state


def diff_snapshots(before: dict[str, str], after: dict[str, str]) -> list[str]:
    """What differs between two snapshots, one line per difference."""
    lines = []
    for key in sorted(before.keys() | after.keys()):
        if key not in after:
            lines.append(f"deleted: {key}")
        elif key not in before:
            lines.append(f"new: {key}")
        elif before[key] != after[key]:
            lines.append(f"changed: {key}")
    return lines


def _file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _text_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _tree_hash(folder: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        digest.update(str(path.relative_to(folder)).encode())
        digest.update(_file_hash(path).encode())
    return digest.hexdigest()


def _git(repo: Path | None, *args: str) -> str:
    command = ["git", *(["-C", str(repo)] if repo else []), *args]
    try:
        done = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise WorkspaceError(
            f"git {' '.join(args)} did not run: {exc}"
        ) from exc
    if done.returncode != 0:
        raise WorkspaceError(
            f"git {' '.join(args)} failed: {done.stderr.strip()[-500:]}"
        )
    return done.stdout
