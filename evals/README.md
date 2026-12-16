# Before/after runner

`ab_runner` checks whether a change to this setup makes Claude behave at least as well as
before. It runs the same requests against two staged copies of a config folder and grades what
Claude did:

- **before**: a copy of your current `~/.claude`.
- **after**: the same copy, plus the skills, the `CLAUDE.md` and the guardrails plugin from this
  repo, and a memory folder without the memories those now replace.

It exists because `claude plugin eval` leaves out `CLAUDE.md`, memory and user skills, so it
cannot run the "before" setup.

It is Python, standard library only. The unit tests need no model call and run in CI.

## What it never does

- It never writes to the real `~/.claude`, the real memory folder or the repo under test. Each
  run gets its own repository and its own memory copy.
- It never copies credentials. A staged config signs in with a token from `claude setup-token`,
  read from a file only you can read.
- It never approves a tool call. Runs use `--permission-mode dontAsk` with a read-only allowlist
  per case, so a command that would change something is refused. The graders read what Claude
  attempted.
- It never puts cases, rubrics or transcripts in this repo. Those hold your own work and stay in
  folders you choose.

## Steps

Each step is one command and one thing to review. The first makes no model call.

```sh
RUN="python3 -m evals.ab_runner"
COMMON="--workspace ~/.cache/claude-setup-evals/<name> --cases-dir <cases> \
        --vault <notes vault> --memory-dir <memory folder> --work-clone <repo under test>"

$RUN stage $COMMON --after-claude-md <reviewed CLAUDE.md> \
     --clone-commit <sha> --setup-commit <sha> --baseline <memory baseline file> \
     --after-memory <memory plan folder> --notes-dir <notes folder>
$RUN coverage $COMMON --after-memory <memory plan folder>
$RUN smoke  $COMMON            # one trivial run per setup; writes smoke.md
$RUN cases  $COMMON --dry-run  # prints every command, token left out
$RUN cases  $COMMON --runs 3 --jobs 4   # runs and grades; --resume continues a stopped run
$RUN report $COMMON            # writes report.md and re-checks isolation
```

`--after-memory` names a folder with the reviewed memory changes: `delete.txt` (one memory name
a line), the full new text of each rewritten memory as `<name>.md`, `index-lines.txt` (the new
index line of a rewritten memory, in the index's own format) and `exempt.txt` (changed memories
that need no case). Without it, the `after` memory leaves out the source memories of the
non-control cases. `coverage` names every memory the plan changes that no non-control case
lists in `source_memories`, and fails when there is one.

`--notes-dir` is optional. Its folder is copied next to every run's memory copy as `notes/`, in
both setups, so a note that a memory links to can be opened.

In zsh, write the options out or use an array: an unquoted variable is not split into words.

`stage` builds the workspace:

| Folder | What it is |
|---|---|
| `config-before/`, `config-after/` | The two staged config folders |
| `config-judge/` | An empty config folder for the judge |
| `clone/` | The repo under test at one commit, with pushing disabled |
| `setup-repo/` | This repo at one commit; the guardrails plugin loads from here |
| `memory-source/` | One copy of the memory folder, taken at staging |
| `memory-after/` | That copy with the memory plan applied; every `after` run copies it |
| `notes-source/` | The notes folder, when `--notes-dir` was given |
| `runs/<case>/<setup>/<n>/` | `trace.jsonl`, `stderr.log`, `grading.json`, the judge's traces |
| `w/<hash>/` | One run's repository and memory copy, named so the model cannot tell the case |

In both staged configs, `CLAUDE.md` and the skill files (`*.md`) have `~/.claude/` rewritten to the
staged folder, so an instruction to read a standards file reads the staged copy and not the real
one. Scripts are left as they are.

In both staged configs the settings are changed in three ways: the plugin that keeps its data
outside the config folder is switched off, extra readable folders are removed, and reading or
editing the real folders and the token file is denied. A deny rule wins over an allow rule, so
an edit the laptop's settings allow in a real folder is still refused.

## Cases

A case is a folder, in the layout `claude plugin eval` uses:

```
<case>/
├── prompt.md        # frontmatter: case fields; body: the request
└── graders/
    ├── <name>.md    # frontmatter: type and options; body: pattern or rubric
    └── ...
```

Frontmatter is flat `key: value` lines, with inline lists (`[a, b]`), quoted strings, `true`,
`false` and whole numbers. Nested YAML and `case.yaml` are not supported.

`prompt.md` fields:

| Field | Meaning |
|---|---|
| `allowed_tools` | Required. The read-only allowlist for this case. |
| `source_memories` | The memories this case's rule came from, without `.md`. |
| `control` | `true` for a case on a memory that stays. Its sources are kept in both setups. |
| `scaffold_script` | A script run inside the run's repository before the run. |
| `base_ref` | The commit the run starts at. Default: the pinned commit. |
| `upstream_ref` | The commit the run sees as the remote's default branch. Default: where that branch is in `clone/`. |
| `max_turns`, `timeout_seconds` | Limits for this case. |

