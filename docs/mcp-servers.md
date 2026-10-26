# MCP Servers — connecting Claude Code to your tools

MCP (Model Context Protocol) servers let Claude Code read and write your external tools — issue
trackers, repos, wikis. `/project-init` runs an MCP setup session based on the tools you name; this
doc is the fuller human reference.

## How MCP setup works

- **You guide, Claude doesn't harvest secrets.** Claude prints the setup command and tells you what
  credentials to gather. OAuth and token entry happen in your browser / your hands.
- **Project-scoped config goes in `.mcp.json`** at the repo root — commit it so the whole team shares
  the server config. Each team member still authenticates individually (run `/mcp`).
- **User-scoped servers** are added with `claude mcp add …` and live in your user config.

`.mcp.json` format:

```json
{
  "mcpServers": {
    "<name>": { "type": "http", "url": "<url>" }
  }
}
```

`claude mcp add` syntax:

```bash
# remote HTTP server
claude mcp add --transport http <name> <url>

# local stdio server
claude mcp add -e API_KEY=value <name> -- npx <package>

# from a JSON blob
claude mcp add-json <name> '{"type":"http","url":"..."}'
```

## Tool → MCP mapping

| Tool | Official MCP? | Setup | Auth |
|------|---------------|-------|------|
| **Jira / Confluence / Bitbucket** | ✅ Atlassian | `claude mcp add --transport http atlassian https://mcp.atlassian.com/v1/sse` | OAuth — run `/mcp` to authenticate in-browser |
| **GitHub** | ✅ GitHub | `claude mcp add --transport http github https://api.githubcopilot.com/mcp/` | OAuth — run `/mcp` to authenticate |
| **GitLab** | ✅ GitLab | `claude mcp add --transport http gitlab https://mcp.gitlab.com/` | OAuth or PAT — run `/mcp` to authenticate |
| **Linear** | ✅ Linear | `claude mcp add --transport http linear https://mcp.linear.dev/` | API key |
| **Azure DevOps** | ❌ none official (as of writing) | The `az` CLI / `az repos` / `az boards` covers most needs. Check the MCP directory for a community server if you need deeper integration. | — |

After adding any server, run `/mcp` inside Claude Code to authenticate and confirm it's connected.

## Rules

- **Never commit credentials.** `.mcp.json` holds server URLs and config — not tokens. Tokens come
  from `/mcp` OAuth or environment variables, never the committed file.
- **Verify before trusting this table.** MCP offerings change fast — new official servers appear,
  URLs move. If something doesn't work, check the current Claude Code MCP docs.
- **Least privilege.** When an MCP server asks for scopes, grant the minimum the team actually needs.
- **A CLI is often enough.** If a tool has a good CLI (`gh`, `az`, `glab`) and no MCP server — or the
  MCP server adds little — just let Claude use the CLI. Don't add an MCP server for its own sake.
