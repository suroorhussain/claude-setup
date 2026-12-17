"""The workspace outside the config folders: the pinned clone, one
repository and one memory copy per run, and the isolation snapshot."""

from __future__ import annotations

import hashlib
import logging
import re
import shutil
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from evals.ab_runner.settings import RealPaths

logger = logging.getLogger(__name__)

MINIMUM_FREE_BYTES = 5 * 1024**3
REMOTE_HEAD = "refs/remotes/origin/HEAD"
PUSH_DISABLED_URL = "push-disabled://no-push-from-eval-clones"
GIT_TIMEOUT_SECONDS = 600
SCAFFOLD_TIMEOUT_SECONDS = 60
INDEX_GLOBS = ("MEMORY.md", "*-index.md")
INDEX_LINK = re.compile(r"\]\([\w.-]+\.md\)")
DELETE_LIST = "delete.txt"
INDEX_LINES = "index-lines.txt"
EXEMPT_LIST = "exempt.txt"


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
    The default branch is the one `source` records for its own remote. Git
    would otherwise take whatever branch `source` has checked out.
    """
    if dest.exists():
        raise WorkspaceError(f"already cloned, remove it first: {dest}")
    fetch_url = _git(source, "remote", "get-url", "origin").strip()
    default = _default_branch(source)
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
    if default:
        _git(dest, "symbolic-ref", REMOTE_HEAD, default)
    _git(dest, "checkout", "--detach", commit)
    _git(dest, "remote", "set-url", "origin", fetch_url)
    _git(dest, "remote", "set-url", "--push", "origin", PUSH_DISABLED_URL)
    logger.info("cloned: dest=%s commit=%s", dest, commit)


def _default_branch(repo: Path) -> str | None:
    """The ref `repo` records as its remote's default branch, if any."""
    try:
        return _git(repo, "symbolic-ref", REMOTE_HEAD).strip()
    except WorkspaceError:
        logger.warning("no default branch recorded for origin: repo=%s", repo)
        return None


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
        REMOTE_HEAD,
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


@dataclass(frozen=True)
class MemoryPlan:
    """The reviewed changes that turn the memory folder into the `after`
    one.

    Read from a folder that holds `delete.txt` (one memory name a line),
    the full new text of every memory that is rewritten (`<name>.md`),
    `index-lines.txt` (the new index line of a rewritten memory) and
    `exempt.txt` (changed memories that need no test case).
    """

    deleted: tuple[str, ...]
    rewritten: tuple[Path, ...]
    index_lines: tuple[str, ...]
    exempt: tuple[str, ...]

    def changed(self) -> tuple[str, ...]:
        """Names of every memory the plan deletes or rewrites."""
        return (*self.deleted, *(path.stem for path in self.rewritten))


def read_memory_plan(folder: Path) -> MemoryPlan:
    if not (folder / DELETE_LIST).is_file():
        raise WorkspaceError(f"memory plan has no {DELETE_LIST}: {folder}")
    return MemoryPlan(
        deleted=_listed(folder / DELETE_LIST),
        rewritten=tuple(sorted(folder.glob("*.md"))),
        index_lines=_listed(folder / INDEX_LINES),
        exempt=_listed(folder / EXEMPT_LIST),
    )


def _listed(path: Path) -> tuple[str, ...]:
    if not path.is_file():
        return ()
    lines = (line.strip() for line in path.read_text().splitlines())
    return tuple(line for line in lines if line and not line.startswith("#"))


def apply_memory_plan(source: Path, dest: Path, plan: MemoryPlan) -> None:
    """Copy the memory folder to `dest` and apply the plan to the copy.

    Raises:
        WorkspaceError: when the plan names a memory the folder lacks.
    """
    unknown = [
        name
        for name in plan.changed()
        if not (source / f"{name}.md").is_file()
    ]
    if unknown:
        raise WorkspaceError(f"memory plan names no such memory: {unknown}")
    copy_memory(source, dest, plan.deleted)
    for path in plan.rewritten:
        shutil.copyfile(path, dest / path.name)
    for pattern in INDEX_GLOBS:
        for index in dest.glob(pattern):
            index.write_text(
                replace_index_lines(index.read_text(), plan.index_lines)
            )


def replace_index_lines(text: str, lines: Sequence[str]) -> str:
    """Swap each index line for the given line that links the same file."""
    by_link = {_link(line): line for line in lines}
    swapped = [by_link.get(_link(line), line) for line in text.splitlines()]
    return "\n".join(swapped) + "\n"


def _link(line: str) -> str:
    """The `(name.md)` an index line links to, or the line itself."""
    match = INDEX_LINK.search(line)
    return match.group(0) if match else line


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
