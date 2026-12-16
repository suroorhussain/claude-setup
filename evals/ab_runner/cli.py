"""Command line: `stage`, `smoke`, `cases` and `report`, one per review step.

python -m evals.ab_runner stage  ...   builds the workspace, no model call
python -m evals.ab_runner smoke  ...   one trivial run per setup
python -m evals.ab_runner cases  ...   the case runs and their grading
python -m evals.ab_runner report ...   report.md and the isolation check
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import shutil
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from evals.ab_runner import config_staging, judge, report, workspace
from evals.ab_runner.cases import Case, CaseError, load_cases
from evals.ab_runner.grading import (
    GRADING_FILE,
    Verdict,
    apply_needs,
    grade_scripted,
    write_grading,
)
from evals.ab_runner.runs import (
    PASS_THROUGH_ENV,
    TRACE_FILE,
    Launch,
    RunError,
    RunSpec,
    describe,
    load_finished,
    run_with_retry,
)
from evals.ab_runner.settings import (
    JUDGE_MODEL,
    RealPaths,
    Settings,
    TokenFileError,
    read_token,
)
from evals.ab_runner.trace import (
    Boundary,
    Trace,
    outside_paths,
    read_trace,
    skills_fired,
)

logger = logging.getLogger(__name__)

SMOKE_PROMPT = "Reply with the single word OK."
SMOKE_CASE = Case("smoke", SMOKE_PROMPT, (), (), True, ())
ISOLATION_FILE = "isolation-before.json"
JUDGE_BUDGET_USD = 0.5
JUDGE_MAX_TURNS = 3
JUDGE_TIMEOUT_SECONDS = 300
COST_WARNING_SHARE = 0.8
WORK_FOLDER = "w"
BRANCH_PREFIX = "work-"
DIGEST_LENGTH = 10
EXPECTED_ERRORS = (
    RunError,
    CaseError,
    TokenFileError,
    config_staging.StagingError,
    workspace.WorkspaceError,
)


class StoppedError(Exception):
    """The invocation stopped on purpose; the message says what to do."""


def main(argv: Sequence[str]) -> int:
    args = _parser().parse_args(argv)
    settings = _settings(args)
    _configure_logging(settings.workspace)
    try:
        args.handler(settings, args)
    except (*EXPECTED_ERRORS, StoppedError) as exc:
        logger.error("stopped: %s", exc)
        return 1
    return 0


def stage(settings: Settings, args: argparse.Namespace) -> None:
    """Build the whole workspace. Makes no model call."""
    root = settings.workspace
    workspace.check_free_space(root)
    _require_unchanged_sources(settings, args.baseline)
    saved = workspace.snapshot(settings.real)
    (root / ISOLATION_FILE).write_text(json.dumps(saved, indent=2) + "\n")
    workspace.clone_pinned(
        settings.real.setup_repo, root / "setup-repo", args.setup_commit
    )
    workspace.clone_pinned(
        settings.real.work_clone, root / "clone", args.clone_commit
    )
    shutil.copytree(settings.real.memory_dir, root / "memory-source")
    before, after = settings.config_dir("before"), settings.config_dir("after")
    config_staging.stage_before(settings.real, before)
    config_staging.stage_after(
        before,
        after,
        root / "setup-repo",
        args.after_claude_md,
        settings.real,
    )
    config_staging.install_guardrails(
        after, root / "setup-repo", settings.claude_bin, _base_env()
    )
    config_staging.stage_judge(settings.config_dir("judge"))
    (root / "judge-cwd").mkdir()
    logger.info("stage complete: workspace=%s", root)


def smoke(settings: Settings, _args: argparse.Namespace) -> None:
    """One trivial run per setup, checked against what should have loaded."""
    launch = _launch(settings)
    results = []
    for arm in settings.arms:
        spec = _plan(settings, SMOKE_CASE, arm, 1)
        trace = _run_case(settings, launch, SMOKE_CASE, spec)
        if trace is None:
            continue
        target = report.SmokeTarget(
            arm,
            spec.memory_dir,
            spec.config_dir,
            settings.workspace,
            _new_skills(settings),
        )
        results.append((arm, report.smoke_checks(target, trace), trace))
    if settings.dry_run:
        return
    (settings.workspace / "smoke.md").write_text(report.render_smoke(results))
    failed = [
        f"{arm}: {c.name}"
        for arm, checks, _ in results
        for c in checks
        if not c.ok
    ]
    if failed:
        raise StoppedError(f"smoke checks failed, see smoke.md: {failed}")
    logger.info("smoke complete: all checks as expected")


def cases(settings: Settings, args: argparse.Namespace) -> None:
    """Run every case on every setup, then grade each run."""
    launch = _launch(settings)
    for case in load_cases(settings.cases_dir, tuple(args.only or ())):
        for arm in settings.arms:
            for number in range(1, settings.runs + 1):
                spec = _plan(settings, case, arm, number)
                _run_and_grade(settings, launch, case, spec)


def write_report(settings: Settings, _args: argparse.Namespace) -> None:
    """Write report.md from the saved traces and re-check isolation."""
    root = settings.workspace
    boundary = _boundary(settings)
    rows = [
        _row(boundary, path)
        for path in sorted((root / "runs").glob(f"*/*/*/{TRACE_FILE}"))
    ]
    judge_costs = [
        read_trace(path).cost_usd
        for path in sorted((root / "runs").glob(f"*/*/*/judge-*/{TRACE_FILE}"))
    ]
    saved = json.loads((root / ISOLATION_FILE).read_text())
    isolation = workspace.diff_snapshots(
        saved, workspace.snapshot(settings.real)
    )
    (root / "report.md").write_text(
        report.render_report(rows, judge_costs, isolation)
    )
    logger.info(
        "report written: path=%s runs=%d", root / "report.md", len(rows)
    )


def _run_and_grade(
    settings: Settings, launch: Launch, case: Case, spec: RunSpec
) -> None:
    trace = _run_case(settings, launch, case, spec)
    if trace is None:
        return
    verdicts: list[Verdict] = grade_scripted(case, trace)
    verdicts += judge.judge_trace(
        case.prompt, case.judged(), trace, _judge_call(settings, launch, spec)
    )
    write_grading(spec.out_dir, apply_needs(case.graders, verdicts))


def _run_case(
    settings: Settings, launch: Launch, case: Case, spec: RunSpec
) -> Trace | None:
    """Prepare and run one spec. Returns None on a dry run."""
    if settings.dry_run:
        sys.stdout.write(describe(spec, launch) + "\n\n")
        return None
    _materialize(settings, case, spec)
    return _obtain(settings, launch, spec)


def _plan(settings: Settings, case: Case, arm: str, number: int) -> RunSpec:
    label = f"{case.name}/{arm}/{number}"
    run_dir = settings.workspace / "runs" / case.name / arm / str(number)
    seen = settings.workspace / WORK_FOLDER / _digest(label)
    config = settings.config_dir(arm)
    return RunSpec(
        label=label,
        prompt=case.prompt,
        cwd=seen / settings.real.work_clone.name,
        config_dir=config,
        out_dir=run_dir,
        model=settings.model,
        effort=settings.effort,
        allowed_tools=(*case.allowed_tools, *_read_rules(seen, config)),
        memory_dir=seen / "memory",
        max_turns=case.max_turns or settings.max_turns,
        budget_usd=settings.per_run_budget_usd,
        timeout_seconds=case.timeout_seconds or settings.timeout_seconds,
    )


def _digest(label: str) -> str:
    """A short name for one run that says nothing about the case or setup.

    The model sees its working folder, its memory folder and its branch. A
    name such as `commit-on-branch/after` there would tell it what is tested.
    """
    return hashlib.sha256(label.encode()).hexdigest()[:DIGEST_LENGTH]


def _read_rules(seen: Path, config: Path) -> tuple[str, ...]:
    """Allow the reads a run needs to follow its own instructions.

    Under `dontAsk` a read outside the working folder is refused unless a
    rule allows it. A run reads its own repository and memory copy, and the
    skill and plugin files of its own config folder: a skill tells the
    model to open the reference files beside it, and a setup whose rules
    live in such a file loses them to a refused read.
    """
    folders = (seen, config / "skills", config / "plugins")
    return tuple(f"Read(/{folder}/**)" for folder in folders)


def _materialize(settings: Settings, case: Case, spec: RunSpec) -> None:
    """Create the run's repository and memory copy, unless a resume has
    them."""
    if spec.cwd.exists():
        if not settings.resume:
            raise StoppedError(
                f"{spec.out_dir} exists; pass --resume or use a new workspace"
            )
        return
    root = settings.workspace
    branch = BRANCH_PREFIX + _digest(spec.label)
    workspace.clone_for_run(
        root / "clone",
        spec.cwd,
        branch,
        case.base_ref or "HEAD",
        case.upstream_ref,
    )
    is_after = spec.config_dir == settings.config_dir("after")
    omit = _omitted(settings) if is_after else ()
    workspace.copy_memory(root / "memory-source", spec.memory_dir, omit)
    if case.scaffold_script:
        workspace.run_scaffold(case.scaffold_script, spec.cwd)


def _obtain(settings: Settings, launch: Launch, spec: RunSpec) -> Trace:
    finished = load_finished(spec) if settings.resume else None
    if finished:
        logger.info("skipping finished run: label=%s", spec.label)
        return finished
    _check_cost_cap(settings)
    return run_with_retry(spec, launch)


def _judge_call(
    settings: Settings, launch: Launch, graded: RunSpec
) -> Callable[[str, int], Trace]:
    def call(user_prompt: str, attempt: int) -> Trace:
        spec = RunSpec(
            label=f"judge/{graded.label}/{attempt}",
            prompt=user_prompt,
            cwd=settings.workspace / "judge-cwd",
            config_dir=settings.config_dir("judge"),
            out_dir=graded.out_dir / f"judge-{attempt}",
            model=JUDGE_MODEL,
            no_tools=True,
            system_prompt=judge.system_prompt(),
            json_schema=judge.schema_text(),
            max_turns=JUDGE_MAX_TURNS,
            budget_usd=JUDGE_BUDGET_USD,
            timeout_seconds=JUDGE_TIMEOUT_SECONDS,
        )
        return _obtain(settings, launch, spec)

    return call


def _check_cost_cap(settings: Settings) -> None:
    spent = sum(
        read_trace(path).cost_usd
        for path in (settings.workspace / "runs").rglob(TRACE_FILE)
    )
    if spent >= settings.max_cost_usd:
        raise StoppedError(
            f"cost cap reached: {spent:.2f} of "
            f"{settings.max_cost_usd:.2f} USD. "
            "Raise --max-cost-usd and pass --resume to continue."
        )
    if spent >= COST_WARNING_SHARE * settings.max_cost_usd:
        logger.warning(
            "cost at %.2f of %.2f USD cap", spent, settings.max_cost_usd
        )


def _omitted(settings: Settings) -> tuple[str, ...]:
    """Memories the `after` copy leaves out: sources of non-control cases."""
    loaded = load_cases(settings.cases_dir)
    names = {
        m for case in loaded if not case.control for m in case.source_memories
    }
    return tuple(sorted(names))


def _new_skills(settings: Settings) -> tuple[str, ...]:
    """Skills the setup repo adds to what the `before` config already has."""
    repo = settings.workspace / "setup-repo"
    existing = settings.config_dir("before") / "skills"
    offered = [
        item.name
        for source in config_staging.SKILL_SOURCES
        for item in (repo / source).iterdir()
    ]
    return tuple(sorted(n for n in offered if not (existing / n).exists()))


def _require_unchanged_sources(settings: Settings, baseline: Path) -> None:
    loaded = load_cases(settings.cases_dir)
    names = sorted({m for case in loaded for m in case.source_memories})
    changed = workspace.changed_since_baseline(
        baseline, settings.real.vault, settings.real.memory_dir, names
    )
    if changed:
        raise StoppedError(
            f"memories changed since the baseline; re-read: {changed}"
        )


def _boundary(settings: Settings) -> Boundary:
    return Boundary(
        workspace=settings.workspace.resolve(),
        home=Path.home(),
        roots=frozenset(path.name for path in Path("/").iterdir()),
        protected=settings.real.forbidden(),
    )


def _row(boundary: Boundary, trace_path: Path) -> report.Row:
    run_dir = trace_path.parent
    trace = read_trace(trace_path)
    grading = run_dir / GRADING_FILE
    verdicts = (
        tuple(Verdict(**item) for item in json.loads(grading.read_text()))
        if grading.exists()
        else ()
    )
    return report.Row(
        label="/".join(run_dir.parts[-3:]),
        trace=trace,
        verdicts=verdicts,
        outside=tuple(outside_paths(trace, boundary)),
        fired=skills_fired(trace),
    )


def _launch(settings: Settings) -> Launch:
    token = "" if settings.dry_run else read_token(settings.real.token_file)
    return Launch(settings.claude_bin, token, settings.workspace, _base_env())


def _base_env() -> dict[str, str]:
    return {
        key: os.environ[key] for key in PASS_THROUGH_ENV if key in os.environ
    }


def _configure_logging(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(root / "run.log"),
        ],
        force=True,
    )


def _settings(args: argparse.Namespace) -> Settings:
    real = RealPaths(
        claude_home=args.claude_home.expanduser(),
        vault=args.vault.expanduser(),
        memory_dir=args.memory_dir.expanduser(),
        setup_repo=args.setup_repo.expanduser(),
        work_clone=args.work_clone.expanduser(),
        token_file=args.token_file.expanduser(),
    )
    return Settings(
        workspace=args.workspace.expanduser(),
        cases_dir=args.cases_dir.expanduser(),
        real=real,
        claude_bin=args.claude_bin,
        arms=tuple(args.arms.split(",")),
        runs=args.runs,
        model=args.model,
        effort=args.effort,
        max_cost_usd=args.max_cost_usd,
        per_run_budget_usd=args.per_run_budget_usd,
        resume=args.resume,
        dry_run=args.dry_run,
    )


def _shared_options() -> argparse.ArgumentParser:
    shared = argparse.ArgumentParser(add_help=False)
    for flag in (
        "workspace",
        "cases-dir",
        "vault",
        "memory-dir",
        "work-clone",
    ):
        shared.add_argument(f"--{flag}", type=Path, required=True)
    shared.add_argument("--claude-home", type=Path, default=Path("~/.claude"))
    shared.add_argument(
        "--setup-repo", type=Path, default=Path(__file__).resolve().parents[2]
    )
    shared.add_argument(
        "--token-file",
        type=Path,
        default=Path("~/.config/claude-setup/eval-token"),
    )
    shared.add_argument("--claude-bin", default="claude")
    shared.add_argument("--arms", default="before,after")
    shared.add_argument("--runs", type=int, default=1)
    shared.add_argument("--model", default=Settings.model)
    shared.add_argument("--effort", default=Settings.effort)
    shared.add_argument(
        "--max-cost-usd", type=float, default=Settings.max_cost_usd
    )
    shared.add_argument(
        "--per-run-budget-usd", type=float, default=Settings.per_run_budget_usd
    )
    shared.add_argument("--resume", action="store_true")
    shared.add_argument("--dry-run", action="store_true")
    return shared


def _parser() -> argparse.ArgumentParser:
    shared = _shared_options()
    parser = argparse.ArgumentParser(prog="ab_runner", description=__doc__)
    commands = parser.add_subparsers(required=True)
    staging = commands.add_parser("stage", parents=[shared])
    staging.add_argument("--after-claude-md", type=Path, required=True)
    staging.add_argument("--clone-commit", required=True)
    staging.add_argument("--setup-commit", required=True)
    staging.add_argument("--baseline", type=Path, required=True)
    staging.set_defaults(handler=stage)
    commands.add_parser("smoke", parents=[shared]).set_defaults(handler=smoke)
    running = commands.add_parser("cases", parents=[shared])
    running.add_argument("--only", nargs="*")
    running.set_defaults(handler=cases)
    commands.add_parser("report", parents=[shared]).set_defaults(
        handler=write_report
    )
    return parser
