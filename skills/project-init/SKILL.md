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
| What CI runs | every CI workflow file: its triggers and branch filters, and the command each job runs. Compare with the test suites and checks the repo has, and list the ones no job runs |
| Remotes | `git remote -v`: more than one remote, and whether they belong to different owners |
| Merge methods (GitHub) | `gh repo view --json mergeCommitAllowed,squashMergeAllowed,rebaseMergeAllowed,deleteBranchOnMerge` |
| The project's own rules | a contributing guide, a standards or guideline document, issue and PR templates, lint and formatter config |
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

Ask the next five only where they apply. Show what you detected and ask the developer to
confirm or correct it.

5. **What CI runs** (when there is CI) — list the suites and checks CI runs, the ones no job
   runs, and whether a PR whose base isn't the default branch gets CI at all. Record what the
   workflow files do, not what the team believes they do, and tell the developer where the
   two differ. Sets `{{CI_RUNS}}`, `{{CI_GAPS}}` and `{{CI_ON_OTHER_BASES}}`.
6. **Merging** — which merge methods the repo allows, and any rule for one kind of PR, such
   as "a promotion PR is never squashed". On GitHub, read the methods with `gh`; if `gh`
   isn't signed in or the host is another one, ask. Sets `{{MERGE_RULE}}`.
7. **A second remote** (when `git remote -v` shows more than one) — which remote takes the
   team's branches and PRs, and which belongs to another organisation and is never pushed
   to without being asked. Sets `has_second_remote` and `{{REMOTES_RULE}}`.
8. **Pages to keep current** — is there a wiki or docs page that describes what the code
   does today? Sets `has_living_pages` and `{{LIVING_PAGES}}` (each page with its link or path).
9. **The project's own guidelines** (when you found a guideline document, or lint config
   that differs from the global standards) — name what differs and ask which applies. On a
   company project the company's guideline usually stays. Sets `has_own_guidelines`,
   `{{OWN_GUIDELINES}}` and `{{GUIDELINE_PRECEDENCE}}`.

## Step 4 — Issue tracker

Ask: **"What issue tracker does this project use?"** — GitHub Issues / GitLab Issues / Jira /
Azure Boards / none.

This drives:
- `issue_tracker` condition (`none` drops the ticket-based rules)
- `{{ISSUE_TRACKER}}` name
- `{{PR_NOUN}}` — "MR" for GitLab (merge requests), "PR" for everything else (GitHub, Bitbucket,
  Azure DevOps)
- `{{PR_REVIEW_RULE}}` — e.g. for GitHub with GitHub Issues:
  *"PR for review — push the branch, open a PR with `gh pr create` linked to the issue (`Closes #N`)"*;
  for Jira: *"PR for review — push the branch, open a PR and link the Jira issue key in the
  title/description"*; for Azure DevOps: *"PR for review — push the branch, open a pull request with
  `az repos pr create` and link the work item"*

When there is a tracker, also ask: **"Is the ticket format written down anywhere?"** Record
where (a page, a template in the repo), or that none is written and new tickets copy the
headings of the team's recent ones. Ask about summary prefixes and any marker the team uses
for a ticket that is superseded. Sets `{{TICKET_FORMAT}}` and `{{TICKET_CONVENTIONS}}`.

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
| Jira / Confluence / Jira Service Management / Bitbucket / Compass | Atlassian (official, one server) | `claude mcp add --transport http atlassian https://mcp.atlassian.com/v2/mcp` then `/mcp` to sign in (OAuth) |
| GitHub | None — use the `gh` CLI | Run `gh auth status`. If it isn't signed in, the developer runs `gh auth login` in their own terminal |
| GitLab | GitLab (official, built into GitLab) | `claude mcp add --transport http gitlab https://gitlab.com/api/v4/mcp` (self-managed: `https://<host>/api/v4/mcp`) then `/mcp` to sign in |
| Azure DevOps | Microsoft (official, local) | `claude mcp add azure-devops -- npx -y @azure-devops/mcp <organization>` — needs Node.js. The hosted `mcp.dev.azure.com` server doesn't support Claude Code yet |

