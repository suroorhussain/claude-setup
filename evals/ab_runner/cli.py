"""Command line: `stage`, `coverage`, `smoke`, `cases` and `report`.

python -m evals.ab_runner stage    ...   builds the workspace, no model call
python -m evals.ab_runner coverage ...   changed memories without a case
python -m evals.ab_runner smoke    ...   one trivial run per setup
python -m evals.ab_runner cases    ...   the case runs and their grading
python -m evals.ab_runner report   ...   report.md and the isolation check
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import logging
import os
import shutil
import sys
import threading
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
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
from evals.ab_runner.pacing import Limits, OutOfRoomError, Pacer
from evals.ab_runner.runs import (
    PASS_THROUGH_ENV,
    TRACE_FILE,
    AuthRejectedError,
    IsolationError,
    Launch,
    RunError,
    RunSpec,
    TokenLeakError,
    UsageLimitError,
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
MEMORY_FOLDERS = {"before": "memory-source", "after": "memory-after"}
NOTES_SOURCE = "notes-source"
BRANCH_PREFIX = "work-"
DIGEST_LENGTH = 10
EXPECTED_ERRORS = (
    RunError,
    CaseError,
    TokenFileError,
    config_staging.StagingError,
    workspace.WorkspaceError,
    OutOfRoomError,
)


class StoppedError(Exception):
    """The invocation stopped on purpose; the message says what to do."""


ENDS_EVERY_RUN = (
    AuthRejectedError,
    UsageLimitError,
    IsolationError,
    TokenLeakError,
    StoppedError,
    OutOfRoomError,
)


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
    _require_unchanged_sources(settings, args)
    saved = workspace.snapshot(settings.real)
    (root / ISOLATION_FILE).write_text(json.dumps(saved, indent=2) + "\n")
    workspace.clone_pinned(
        settings.real.setup_repo, root / "setup-repo", args.setup_commit
    )
    workspace.clone_pinned(
        settings.real.work_clone, root / "clone", args.clone_commit
    )
    shutil.copytree(settings.real.memory_dir, root / "memory-source")
    _stage_after_memory(settings, args.after_memory)
    if args.notes_dir:
        shutil.copytree(args.notes_dir.expanduser(), root / NOTES_SOURCE)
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


def coverage(settings: Settings, args: argparse.Namespace) -> None:
    """Name each memory the plan changes that no case tests."""
    plan = workspace.read_memory_plan(args.after_memory.expanduser())
    tested = {
        memory
        for case in load_cases(settings.cases_dir)
        if not case.control
        for memory in case.source_memories
    }
    changed = set(plan.changed())
    missing = sorted(changed - tested - set(plan.exempt))
    sys.stdout.write(
        f"memories the plan changes: {len(changed)}\n"
        f"exempt: {sorted(changed & set(plan.exempt))}\n"
        f"tested but unchanged: {sorted(tested - changed)}\n"
        f"without a case: {missing}\n"
    )
    if missing:
        raise StoppedError(f"{len(missing)} changed memories have no case")


def cases(settings: Settings, args: argparse.Namespace) -> None:
    """Run every case on every setup, `--jobs` at a time, and grade each.

    A run that fails on its own does not stop the others. A refused token,
    a used-up allowance, a leak, the cost cap, the stop time or a used-up
    share of the week stops every run that has not started. A five-hour
    window at its share makes new runs wait for its reset. Every failure
    is logged, and the command ends with an error that counts them;
    `--resume` then repeats only what is missing.
    """
    launch = _launch(settings)
    planned = [
        (case, _plan(settings, case, arm, number))
        for case in load_cases(settings.cases_dir, tuple(args.only or ()))
        for arm in settings.arms
        for number in range(1, settings.runs + 1)
    ]
    watch = Watch(threading.Event(), Pacer(_limits(args)))
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        failed = list(
            pool.map(
                lambda job: _attempt(settings, launch, job, watch), planned
            )
        )
    labels = [label for label in failed if label]
    if labels:
        raise StoppedError(
            f"{len(labels)} of {len(planned)} runs did not finish: {labels}"
        )


@dataclass(frozen=True)
class Watch:
    """What the workers of one `cases` invocation share."""

    halt: threading.Event
    pacer: Pacer


def _attempt(
    settings: Settings,
    launch: Launch,
    job: tuple[Case, RunSpec],
    watch: Watch,
) -> str | None:
    """Run and grade one spec. Returns its label when it did not finish."""
    case, spec = job
    if watch.halt.is_set():
        return spec.label
    try:
        if not settings.dry_run:
            watch.pacer.wait_for_room()
        _run_and_grade(settings, launch, case, spec)
    except (*EXPECTED_ERRORS, StoppedError) as exc:
        logger.error("run failed: label=%s reason=%s", spec.label, exc)
        if isinstance(exc, ENDS_EVERY_RUN):
            watch.halt.set()
        return spec.label
    finally:
        _record_usage(watch.pacer, spec)
    return None


def _record_usage(pacer: Pacer, spec: RunSpec) -> None:
    trace_path = spec.out_dir / TRACE_FILE
    if trace_path.is_file():
        pacer.record(read_trace(trace_path))


def _limits(args: argparse.Namespace) -> Limits:
    stop_at = (
        datetime.datetime.fromisoformat(args.stop_at).timestamp()
        if args.stop_at
        else None
    )
    return Limits(args.window_limit, args.week_limit, stop_at)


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
    them.

    A resume keeps the folder of a finished run only. Any other folder may
    be half-built or half-used, so it is built again.
    """
    if spec.cwd.exists():
        if not settings.resume:
            raise StoppedError(
                f"{spec.out_dir} exists; pass --resume or use a new workspace"
            )
        if load_finished(spec):
            return
        shutil.rmtree(spec.memory_dir.parent)
    root = settings.workspace
    branch = BRANCH_PREFIX + _digest(spec.label)
    workspace.clone_for_run(
        root / "clone",
        spec.cwd,
        branch,
        case.base_ref or "HEAD",
        case.upstream_ref,
    )
    arm = spec.config_dir.name.removeprefix("config-")
    workspace.copy_memory(
        root / MEMORY_FOLDERS.get(arm, "memory-source"), spec.memory_dir
    )
    if (root / NOTES_SOURCE).is_dir():
        shutil.copytree(root / NOTES_SOURCE, spec.memory_dir.parent / "notes")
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


