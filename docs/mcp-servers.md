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

**Atlassian is one server.** Add it once, named `atlassian`, however many Atlassian products you use.
Don't add separate `jira` / `confluence` servers or community Atlassian servers that split them. The
old `/v1/sse` endpoint stopped working on 30 June 2026 — if you have it configured, remove it and
re-add with the command above. The v2 server exposes a small discover-and-run tool set by default;
append `?tools=all` to the URL if you want every tool listed up front.

**GitHub goes through `gh`, not MCP.** Claude already drives `gh` well through Bash (`gh pr create`,
`gh issue view`, `gh api`), and `gh auth login` avoids keeping a personal access token around. Run
`gh auth status` to check you're signed in.

After adding any server, run `/mcp` inside Claude Code to authenticate and confirm it's connected.

## Rules

- **Never commit credentials.** `.mcp.json` holds server URLs and config — not tokens. Tokens come
  from `/mcp` OAuth or environment variables (`${VAR}` in `.mcp.json`), never the committed file.
- **Verify before trusting this table.** MCP offerings change fast — new official servers appear,
  URLs move. If something doesn't work, check the vendor's docs and the current Claude Code MCP docs.
- **Least privilege.** When an MCP server asks for scopes, grant the minimum the team actually needs.
- **A CLI is often enough.** If a tool has a good CLI (`gh`, `az`, `glab`) and no MCP server — or the
  MCP server adds little — just let Claude use the CLI. Don't add an MCP server for its own sake.
