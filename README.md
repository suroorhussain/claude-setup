# Claude Code — Team Setup

A shared, opinionated Claude Code configuration: coding and architecture standards, an operating
contract that keeps Claude on a leash, and a `/project-init` skill that configures Claude for any
repository by interviewing you about your stack.

Clone it, run `install.sh`, then run `/project-init` in each repo. Done.

> **Prefer a chat tour?** After install, run `/explain-setup` and Claude walks you through the
> package interactively — pick a topic from the menu (big picture, plugins, `/project-init`,
> standards, settings, MCP, customising) and ask follow-ups. The skill reads the
> source files on disk, so what it tells you is what's actually installed.

## Why this exists

Without a shared setup, every developer's Claude behaves differently — different standards, different
process, different guardrails. This package makes Claude Code **consistent across the team** while
still adapting to each project's stack.

It's **layered**, mirroring how Claude Code itself is layered:

| Layer | What it is | Where it lands |
|-------|-----------|----------------|
| **Global** | Coding + architecture standards, the operating contract. Stack-agnostic, applies everywhere. | `~/.claude/CLAUDE.md` + `~/.claude/skills/` |
| **Project** | Per-project rules — stack, branching, issue tracker, CI — generated from a template. | `.claude/CLAUDE.md` in each repo |

The global layer is concrete and drop-in. The project layer is **conditional**: `/project-init` asks
what you use and writes only the rules that apply. No GitHub Issues? No "link the issue" rule. Using
Azure DevOps? You get `az`, not `gh`.

## Quick start

```bash
git clone <this-repo-url> claude-team-setup
cd claude-team-setup
./install.sh
```

`install.sh` drops the global layer into `~/.claude/`, backing up anything it would overwrite and
leaving symlinked files alone. It installs the team plugins with the `claude plugin` CLI, so have
Claude Code installed first. Restart Claude Code afterwards. Keep the clone where it is: the
`guardrails` plugin loads from it.

If you already have a `~/.claude/settings.json`, `install.sh` leaves it untouched by default. Two
flags change that:

| Flag | Effect on an existing `settings.json` |
|------|---------------------------------------|
| `--merge-settings` | Forces the plan-first guardrails (`defaultMode: plan`, bypass disabled) into it, and adds the template's `env` defaults you haven't set (`CLAUDE_MEM_TELEMETRY=0`, claude-mem telemetry off). Keeps everything else, including your allow/ask/deny rules and your own `env` values. Needs `jq`. |
| `--overwrite-settings` | Replaces the file with the template (the old one is backed up). |

Then, **inside any repository**:

```
/project-init
```

Claude analyses the repo, asks a few things it can't detect, runs an MCP setup session for your
tools, and writes a tailored `.claude/CLAUDE.md`. Review it and commit it.

## Repo layout

```
claude-team-setup/
├── README.md                       # this file
├── DESIGN.md                       # the design + rationale behind the package
├── install.sh                      # one-time: installs the global layer into ~/.claude/
├── global/
│   ├── CLAUDE.md                   # global standards + operating contract → ~/.claude/CLAUDE.md
│   └── skills/                     # standards skills → ~/.claude/skills/
│       ├── coding-standards.skill.md
│       ├── architecture-standards.skill.md
│       ├── frontend-coding-standards.skill.md
│       ├── frontend-architecture-standards.skill.md
│       ├── prompt-engineering-standards.skill.md
│       ├── llm-integration-standards.skill.md
│       ├── figma-to-code.skill.md
│       └── figma-ux-designer/       # senior-UX-designer skill (for Figma work)
├── skills/
│   ├── project-init/                # the /project-init skill
│   │   ├── SKILL.md
│   │   └── CLAUDE.md.template        # the conditional project-rules template
│   ├── explain-setup/                # /explain-setup — interactive package tour
│   │   └── SKILL.md
│   ├── implementing-changes/         # a ticket or change: plan, branch, build, verify
│   ├── shipping-prs/                 # commit, push, open the PR, answer reviews, rebase
│   ├── reviewing-prs/                # review someone else's PR or page; self-review of your own
│   ├── writing-tickets/              # write, split and link tickets in an issue tracker
│   ├── writing-design-docs/          # design, contract and current-state pages, and their diagrams
│   ├── using-github/                 # gh and git commands against GitHub, and their quirks
│   ├── using-atlassian/              # Jira and Confluence through their MCP connector
│   └── distill-memory/               # move general rules out of memory files into this setup
├── settings/
│   └── settings.json.template        # harness settings — blocks autonomous / bypass modes
├── .claude-plugin/
│   └── marketplace.json              # lets `claude plugin install` find the plugin below
├── plugins/
│   └── guardrails/                   # the branch guard hook, installed as a plugin
├── evals/
│   ├── README.md                     # how to run it, and what it never touches
│   └── ab_runner/                    # before/after runner: grades the same requests on two config copies
├── tests/                            # unit tests for the hook and the runner
├── .github/workflows/ci.yml          # runs the tests on every PR
└── docs/
    ├── memory-pattern.md             # persistent memory + hooks patterns
    ├── plugins.md                    # suggested Claude Code plugins
    └── mcp-servers.md                # connecting Claude to Atlassian / GitLab / Azure DevOps (GitHub uses gh)
```

## What the global layer gives you

- **`global/CLAUDE.md`** — the operating contract (plan first, confirm before acting, evidence before
  assertions, read the docs first) plus a quick reference of the architecture standards.
