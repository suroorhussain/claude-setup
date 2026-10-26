# Memory & Hooks Pattern

Two patterns that make Claude Code consistent across sessions: **persistent memory** (so it remembers
context, preferences, and decisions) and **hooks** (so process rules are enforced by the harness, not
by hope). Both are optional but strongly recommended for team work.

---

## 1. Persistent file-based memory

By default Claude starts every session blank. A file-based memory store fixes that: a directory of
small markdown files, each holding **one fact**, plus an index that loads into context at session
start.

### Two ways to get it

- **The `claude-mem` plugin** — gives you the memory store, a session-start loader, and search tools
  out of the box. Easiest path. See `docs/plugins.md`.
- **DIY** — a `MEMORY.md` index file plus a `memory/` directory, loaded by a session-start hook (see
  section 2). More control, no dependency.

### Structure (either way)

```
.claude/
  MEMORY.md            # the index — one line per memory, loaded every session
  memory/
    <slug>.md          # one fact per file
```

Each memory file has frontmatter so the system can decide relevance:

```markdown
---
name: <short-kebab-case-slug>
description: <one-line summary — used to decide relevance during recall>
metadata:
  type: user | feedback | project | reference
---

<the fact. Link related memories with [[their-slug]].>
```

| Type | Holds |
|------|-------|
| `user` | Who the developer is — role, expertise, preferences |
| `feedback` | How Claude should work — corrections and confirmed approaches, **with the why** |
| `project` | Ongoing work, goals, constraints not derivable from the code or git history |
| `reference` | Pointers to external resources — dashboards, tickets, docs |

`MEMORY.md` is just an index: `- [Title](memory/file.md) — one-line hook`. Never put memory content
in the index itself.

### Rules that keep memory useful

- **One fact per file.** Easy to update, easy to delete when it goes stale.
- **Don't store what the repo already records.** Code structure, past fixes, git history, and
  `CLAUDE.md` are not memories. If something is worth remembering, it's the *non-obvious* part.
- **Convert relative dates to absolute.** "Next sprint" is meaningless in three months.
- **Update, don't duplicate.** Before adding a memory, check whether one already covers it.
- **Delete wrong memories.** A stale memory is worse than none.
- **Treat recalled memories as background, not instructions.** They reflect what was true when
  written — verify before acting on them.

---

## 2. Hooks — enforce process at the harness level

Hooks are shell commands the harness runs at defined lifecycle points. They are the enforcement arm
of `~/.claude/CLAUDE.md`: a rule that Claude *should* follow becomes a rule the harness *makes* it
see. Configure them in `settings.json` (`~/.claude/settings.json` for global, `.claude/settings.json`
for a project).

### Pattern A — SessionStart: surface the standards every session

```json
{
  "hooks": {
    "SessionStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "printf '{\"systemMessage\":\"Before writing code, read the applicable standards in ~/.claude/skills/. Plan first. No auto-accept edits. No autonomous runs.\"}'",
            "timeout": 5000
          }
        ]
      }
    ]
  }
}
```

### Pattern B — PreToolUse on Edit|Write: remind based on what's being edited

A hook can inspect the file path being edited and inject the relevant standard:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [
          {
            "type": "command",
            "command": "jq -r '.tool_input.file_path // \"\"' | { read -r f; case \"$f\" in *.py) printf '{\"systemMessage\":\"Follow ~/.claude/skills/coding-standards.skill.md\"}' ;; *.ts|*.tsx) printf '{\"systemMessage\":\"Follow ~/.claude/skills/frontend-coding-standards.skill.md\"}' ;; */prompts/*.md) printf '{\"systemMessage\":\"Follow ~/.claude/skills/prompt-engineering-standards.skill.md\"}' ;; esac; }",
            "timeout": 5000
          }
        ]
      }
    ]
  }
}
```

### Pattern C — PreToolUse on plan mode: surface architecture standards before designing

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "EnterPlanMode",
        "hooks": [
          {
            "type": "command",
            "command": "printf '{\"systemMessage\":\"Planning: read the architecture standards in ~/.claude/skills/ before designing. Every plan needs Error Handling Design, a Pre-Feature Failure Checklist, and a Logging Plan.\"}'",
            "timeout": 5000
          }
        ]
      }
    ]
  }
}
```

### Pattern D — Stop: run the test suites before a task is considered done

```json
{
  "hooks": {
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "<your unit test command>; test $? -eq 0 || { echo 'TESTS FAILED — fix before finishing.'; exit 1; }",
            "timeout": 120000
          }
        ]
      }
    ]
  }
}
```

`/project-init` can scaffold a project-level `.claude/settings.json` with the test command filled in.
Adjust matchers and commands to your stack — these are patterns, not fixed config.

### Why hooks matter for a team

Documentation can be skipped; a hook cannot. The same logic as "every rule that can be a CI check
must be a CI check" — every process rule that can be a hook should be a hook. It is the difference
between a standard that's followed and one that's merely written down.
