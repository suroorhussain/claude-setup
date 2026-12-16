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
- **Keep the index small.** It loads every session, so it holds only what most sessions need:
  feedback, user and reference memories. List project memories in topic index files
  (`<topic>-index.md`, one line per memory; a memory may sit in several), and point at each topic
  index from the main one. When a task names a ticket or a PR, search the memory folder for it.
- **Move general rules out.** A memory lives on one machine, in one project. `/distill-memory`
  moves the rules that should hold everywhere into the skills and standards in this repo.

---

## 2. Hooks — enforce process at the harness level

Hooks are shell commands the harness runs at defined lifecycle points. They are the enforcement arm
of `~/.claude/CLAUDE.md`: a rule that Claude *should* follow becomes a rule the harness *makes* it
see. Configure them in `settings.json` (`~/.claude/settings.json` for global, `.claude/settings.json`
for a project).

Two details trip people up:

- **`timeout` is in seconds**, not milliseconds.
- **`systemMessage` is shown to you, not to Claude.** To give *Claude* context, a SessionStart hook
  prints plain text to stdout; other events return `hookSpecificOutput.additionalContext`.

### Pattern A — SessionStart: surface the standards every session

```json
{
  "hooks": {
    "SessionStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "echo 'Before writing code, read the applicable standards in ~/.claude/skills/. Plan first. No auto-accept edits. No autonomous runs.'",
            "timeout": 10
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
            "command": "jq -r '.tool_input.file_path // \"\"' | { read -r f; case \"$f\" in *.py) s=coding-standards ;; *.ts|*.tsx) s=frontend-coding-standards ;; */prompts/*.md) s=prompt-engineering-standards ;; *) exit 0 ;; esac; printf '{\"hookSpecificOutput\":{\"hookEventName\":\"PreToolUse\",\"additionalContext\":\"Follow ~/.claude/skills/%s.skill.md\"}}' \"$s\"; }",
            "timeout": 10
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
            "command": "printf '{\"hookSpecificOutput\":{\"hookEventName\":\"PreToolUse\",\"additionalContext\":\"Planning: read the architecture standards in ~/.claude/skills/ before designing. Every plan needs Error Handling Design, a Pre-Feature Failure Checklist, and a Logging Plan.\"}}'",
            "timeout": 10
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
            "command": "jq -e '.stop_hook_active' >/dev/null && exit 0; <your unit test command> >/dev/null 2>&1 || { echo 'Unit tests are failing - fix them before finishing.' >&2; exit 2; }",
            "timeout": 300
          }
        ]
      }
    ]
  }
}
```

- **Exit code 2** sends stderr back to Claude and keeps it working. Any other non-zero exit is only
  shown to you — Claude stops anyway.
- **`stop_hook_active`** is true when Claude is already continuing because of a Stop hook. The
  check gives Claude one retry instead of looping on a failure it can't fix.
- **Stop fires at the end of every turn**, including plain Q&A — keep the command fast (unit tests
  only).

Put this in the project's `.claude/settings.json` with that project's test command. Adjust matchers
and commands to your stack — these are patterns, not fixed config.

### Why hooks matter for a team

Documentation can be skipped; a hook cannot. The same logic as "every rule that can be a CI check
must be a CI check" — every process rule that can be a hook should be a hook. It is the difference
between a standard that's followed and one that's merely written down.
