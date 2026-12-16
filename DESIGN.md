# Design — Claude Code Team Setup

The design and rationale behind this package. Written before implementation, kept as the record.

## Goal

Package a consistent Claude Code working setup for a team, as a clone-and-go bundle — coding
standards, architecture standards, process rules, and guardrails — **generalised so it applies to any
project**, regardless of stack, VCS, or issue tracker.

## Key decisions

### Layered, like Claude Code itself

Two layers:
- **Global** (`global/`) — stack-agnostic standards + an operating contract. Concrete, drop-in to
  `~/.claude/`. The same for every project and every developer.
- **Project** (`skills/project-init/CLAUDE.md.template`) — per-project rules. **Conditional**, not
  fixed: the rules that apply depend on the project's stack, VCS, issue tracker, CI, and branching
  model.

### Conditional, not hardcoded

A naive shared setup would hardcode one set of choices — one VCS, one stack, one deploy platform.
But a team member might use Azure DevOps, Jira, GitLab CI. So the project template uses
`{{placeholders}}` and `<!-- IF -->` blocks, and `/project-init` resolves them per project. If a
project has no issue tracker, it gets no "link the issue" rule. The process *discipline* stays
concrete (plan first, branch, PR for review); the *facts* are templated.

### Packaged with an init step — a Claude skill

Rather than a folder of files to copy by hand, the package has an init step that interviews the
developer and generates their config. It's implemented as a **Claude skill** (`/project-init`) — the
natural fit for a Claude setup, no extra tooling. It:
- detects the stack from code (the current dir, or a shallow-cloned repo URL) so the interview is
  "confirm what I found" not "answer everything";
- asks what code can't reveal — branching model, deployment, and a free-text "what are you building?"
  for domain context;
- runs an **MCP setup session** — for each tool the developer uses that has an MCP server (Atlassian,
  GitLab, Azure DevOps), it prints the setup command and what credentials to gather. GitHub goes
  through the `gh` CLI instead — no MCP server, no personal access token. It guides; it never
  harvests secrets.

### Claude stays on a leash

The team wanted to block "autopilot" Claude — both auto-accept-edits and autonomous/bypass-permissions
runs. Implemented three ways:
- **Harness config** — `settings.json.template` sets `defaultMode: plan` and
  `disableBypassPermissionsMode: disable`.
- **Behavioural contract** — `global/CLAUDE.md` opens with an operating contract: plan first, confirm
  before acting, no auto-accept edits, evidence before assertions.
- **Hook** — the `guardrails` plugin blocks `git commit`, `git push` and `gh pr create` unless
  the same command checks the branch first. It is a tripwire for one common slip, not a
  security boundary. It is a plugin so that `install.sh` can add and remove it without
  editing anyone's `settings.json`.

Orgs wanting un-overridable enforcement can place `settings.json` in the managed-settings location.

### Generalise the essence, drop the specifics

The standards are written as generic engineering discipline. The package carries the **transferable
rules** — layered architecture, error categories, the cross-cutting-concern rule, the
generalise-the-dispatcher rule, "never lose user content", read-the-docs-first, check-before-building,
the prompt-engineering rules, the LLM-integration patterns — and stays free of anything
project-specific: product identity, domain models, framework-specific UI rules, infrastructure names,
internal file paths. Framework-specific contracts (the discipline that comes with editors, canvas
surfaces, real-time sync, and the like) are explicitly pushed down to the project-level
`.claude/CLAUDE.md`, where they belong.

The standards skills use Python/React for their examples — the package is explicit that the
principles are language-agnostic and the examples are purely illustrative.

## Structure

```
global/CLAUDE.md            operating contract + architecture quick ref      → ~/.claude/CLAUDE.md
global/skills/*             deep standards references                        → ~/.claude/skills/
skills/project-init/        the interview skill + the conditional template   → ~/.claude/skills/
settings/settings.json.template   harness guardrails
plugins/guardrails/         the branch guard hook, installed as a plugin from this clone
.claude-plugin/marketplace.json   lets `claude plugin install` find that plugin
tests/                      unit tests for the hook, run in CI
docs/                       memory + hooks pattern, plugins, MCP servers
install.sh                  installs the global layer, idempotent, backs up, overwrites settings only on request
```

## Out of scope

- No actual memory content ships — `docs/memory-pattern.md` describes the *pattern* only.
- No deployment-platform specifics — left to each project's `/project-init` run.
- The package is a starting point; teams are expected to fork and adjust.
