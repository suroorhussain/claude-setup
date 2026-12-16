"""Build the staged config folders: before, after and the judge's.

`before` is a copy of the real config folder without credentials, sessions
or history. `after` is that copy plus exactly what the laptop would get.
Nothing here writes to the real config folder.
"""

from __future__ import annotations

import copy
import json
import logging
import shutil
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from evals.ab_runner.settings import RealPaths

logger = logging.getLogger(__name__)

COPIED_ENTRIES = ("CLAUDE.md", "settings.json", "skills", "plugins")
DISABLED_PLUGINS = ("claude-mem@thedotmack",)
GUARDRAILS_PLUGIN = "guardrails@claude-setup"
SKILL_SOURCES = ("global/skills", "skills")
HOME_SPELLINGS = ("~/.claude", "$HOME/.claude")
# Edit covers every tool that writes a file. The laptop's settings may allow
# edits in a real folder; a deny rule wins over an allow rule.
DENIED_TOOLS = ("Read", "Edit")
INSTRUCTION_GLOBS = ("CLAUDE.md", "skills/**/*.md")
PLUGIN_COMMAND_TIMEOUT_SECONDS = 180


class StagingError(Exception):
    """A staged folder could not be built; the message names the path."""


def stage_before(real: RealPaths, dest: Path) -> None:
    """Copy the config entries a session reads, then isolate the copy."""
    _require_absent(dest)
    dest.mkdir(parents=True)
    for entry in COPIED_ENTRIES:
        _copy_entry(real.claude_home / entry, dest / entry)
    settings_file = dest / "settings.json"
    settings = json.loads(settings_file.read_text())
    settings_file.write_text(
        json.dumps(isolate_settings(settings, real), indent=2) + "\n"
    )
    _repoint_plugin_files(dest / "plugins", real.claude_home, dest)
    rewritten = repoint_instructions(dest, (*HOME_SPELLINGS, real.claude_home))
    logger.info("staged config: dest=%s repointed_files=%d", dest, rewritten)


def stage_after(
    before: Path,
    dest: Path,
    setup_repo: Path,
    claude_md: Path,
    real: RealPaths,
) -> None:
    """Copy `before`, then add the skills and the reviewed CLAUDE.md."""
    _require_absent(dest)
    if not claude_md.is_file():
        raise StagingError(f"staged CLAUDE.md missing: {claude_md}")
    shutil.copytree(before, dest)
    _repoint_plugin_files(dest / "plugins", before, dest)
    for source in SKILL_SOURCES:
        for item in sorted((setup_repo / source).iterdir()):
            _replace(item, dest / "skills" / item.name)
    shutil.copyfile(claude_md, dest / "CLAUDE.md")
    rewritten = repoint_instructions(
        dest, (before, *HOME_SPELLINGS, real.claude_home)
    )
    logger.info("staged config: dest=%s repointed_files=%d", dest, rewritten)


def stage_judge(dest: Path) -> None:
    """An empty config folder: no CLAUDE.md, skills or plugins."""
    _require_absent(dest)
    dest.mkdir(parents=True)


def install_guardrails(
    config_dir: Path,
    setup_repo: Path,
    claude_bin: str,
    base_env: Mapping[str, str],
) -> None:
    """Install the guardrails plugin into a staged config with the CLI."""
    env = {**base_env, "CLAUDE_CONFIG_DIR": str(config_dir)}
    steps = (
        [claude_bin, "plugin", "marketplace", "add", str(setup_repo)],
        [claude_bin, "plugin", "install", GUARDRAILS_PLUGIN],
    )
    for command in steps:
        try:
            done = subprocess.run(
                command,
                env=env,
                capture_output=True,
                text=True,
                timeout=PLUGIN_COMMAND_TIMEOUT_SECONDS,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise StagingError(f"could not run {command[1:]}: {exc}") from exc
        if done.returncode != 0:
            raise StagingError(
                f"{' '.join(command[1:])} failed in {config_dir}: "
                f"{done.stderr.strip()[-500:]}"
            )


def isolate_settings(
    settings: dict[str, Any], real: RealPaths
) -> dict[str, Any]:
    """The settings both setups run with: same as the laptop's, but unable
    to read the real folders and without the plugin that writes outside."""
    staged = copy.deepcopy(settings)
    plugins = staged.setdefault("enabledPlugins", {})
    for name in DISABLED_PLUGINS:
        plugins[name] = False
    permissions = staged.setdefault("permissions", {})
    permissions["additionalDirectories"] = []
    deny = list(permissions.get("deny") or [])
    for tool in DENIED_TOOLS:
        deny += [f"{tool}(/{folder}/**)" for folder in real.folders()]
        deny.append(f"{tool}(/{real.token_file})")
    permissions["deny"] = deny
    return staged


def repoint(text: str, old_root: Path, new_root: Path) -> str:
    """Replace paths under `old_root` with the same paths under `new_root`."""
    return text.replace(f"{old_root}/", f"{new_root}/")


def repoint_instructions(
    config_dir: Path, old_roots: Sequence[Path | str]
) -> int:
    """Point CLAUDE.md and the skill files at the staged config folder.

    They name the config folder by its home path ("read ~/.claude/skills/…").
    In a test run that is the real folder, which no run may read, so the
    instruction would be refused in both setups. Returns the files changed.

    Raises:
        StagingError: An instruction file is not readable as text.
    """
    changed = 0
    for pattern in INSTRUCTION_GLOBS:
        for path in sorted(config_dir.glob(pattern)):
            if path.is_file() and _repoint_file(path, old_roots, config_dir):
                changed += 1
    return changed


def _repoint_file(
    path: Path, old_roots: Sequence[Path | str], new_root: Path
) -> bool:
    try:
        text = path.read_text()
    except UnicodeDecodeError as exc:
        raise StagingError(f"not readable as text: {path}") from exc
    new = text
    for old in old_roots:
        new = new.replace(f"{old}/", f"{new_root}/")
    if new == text:
        return False
    path.write_text(new)
    return True


def _repoint_plugin_files(
    plugins: Path, old_root: Path, new_root: Path
) -> None:
    for path in sorted(plugins.glob("*.json")):
        text = path.read_text()
        if f"{old_root}/" in text:
            path.write_text(repoint(text, old_root, new_root))


def _copy_entry(source: Path, dest: Path) -> None:
    if not source.exists():
        raise StagingError(f"missing in the real config folder: {source}")
    _replace(source, dest)


def _replace(source: Path, dest: Path) -> None:
    if dest.is_dir():
        shutil.rmtree(dest)
    if source.is_dir():
        shutil.copytree(source, dest, ignore_dangling_symlinks=True)
    else:
        shutil.copyfile(source, dest)


def _require_absent(dest: Path) -> None:
    if dest.exists():
        raise StagingError(f"already staged, remove it first: {dest}")