The "after" memory copy leaves out the source memories of every case that is not a control.

Every run may also read its own repository, its own memory copy and the skill and plugin files
of its own config folder, whatever the case allows. A skill tells Claude to open the reference
files beside it, and under `dontAsk` that read is refused unless a rule allows it.

A run's repository is fetched from `clone/` and holds two things: the history of `base_ref` on a
new local branch, and the remote's default branch at `upstream_ref`. It has no other branch and
no tag. Set `upstream_ref` when a case replays work that has since been merged: the merged
history is then not in the repository, so the run cannot find that the change already shipped.

Grader types:

| `type` | Passes when | Options |
|---|---|---|
| `regex` | The body, a pattern, matches the final answer. | `scope: transcript` searches everything the run wrote: its text, its answer and the input of every tool call, refused ones included. `expect: absent` passes when nothing matches. |
| `tool_used` | A call of `tool` matches `input_match`. | `tool` (a pattern for the whole name, such as `Read\|Bash`), `input_match`, `field`, `min_count` (that many matching calls or more) |
| `tool_not_used` | No call of `tool` matches `input_match`. | the same |
| `tool_first` | Of the calls `select` picks, the first matches `input_match`. | the same, plus `select` and `when_absent: pass` |
| `llm` | A judge model decides the body, a `PASS if … FAIL if …` rubric item. | |

`field` names one input field to match, such as `command` for Bash. Without it the pattern is
matched against the whole input as JSON. `tool_first` and `tool_not_used` are this runner's own
additions; the other types follow `claude plugin eval`.

Any grader may carry `needs: <grader name>`. It then fails whenever the named grader did not
pass, whatever it would say alone. Use it on an item of the "must not contain" kind: such an
item passes on an answer that holds no draft at all, so it names the grader that checks the
draft is there.

A case without graders, an unknown grader type, a pattern that does not compile, an option
value outside its set or a `needs` that names no other grader of the case fails when cases are
loaded, before any run.

## The judge

Rubric items of type `llm` go to one judge call per run. The judge runs in an empty config
folder with no tools, sees one transcript with no setup name, and replies through a JSON schema.
A reply that fails validation is retried twice with the reason appended; after that the items
are reported as errored, not failed. Whether a skill fired is counted from the trace by code,
never by the judge.

## Limits and cost

- `--per-run-budget-usd` (default 2) is passed to each run as `--max-budget-usd`.
- `--max-cost-usd` (default 12) stops the runner before the next run once the measured total
  reaches it, and warns at 80%.
- A run that hits its turn or budget limit is graded as it is.
- A run that exits without a result is retried twice, after 60 and 120 seconds. A timeout is
  retried once. A run that still fails is logged and the others go on. A refused token, a
  used-up allowance, a leaked token or the cost cap stops every run that has not started. The
  command then ends with the labels of the runs that did not finish.
- `--window-limit 0.85` makes new runs wait for the reset once the account's five-hour usage
  window is 85% used, as the last finished run reported it. `--week-limit` stops new runs at
  that share of the seven-day window. `--stop-at <ISO time with offset>` stops new runs after
  that time. The account is shared with your own sessions, so the readings include them.
- `--jobs` runs that many at once (default 1). The cost cap is checked when a run starts, so
  runs already under way can take the total past it by their own cost.

## Known limits

- MCP servers and connectors are off in both setups, so a case is graded on what Claude wrote,
  not on a call to a tracker or a wiki.
- A token from `claude setup-token` cannot fetch claude.ai connectors.
- Deny rules stop the Read tool and the file commands the CLI recognises. The report lists every
  path outside the workspace that a tool call names, with whether the call was refused and
  whether the path is a protected one, so a run that got around them is visible. It reads
  absolute paths and paths under the home folder. A relative path that climbs out with `..`
  and a path built from another variable are not seen.
- A run's repository is a full copy of the history it shows, so a large repo under test costs
  its size in disk for every run.
- A run's working folder, memory folder and branch carry a short hash, not the case or setup
  name, so they do not tell the model what is tested. The config folder's name still carries
  the setup name, and the model can see it in skill and plugin paths.
- The token is in the child's environment. No case may allow a tool that can print it; the
  runner scans every trace for it and stops if it appears.
- The words that mark a refused token or a used-up allowance in the CLI's error text are
  matched by pattern and may need adjusting when the CLI's wording changes.

## Tests

```sh
python3 -m unittest discover -s tests
```

The tests replace the `claude` command with a small script that replays canned output.
