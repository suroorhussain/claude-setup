# MCP Servers — connecting Claude Code to your tools

MCP (Model Context Protocol) servers let Claude Code read and write your external tools — issue
trackers, repos, wikis. `/project-init` runs an MCP setup session based on the tools you name; this
doc is the fuller human reference.

## How MCP setup works

- **You guide, Claude doesn't harvest secrets.** Claude prints the setup command and tells you what
  credentials to gather. OAuth and token entry happen in your browser / your hands.
- **Pick a scope** with `--scope` on `claude mcp add`:

  | Scope | Who gets it | Stored in |
  |-------|-------------|-----------|
  | `local` (the default) | You, in this project only | `~/.claude.json` |
  | `project` | Everyone in the repo — commit the file | `.mcp.json` at the repo root |
  | `user` | You, in every project | `~/.claude.json` |

- **Each person authenticates individually**, even for a shared `.mcp.json` — run `/mcp` inside
  Claude Code.

`.mcp.json` format — reference tokens through environment variables, never literally:

```json
{
  "mcpServers": {
    "<name>": { "type": "http", "url": "<url>" },
    "<token-based name>": {
      "type": "http",
      "url": "<url>",
      "headers": { "Authorization": "Bearer ${API_TOKEN}" }
    }
  }
}
```

`claude mcp add` syntax:

```bash
# remote HTTP server
claude mcp add --transport http <name> <url>

# remote HTTP server with a token header
claude mcp add --transport http <name> <url> --header "Authorization: Bearer $TOKEN"

# local stdio server
claude mcp add -e API_KEY=value <name> -- npx <package>
```

## Tool → MCP mapping

Last checked: November 2026.

| Tool | Official MCP? | Setup | Auth |
|------|---------------|-------|------|
| **Jira / Confluence / Jira Service Management / Bitbucket / Compass** | ✅ Atlassian — **one server for all of them** | `claude mcp add --transport http atlassian https://mcp.atlassian.com/v2/mcp` | OAuth — run `/mcp`. API tokens also work once an org admin enables them |
| **GitHub** | Not used — Claude uses the `gh` CLI | `gh auth login` once, in your own terminal | `gh` keeps the login in your system keychain — no token in any Claude config |
| **GitLab** | ✅ GitLab (built into GitLab) | `claude mcp add --transport http gitlab https://gitlab.com/api/v4/mcp` — self-managed: `https://<your-host>/api/v4/mcp` | OAuth — run `/mcp`. Fine-grained PATs also work; legacy PATs are rejected |
| **Azure DevOps** | ✅ Microsoft (local server) | `claude mcp add azure-devops -- npx -y @azure-devops/mcp <organization>` — needs Node.js | See [microsoft/azure-devops-mcp](https://github.com/microsoft/azure-devops-mcp). The hosted server (`https://mcp.dev.azure.com/<org>`) doesn't support Claude Code yet |
| **Figma** | ✅ Figma (remote server) | Per project, as Figma's plugin: `claude plugin install figma@claude-plugins-official --scope local` (or `--scope project`). Without the plugin: `claude mcp add --transport http figma https://mcp.figma.com/mcp` | OAuth — `/plugin` → **Installed** → `figma` (or `/mcp` if added by hand). Usage is capped by your Figma plan — see [Figma plan limits](#figma-plan-limits) |

**Atlassian is one server.** Add it once, named `atlassian`, however many Atlassian products you use.
Don't add separate `jira` / `confluence` servers or community Atlassian servers that split them. The
old `/v1/sse` endpoint stopped working on 30 June 2026 — if you have it configured, remove it and
re-add with the command above. The v2 server exposes a small discover-and-run tool set by default;
append `?tools=all` to the URL if you want every tool listed up front.

**Azure DevOps is per project.** It isn't installed globally — `/project-init` asks whether to add
it when the repo looks like an Azure DevOps project. Add it at local or project scope, never
`--scope user`: the server is bound to one organization, so a user-scope install would point every
repo at that org.

**Figma is per project too.** `/project-init` asks whether the project's designs live in Figma and,
if so, installs Figma's plugin for that repo. Projects without Figma designs don't load it, and you
don't spend a free plan's monthly reads by accident.

**GitHub goes through `gh`, not MCP.** Claude already drives `gh` well through Bash (`gh pr create`,
`gh issue view`, `gh api`), and `gh auth login` avoids keeping a personal access token around. Run
`gh auth status` to check you're signed in.

After adding any server, run `/mcp` inside Claude Code to authenticate and confirm it's connected.

## Figma plan limits

Figma's MCP server works on every plan, including the free Starter plan, but your plan and seat
decide how much you can use it. From Figma's
[rate limits page](https://developers.figma.com/docs/figma-mcp-server/rate-limits-access/):

| Plan and seat | Read tool calls |
|---------------|-----------------|
| Starter (free), or a View / Collab seat on any plan | 20 per month |
| Professional — Dev or Full seat | 200 per day, 10 per minute |
| Organization — Dev or Full seat | 200 per day, 15 per minute |
| Enterprise — Dev or Full seat | 600 per day, 20 per minute |

- **Only reads count.** Write tools (`generate_figma_design`, `create_new_file`,
  `add_code_connect_map`) and `whoami` are exempt.
- **20 a month is a trial allowance.** Implementing one screen usually takes several reads: the
  design context, a screenshot, the variables, and more if a big frame has to be fetched in parts.
  That's a handful of screens a month.
- **Write to canvas needs a paid plan.** Claude building designs in Figma, which is what the
  `figma-ux-designer` skill does, needs a Professional, Organization, or Enterprise plan, and a Full
  seat to write outside your drafts. It's free during Figma's beta and will become usage-based.
- **The desktop server needs a paid Dev or Full seat.** Use the remote server.
- The cheapest way past the free cap is a Dev seat on Professional ($12/month when checked); a Full
  seat ($16/month) adds write to canvas. Check [figma.com/pricing](https://www.figma.com/pricing/).

## Rules

- **Never commit credentials.** `.mcp.json` holds server URLs and config — not tokens. Tokens come
  from `/mcp` OAuth or environment variables (`${VAR}` in `.mcp.json`), never the committed file.
- **Verify before trusting this table.** MCP offerings change fast — new official servers appear,
  URLs move. If something doesn't work, check the vendor's docs and the current Claude Code MCP docs.
- **Least privilege.** When an MCP server asks for scopes, grant the minimum the team actually needs.
- **A CLI is often enough.** If a tool has a good CLI (`gh`, `az`, `glab`) and no MCP server — or the
  MCP server adds little — just let Claude use the CLI. Don't add an MCP server for its own sake.
