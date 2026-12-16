# Suggested Claude Code Plugins

Plugins extend Claude Code with skills, commands, and hooks. None of these are required — this is the
set worth knowing about, with an honest "when to use it". Install what fits your work; skip the rest.

`install.sh` installs the team's plugin set (`superpowers`, `feature-dev`, `frontend-design`,
`caveman`, `claude-mem`) at user scope with the `claude plugin` CLI. A settings entry alone isn't
enough — `enabledPlugins` switches a plugin on but doesn't download it. To install by hand:

```bash
claude plugin marketplace add anthropics/claude-plugins-official
claude plugin marketplace add JuliusBrussee/caveman
claude plugin marketplace add thedotmack/claude-mem
claude plugin install superpowers@claude-plugins-official
claude plugin install feature-dev@claude-plugins-official
claude plugin install frontend-design@claude-plugins-official
claude plugin install caveman@caveman
claude plugin install claude-mem@thedotmack
```

`install.sh` also installs `guardrails`, the branch guard hook that ships in this repo. See the
README.

Check what's installed with `claude plugin list`, and add or remove plugins with `/plugin`. The
lists live in the `MARKETPLACES` / `PLUGINS` arrays at the top of `install.sh`.

## Recommended for everyone

### `superpowers`
The backbone. A skills framework that gives Claude disciplined workflows: **brainstorming** (turn an
idea into a spec before coding), **writing-plans** / **executing-plans**, **test-driven-development**,
**systematic-debugging**, **verification-before-completion** (no "it works" without evidence), and
**requesting-code-review**. If you install one plugin, install this. Most of the working style in
`~/.claude/CLAUDE.md` assumes these skills are available.

### `feature-dev`
Guided feature development — codebase exploration, architecture-focused design, and code review
agents (`code-explorer`, `code-architect`, `code-reviewer`). Use it when building a feature in an
unfamiliar or large codebase.

## Stack-specific

### `frontend-design`
Generates distinctive, production-grade UI — avoids the generic-AI-frontend look. Install if the
project has a frontend or you do UI work. Pairs with the `figma-ux-designer` and `figma-to-code`
skills in this repo.

### `figma`
Figma's official plugin — connects Claude to Figma's remote MCP server and adds Figma's own skills.
Give Claude a Figma link and it can read the frame, its components, and its variables; on a paid
plan it can also write to the canvas. Pairs with the `figma-to-code` and `figma-ux-designer` skills
in this repo.

It's installed **per project**, not with the team set: `/project-init` asks whether the project's
designs live in Figma and installs it there, so repos without Figma designs don't load it. To
install it by hand, run one of these from the repo root:

```bash
claude plugin install figma@claude-plugins-official --scope local    # just you
claude plugin install figma@claude-plugins-official --scope project  # the team, via .claude/settings.json
```

Then run `/plugin`, select `figma` on the **Installed** tab, and sign in through the browser. How
much you can use it depends on your Figma plan — the free plan allows 20 reads a month. See
[Figma plan limits](mcp-servers.md#figma-plan-limits).

### `langfuse`
Interact with Langfuse (LLM tracing/observability/prompt registry) and its docs from inside Claude
Code. Install if the project calls LLMs and uses Langfuse — see
`~/.claude/skills/llm-integration-standards.skill.md`.

## Workflow / quality-of-life

### `claude-mem`
Persistent cross-session memory — Claude remembers context, decisions, and preferences between
sessions, with search over past work. See `docs/memory-pattern.md`. Install if you want continuity
across sessions without hand-rolling the memory pattern.

### `caveman`
Ultra-compressed communication mode — Claude responds tersely to save tokens, with intensity levels.
Purely a personal-preference plugin; install if you like terse output.

## Notes

- Plugin availability and marketplace names change. Use `/plugin` to browse what's currently
  available rather than trusting a hardcoded list.
- Deployment-platform plugins exist for the major hosts — install one only if your team actually
  deploys there.
- A plugin can ship hooks and skills that affect every session. Review what a plugin does before
  enabling it for the whole team.
