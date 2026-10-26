---
name: project-init
description: >
  Set up a project-level .claude/CLAUDE.md by interviewing the developer about their stack, VCS,
  issue tracker, CI, and what they're building — then resolving the bundled template into a
  configured project rules file. Also runs an MCP setup session for the tools they use. Invoke
  explicitly with /project-init when onboarding Claude Code to a repository.
disable-model-invocation: true
user-invocable: true
allowed-tools: Bash, Read, Write, Glob, Grep, AskUserQuestion
---

# /project-init — configure Claude Code for this project

You are setting up a project-level `.claude/CLAUDE.md` for the developer. Work through the steps in
order. Detect what you can from code; ask only what code cannot tell you. Be efficient — this should
take a few questions, not an interrogation.

The template lives next to this skill: `~/.claude/skills/project-init/CLAUDE.md.template`. Read it
first so you know every `{{PLACEHOLDER}}` and `<!-- IF -->` condition you must resolve.

## Step 1 — Locate the target repository

Ask the developer (one short question): **"Configure the current directory, or a different repo?"**

- **Current directory** (the 90% path) — the project is right here. Use it.
- **A remote repo URL** — they're setting up before cloning, or configuring a repo they don't have
  locally. Shallow-clone it to a temp dir for analysis only:
  `git clone --depth 1 <url> /tmp/project-init-<random>`, analyse, then delete the temp dir. Do NOT
  prompt for credentials — rely on the developer's existing git auth. If the clone fails, tell them
  and fall back to asking questions directly.
- **A local path** — analyse that path.

## Step 2 — Detect the stack from code

Inspect the repository. Detect, don't ask, wherever possible:

| Signal | Look at |
|--------|---------|
| Language + package manager | `pyproject.toml` / `uv.lock` / `requirements.txt`, `package.json` / `pnpm-lock.yaml` / `package-lock.json`, `go.mod`, `Cargo.toml`, `pom.xml`, `Gemfile` |
| Frontend vs backend vs both | presence of a frontend framework dep, an API framework dep, directory layout |
| Datastores | docker-compose services, ORM deps, DB driver deps, connection-string env keys |
| Test framework | `pytest`/`vitest`/`jest`/`go test` config, test directories |
| Migrations | `alembic/`, `migrations/`, `prisma/`, Flyway/Liquibase config |
| CI system | `.github/workflows/`, `.gitlab-ci.yml`, `azure-pipelines.yml`, `.circleci/` |
| VCS host | the `git remote -v` URL (`github.com`, `gitlab.com`, `dev.azure.com`, `bitbucket.org`) |
| LLM usage | `anthropic` / `openai` / `langfuse` deps, a `prompts/` directory |
| Existing MCP config | `.mcp.json` |

Set `has_repo_analysis = true` when you analysed real code.

## Step 3 — Confirm detections and fill the gaps

Show the developer what you detected in a compact list and ask them to confirm or correct. Then ask
only what code cannot reveal — keep it to the essentials:

1. **Branching model** — trunk-based / `feature → staging → prod` / gitflow / other. This sets
   `{{BRANCHING_RULE}}` and `{{INTEGRATION_BRANCH}}`.
2. **Deployment** — is there a deploy target? If yes, what and what's the promotion path? Sets
   `has_deploy`, `{{DEPLOY_TARGET}}`, `{{DEPLOY_PROMOTION_PATH}}`, `{{DEPLOY_NOTES}}`.
3. **Architecture shape** — does the backend follow a layered model? Is there an async/event layer?
   Capture into `{{BACKEND_LAYER_MODEL}}` / `{{FRONTEND_LAYER_MODEL}}` / `{{DATA_FLOW_MODEL}}`. If a
   layer doesn't exist, say so in the file rather than inventing one.
4. **Integration tests** — separate from unit tests? Sets `has_integration_tests` and its command.

## Step 4 — Issue tracker

Ask: **"What issue tracker does this project use?"** — GitHub Issues / GitLab Issues / Jira / Linear /
Azure Boards / none.

This drives:
- `issue_tracker` condition (`none` drops the ticket-based rules)
- `{{ISSUE_TRACKER}}` name
- `{{PR_NOUN}}` — "PR" for GitHub/GitLab/Bitbucket, "PR" for Azure DevOps (it calls them pull
  requests too), "MR" for GitLab if the team says so
- `{{PR_REVIEW_RULE}}` — e.g. for GitHub with GitHub Issues:
  *"PR for review — push the branch, open a PR linked to the issue (`Closes #N`)"*; for Jira:
  *"PR for review — push the branch, open a PR and link the Jira issue key in the title/description"*;
  for Azure DevOps: *"PR for review — push the branch, open a pull request and link the work item"*