**Atlassian is one server.** Jira, Confluence, Jira Service Management, Bitbucket, and Compass all go
through Atlassian's single official server. Add it once, named `atlassian`, however many Atlassian
products the developer names. Never add separate `jira` / `confluence` servers, and don't substitute a
community Atlassian server. If an existing config points at `https://mcp.atlassian.com/v1/sse`, it's
dead (SSE was retired 30 June 2026) — offer to remove it and add the v2 server instead.

**GitHub uses `gh`, not MCP.** Don't add a GitHub MCP server or ask for a personal access token. If
an existing config has a `github` MCP server, mention that `gh` covers it and offer to remove it.

**Azure DevOps is per project — ask.** It isn't installed globally. If the remote is on
`dev.azure.com` / `visualstudio.com`, the repo has `azure-pipelines.yml`, or the developer picked
Azure Boards, ask: *"Install the Azure DevOps MCP server for this project?"* If yes, use project or
local scope — never `--scope user`, because the server is bound to one organization. If no, Claude
still has the `az` CLI.

**Figma is per project — ask.** It isn't installed globally. If the project has a frontend or the
developer mentions Figma, ask: *"Do this project's designs live in Figma?"* If yes, install Figma's
plugin — it bundles the MCP server and Figma's own skills — from the target repo's root, at the scope
the developer picks: `claude plugin install figma@claude-plugins-official --scope local` (just them)
or `--scope project` (the team, via `.claude/settings.json` — commit it). Then they run `/plugin`,
select `figma` on the **Installed** tab, and sign in. Tell them usage depends on their Figma seat:
the free Starter plan and View/Collab seats get 20 reads a month, paid Dev/Full seats 200+ a day.
Don't also add a `figma` MCP server — the plugin provides it.

Ask which scope the developer wants (Azure DevOps: project or local only):
- **Project** (`--scope project`) — writes `.mcp.json` at the repo root; commit it so the team shares
  the config. Never put a literal token in it — reference an environment variable instead, e.g.
  `"headers": { "Authorization": "Bearer ${API_TOKEN}" }`.
- **User** (`--scope user`) — just this developer, every project.
- **Local** (no flag, the default) — just this developer, this project only.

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
3. Offer to run the `claude mcp add` command for them, or to write/update `.mcp.json`. For a
   token-based server, the developer exports the token variable in their own shell first — never ask
   them to paste a token into the chat.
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
message). `install.sh` already installs the team set (`superpowers`, `feature-dev`,
`frontend-design`, `caveman`, `claude-mem`, `guardrails`) — run `claude plugin list` to see what's there and
suggest only what's missing. Rough mapping (all from the `claude-plugins-official` marketplace
unless noted):

- Always useful: `superpowers` (skills framework, planning/TDD/debugging discipline)
- Feature work in any codebase: `feature-dev`
- Has a frontend / does UI work: `frontend-design` (Figma is handled in Step 6)
- Calls LLMs / uses Langfuse: `langfuse`
- Wants persistent cross-session memory: `claude-mem` (`thedotmack` marketplace)

Give each suggestion with its install command, e.g.
`claude plugin install langfuse@claude-plugins-official`. Only suggest — installing is the
developer's choice.

## Step 9 — Summary

Tell the developer:
- Where the file was written (`.claude/CLAUDE.md`)
- A one-line summary of the key rules that were conditioned in (VCS, issue tracker, branching, CI)
- Which MCP servers were set up and that they still need to `/mcp` authenticate (Figma: `/plugin`)
- Which plugins you suggested
- That they should review `.claude/CLAUDE.md`, edit anything that's not quite right, and commit it

## Guardrails

- **Detect before asking.** Never ask for something the repo already states.
- **Never guess a stack fact.** If detection is ambiguous, ask.
- **No secrets.** Never request, store, or commit API keys, tokens, or OAuth secrets.
- **Temp clones are read-only and deleted.** Only ever write `.claude/CLAUDE.md` to the real target.
- **The file must be self-consistent.** A project with no issue tracker has no "link the issue" rule;
  a project with no deploy target has no deployment section.
