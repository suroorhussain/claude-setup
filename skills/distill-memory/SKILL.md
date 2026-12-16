---
name: distill-memory
description: >
  Move the general rules out of Claude's memory files and into this setup's skills, standards,
  global CLAUDE.md and hooks, so that they reach every machine and project. Reads the memories
  that are new or changed since the last run, maps each rule to a destination, drafts the
  changes for review, checks them, and cleans the memories up last. Invoke explicitly with
  /distill-memory.
disable-model-invocation: true
user-invocable: true
---

# /distill-memory — turn memories into skills

## Overview

A memory file exists on one machine, for one project, and is read only when Claude judges it
relevant. A rule that should hold everywhere belongs in the setup repo. This skill finds
those rules in the memories and moves them, and leaves project facts where they are.

Four things hold throughout:

- **The user decides at every stage.** Show the table, the conflicts and each draft, and
  wait. A question is not approval.
- **Nothing is written outside the notes folder until the user approves it.** That covers
  the repo, the machine's `~/.claude/` and every memory.
- **Memories are edited last**, after the changes that replace them are installed and
  checked. Until then the memories are what makes sessions behave well.
- **A ruling for one case is not a rule.** It stays with that case.

## 1. Find the repo and the notes folder

- The setup repo is the clone that holds `global/CLAUDE.md` and `skills/`. If the current
  directory isn't it, ask where it is.
- The notes folder holds this skill's working files: the mapping (`mapping.md`) and the
  baselines. Ask where it is on the first run. It must never be committed. A folder outside
  any git repository needs no check. If `git -C <folder> rev-parse --show-toplevel` prints a
  repository, git must ignore the folder: `git -C <folder> check-ignore -q .` exits 0. If it
  doesn't, refuse to write there and ask for another place or for an exclude entry.
- Record progress in `mapping.md` after every batch, with the files covered, so that an
  interrupted run resumes from that file.

## 2. Choose the memories

- List every memory folder: the default one for each project, and any `autoMemoryDirectory`
  a project's settings name. Give the file count and the newest change for each.
- **Ask which projects to use.** Never assume all of them.
- Compare the chosen folders with the last baseline, run from the same directory each time:

  ```sh
  sha256sum --check --quiet <notes>/memory-baseline-<last date>.txt
  find <memory folders> -name '*.md' | sort \
    | comm -13 <(cut -c67- <notes>/memory-baseline-<last date>.txt | sort) -
  ```

  The first command prints the changed and the deleted files, the second the new ones. On
  macOS, `shasum -a 256` stands in for `sha256sum`.
- Read every new and changed memory in full. A one-line index entry is not the memory. On
  the first run there is no baseline, so read them all, in batches.
- An unchanged memory was read in an earlier run. Read it again when a new or changed
  memory links to it or covers the same subject, so that the later decision can be set
  against the earlier one.
- An index file is not a memory, so it gets no class. Its lines are fixed in step 8,
  together with the memories they point at.
- Read the current skills, standards and global CLAUDE.md too. A rule can only be placed,
  or found to conflict, against what is already there.

## 3. Read the reviews the user received

Memories come mostly from corrections made in chat. Review comments on the user's own pull
requests are the other source, and they show what the user's own checks missed.

- Start from the memories that record a review, and fetch only the PRs they don't cover.
  Fetch all three kinds of comment. The `using-github` skill has the commands.
- If the host's CLI isn't signed in, skip this step and report it as not done.

## 4. Write the mapping

One row per rule, in `mapping.md`:

| Column | Holds |
|---|---|
| Rule | The rule in general words |
| Why | The reason the user gave, or the incident behind it |
| Sources | The memories and reviews it came from |
| Destination | Where it goes (see below) |
| Kind | generic, tool, language, or project-only |
| Times | How many separate times it came up |

Destinations:

| The rule is about | It goes to |
|---|---|
| How the user wants Claude to work, in every session | Global CLAUDE.md |
| What to do in one kind of task (reviewing, shipping, ticket writing) | A workflow skill, which names no tool |
| The commands and quirks of one tool | That tool's skill |
| How code is written or structured | The standards files |
| Something a program can check | A hook or a CI step, not prose |
| One project's facts or decisions | The project's CLAUDE.md, or it stays in memory |