## Step 5 — What are you building?

Ask: **"In a few sentences — what is this project, who uses it, what's the goal?"**

If they offered a repo URL in Step 1, you already have code context — still ask this, because code
tells you the *stack*, not the *purpose*. Combine their answer with what you learned from the README
and code into a tight `## Project Context` paragraph for `{{PROJECT_DESCRIPTION}}`. Also set
`{{PROJECT_NAME}}`.

## Step 6 — MCP setup session

For each tool the developer named that has an MCP server, offer to wire it up. **You guide; you do
not harvest secrets** — OAuth and token entry stay with the developer.

| Tool named | MCP server | Setup |
|------------|-----------|-------|
| Jira / Confluence / Bitbucket | Atlassian (official) | `claude mcp add --transport http atlassian https://mcp.atlassian.com/v1/sse` then `/mcp` to authenticate in-browser |
| GitHub | GitHub (official) | `claude mcp add --transport http github https://api.githubcopilot.com/mcp/` then `/mcp` to authenticate |
| GitLab | GitLab (official) | `claude mcp add --transport http gitlab https://mcp.gitlab.com/` then `/mcp` to authenticate (PAT or OAuth) |
| Linear | Linear (official) | `claude mcp add --transport http linear https://mcp.linear.dev/` then provide an API key |
| Azure DevOps | No official MCP server yet | Skip — the `az` CLI / `az repos` covers most needs. Check the MCP directory for a community server if needed. |

For project-scoped servers, prefer a committed `.mcp.json` at the repo root so the whole team shares
the config (each member still authenticates individually via `/mcp`):

```json
{
  "mcpServers": {
    "<name>": { "type": "http", "url": "<url>" }
  }
}
```

For each MCP the developer wants:
1. Print the exact `claude mcp add …` command (or the `.mcp.json` entry).
2. State what credentials they must gather (API key, OAuth app, PAT) and where to get them.
3. Offer to run the `claude mcp add` command for them, or to write/update `.mcp.json`.
4. Remind them to run `/mcp` afterwards to authenticate, and that credentials are never committed.

Set `has_mcp` and `{{MCP_SERVERS}}` if any were configured. Verify server URLs/availability against
current docs if anything looks stale — MCP offerings change.

## Step 7 — Resolve the template and write the file

1. Read `~/.claude/skills/project-init/CLAUDE.md.template`.
2. Replace every `{{PLACEHOLDER}}` with the gathered value.
3. Evaluate every `<!-- IF: condition -->` block — keep or drop it, handle `<!-- ELSE -->`.
4. Delete ALL template comments (the header block, every `IF`/`ELSE`/`END IF`). The result must
   contain no `{{...}}` and no `IF` markers.
5. Write the result to `.claude/CLAUDE.md` in the **target project** (not the temp clone).
   - If `.claude/CLAUDE.md` already exists, show a diff-style summary and ask before overwriting.
6. Read it back and sanity-check: no leftover placeholders, no contradictory rules, every section
   reflects a real answer.

## Step 8 — Suggest plugins

Based on the detected stack, recommend Claude Code plugins (`{{SUGGESTED_PLUGINS}}` and a closing
message). See `docs/plugins.md` in the team-setup repo for the full list. Rough mapping:

- Always useful: `superpowers` (skills framework, planning/TDD/debugging discipline)
- Feature work in any codebase: `feature-dev`
- Has a frontend / does UI work: `frontend-design`
- Calls LLMs / uses Langfuse: `langfuse`
- Wants persistent cross-session memory: `claude-mem`

Only suggest — installing is the developer's choice.

## Step 9 — Summary

Tell the developer:
- Where the file was written (`.claude/CLAUDE.md`)
- A one-line summary of the key rules that were conditioned in (VCS, issue tracker, branching, CI)
- Which MCP servers were set up and that they still need to `/mcp` authenticate
- Which plugins you suggested
- That they should review `.claude/CLAUDE.md`, edit anything that's not quite right, and commit it

## Guardrails

- **Detect before asking.** Never ask for something the repo already states.
- **Never guess a stack fact.** If detection is ambiguous, ask.
- **No secrets.** Never request, store, or commit API keys, tokens, or OAuth secrets.
- **Temp clones are read-only and deleted.** Only ever write `.claude/CLAUDE.md` to the real target.
- **The file must be self-consistent.** A project with no issue tracker has no "link the issue" rule;
  a project with no deploy target has no deployment section.