def _stage_after_memory(settings: Settings, plan_dir: Path | None) -> None:
    """Build the memory folder every `after` run copies.

    With a plan folder, the reviewed deletions and rewrites are applied.
    Without one, the source memories of the non-control cases are left out.
    """
    root = settings.workspace
    source, dest = root / "memory-source", root / "memory-after"
    if plan_dir:
        plan = workspace.read_memory_plan(plan_dir.expanduser())
        workspace.apply_memory_plan(source, dest, plan)
    else:
        workspace.copy_memory(source, dest, _case_sources(settings, False))
    logger.info("after memory staged: plan=%s", plan_dir or "case sources")


def _case_sources(settings: Settings, controls: bool) -> tuple[str, ...]:
    """Source memories of the cases, with or without the control cases."""
    names = {
        memory
        for case in load_cases(settings.cases_dir)
        if controls or not case.control
        for memory in case.source_memories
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


def _require_unchanged_sources(
    settings: Settings, args: argparse.Namespace
) -> None:
    """Stop when a memory the test depends on changed since it was read."""
    names = set(_case_sources(settings, True))
    if args.after_memory:
        plan = workspace.read_memory_plan(args.after_memory.expanduser())
        names.update(plan.changed())
    changed = workspace.changed_since_baseline(
        args.baseline,
        settings.real.vault,
        settings.real.memory_dir,
        sorted(names),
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
    staging.add_argument("--after-memory", type=Path)
    staging.add_argument("--notes-dir", type=Path)
    staging.set_defaults(handler=stage)
    covering = commands.add_parser("coverage", parents=[shared])
    covering.add_argument("--after-memory", type=Path, required=True)
    covering.set_defaults(handler=coverage)
    commands.add_parser("smoke", parents=[shared]).set_defaults(handler=smoke)
    _add_cases_command(commands.add_parser("cases", parents=[shared]))
    commands.add_parser("report", parents=[shared]).set_defaults(
        handler=write_report
    )
    return parser


def _add_cases_command(running: argparse.ArgumentParser) -> None:
    running.add_argument("--only", nargs="*")
    running.add_argument("--jobs", type=int, default=1)
    running.add_argument("--window-limit", type=float)
    running.add_argument("--week-limit", type=float)
    running.add_argument("--stop-at")
    running.set_defaults(handler=cases)