- **The standards skills** — deep references Claude reads before writing code:
  - `coding-standards` / `frontend-coding-standards` — formatting, naming, structure, testing
  - `architecture-standards` / `frontend-architecture-standards` — layer rules, error handling,
    logging, resilience, pre-feature checklists
  - `prompt-engineering-standards` — how to write LLM prompts
  - `llm-integration-standards` — how to build LLM integration code
  - `figma-to-code` + `figma-ux-designer` — design-to-code workflow and the senior-designer mindset

  The skills use Python/React for their examples — the **principles are language-agnostic**.
  Apply the spirit to your stack.

## Operating mode — Claude on a leash

This package deliberately blocks "autopilot" Claude:

- `settings.json.template` sets `defaultMode: plan` and `disableBypassPermissionsMode: disable` —
  no `--dangerously-skip-permissions`, no autonomous runs. On a machine that already has a
  `settings.json`, run `./install.sh --merge-settings` to apply them.
- `global/CLAUDE.md` makes it a behavioural contract: plan first, confirm before acting, no
  auto-accept edits, every claim backed by evidence.
- The `guardrails` plugin blocks `git commit`, `git push` and `gh pr create` unless the same
  command checks the branch first. See "The branch guard" below.

For orgs that want **hard** enforcement (developers can't override it), put `settings.json` in the
managed/enterprise settings location instead of the user location — see the Claude Code settings
docs.

## The branch guard: the `guardrails` plugin

Claude can commit on the wrong branch: the checkout was switched while the session waited, or
Claude assumed a branch without looking. The plugin's hook blocks `git commit`, `git push` and
`gh pr create` unless the same command checks the branch first:

```sh
[ "$(git branch --show-current)" = "<branch>" ] && git commit -m "…"
```

A blocked command costs one retry: Claude reads the hook's message and runs the command again
with the check. If the checkout is on another branch, the check fails, nothing runs, and Claude
is told to stop and ask you.

`install.sh` installs the plugin from this clone. To install it by hand:

```bash
claude plugin marketplace add /path/to/this/clone
claude plugin install guardrails@claude-setup
```

Things to know:

- It needs `python3` (3.9 or later) on `PATH`. Without it the hook can't start, Claude Code
  shows a notice, and nothing is blocked.
- The plugin loads from the clone. Keep the clone in place; `git pull` updates the hook.
- Allow rules for `git` don't cover a command that starts with the check (seen on Claude Code
  2.1.333), so expect a permission prompt for it. That fits the confirm-before-acting rule.
- The check compares with the branch name itself. A variable on that side is blocked.
- `git commit --help` and the like pass.
- Turn it off with `claude plugin disable guardrails@claude-setup`.

Known limits:

- The hook reads the command's text. It doesn't see a commit made inside `bash -c '…'`, a
  script file, `eval`, `xargs`, an alias, a git MCP tool or the IDE.
- Other valid ways to check the branch are blocked and cost one retry:
  `if [ … ]; then git commit; fi`, `[ … ] || exit 1; git commit`, a check followed by `;`.
- It doesn't know which branch is the right one. That stays with you and the skills.
- It is a tripwire for a common slip, not a security boundary. Use permission rules to
  enforce an allow or a deny.

## Explore interactively — `/explain-setup`

Once installed, run `/explain-setup` from anywhere to chat with Claude about this package. The
skill is a tour guide: it shows a menu, drills into the topic you pick, and answers follow-ups by
reading the actual files on disk — not from memory.

Topics on offer:

- **Big picture** — what the package is, the global / project layer split
- **Operating contract** — "Claude on a leash" rules from `global/CLAUDE.md`
- **Standards skills** — coding, architecture, prompt engineering, LLM integration
- **`/project-init`** — what it asks, what it writes, when to re-run it
- **Plugins** — the team plugin set and how `install.sh` installs it
- **MCP servers** — Atlassian (one server for Jira, Confluence, …), GitLab, Azure DevOps, Figma's
  plan limits; GitHub goes through the `gh` CLI
- **Settings & guardrails** — plan-mode default, bypass disabled, enterprise overrides
- **Customising / forking** — how to adapt for your team
- **Free-form** — ask anything; the skill reads the files and answers

Use it when you want to understand a piece without grepping the whole repo, or when onboarding
someone new to the package.

## How `/project-init` works

1. **Detect** — analyses the current repo (or a shallow-cloned URL): language, package manager,
   frontend/backend, datastores, test framework, CI system, VCS host.
2. **Confirm the gaps** — shows what it detected, asks only what code can't reveal (branching model,
   deployment, architecture shape), and confirms what it read about CI, merge methods and remotes.
3. **Issue tracker** — GitHub Issues / GitLab Issues / Jira / Azure Boards / none → conditions the process
   rules.
4. **"What are you building?"** — free text → a `Project Context` section so Claude has domain
   context, not just stack facts.
5. **MCP setup session** — for each tool you named that has an MCP server, prints the exact setup
   command and what credentials to gather. Asks about Azure DevOps and Figma when the repo looks
   like it uses them. See `docs/mcp-servers.md`.
6. **Writes `.claude/CLAUDE.md`** — the template resolved for your project, and suggests stack-
   relevant plugins.

## Plugins & MCP

- `docs/plugins.md` — the Claude Code plugins worth knowing about, with honest "when to use it".
  `install.sh` installs the team plugins (`superpowers`, `feature-dev`, `frontend-design`,
  `caveman`, `claude-mem`) with the `claude plugin` CLI, plus `guardrails`, which ships in
  this repo.
- `docs/mcp-servers.md` — connecting Claude to Atlassian (Jira, Confluence, …) and GitLab, plus
  Azure DevOps and Figma per project via `/project-init`, and what each Figma plan allows. GitHub
  goes through the `gh` CLI instead of an MCP server.

## Customising

This is a starting point, not scripture. Fork it, adjust the standards to your team's taste, tweak
the template's conditional blocks, add skills. Keep the layering: stack-agnostic rules in `global/`,
per-project conditionals in the template.