Rules for the rows:

- **Count the times.** A rule goes to the repo when it came up at least twice, or when the
  user called it a standing rule. A rule with one case behind it goes on a held list until
  a second case turns up.
- **A ruling for one case stays a decision of that case.** "For this PR only" and "that was
  an exception" mean exactly that.
- **A later decision beats an earlier one.** Before taking a memory as current, look for a
  newer memory, a journal entry or a ticket that changed it.
- **List every conflict**, between two memories or between a memory and the repo, with a
  recommendation for each. Never settle one silently.

Then classify each memory read:

| Class | Meaning | What happens to it in step 8 |
|---|---|---|
| absorb | All of it is a general rule | Deleted |
| partial | It holds a general rule and a project fact | The general part is removed |
| stay | Project fact, or a one-case ruling | Nothing |
| conflict | It disagrees with a later ruling or with the repo | Decided by the user |
| stale | Its facts or status lines are out of date | Fixed or deleted, on the user's word |

A memory that a later one replaced is stale. Conflict is for two rulings that both claim
to be current, and for a memory that disagrees with the repo.

**Show the mapping, the conflicts and the stale list, and wait for the user's review.**

## 5. Draft the changes

- Extend an existing skill where one fits. Propose a new skill only when the rules have
  enough evidence and no home. Fold a thin candidate into another skill.
- **The repo may be public.** State each rule in general words: no client, project, ticket,
  pull request or person's name, and no machine path. Test cases and transcripts never
  enter the repo.
- Keep the reason next to each rule. A rule without its why gets dropped by the next
  editor.
- For an existing file, show the literal before and after. For a new file, show the plan
  first. Wait for a yes on each.

## 6. Check each change

- Run a task the rule was written for, once without the change and once with it, and
  compare. Take the task from the incident behind the rule.
- **The run without the change must not be able to read it.** Give that run a copy of the
  fixture that doesn't hold the new text, and check afterwards that it read no file from
  the skill's folder. A baseline that read the skill proves nothing.
- Checks are dry runs on throwaway copies: nothing posted, pushed or written to a real
  tracker. Name the model of every subagent a check starts.
- Report what each run did, including the runs that failed.

## 7. Install

- Ask how this machine is updated: through `install.sh`, or by hand. `install.sh` replaces
  the global CLAUDE.md, so a machine that keeps sections of its own there is updated by
  hand.
- Ask before every commit and every push. Before a commit, search the staged diff for
  ticket keys and for the names that appear in the memories.

## 8. Clean the memories up

Only now, and only with the user's yes on each memory:

- Check the memory's hash against the one recorded when it was read. If it changed, read
  it again before proposing anything.
- **absorb:** delete it, and its line in the index.
- **partial:** remove the general part and keep the project fact. Show before and after.
- **stale:** rewrite it to the current state, with today's date, or delete it. When the
  current fact can't be verified from here, ask. Never guess one.
- Keep the index small: it loads every session. See `docs/memory-pattern.md` for the filing
  rule.
- Write a new baseline when the edits are done:

  ```sh
  find <memory folders> -name '*.md' -print0 | sort -z \
    | xargs -0 sha256sum > <notes>/memory-baseline-<today>.txt
  ```

## Red flags

| Thought | Reality |
|---|---|
| "The user said yes to the plan, so I can edit the memories." | Each memory edit gets its own yes, and they come last (8). |
| "The skill has the rule now, so the memory can go." | Not until the change is installed on this machine and checked (6, 7). |
| "The user ruled this way once, so it is the rule." | One case is a decision for that case. Hold it until a second (4). |
| "This memory says how it is done." | Look for a later decision first (4). |
| "The index line tells me what the memory says." | Read the file in full (2). |
| "Both memories can't be right, so I'll take the newer one." | List the conflict with a recommendation and wait (4). |
| "The example needs the ticket key to make sense." | The repo may be public. Say it in general words (5). |
| "The baseline run did well too, so the skill isn't needed." | Check that the baseline didn't read the skill (6). |
| "The fact is probably different now, so I'll update it." | Verify it or ask. Never guess a fact into a memory (8). |
