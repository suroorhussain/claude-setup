---
name: writing-tickets
description: Use when the user asks to write, draft, split, break down, link, rewrite or tidy tickets in an issue tracker - a story's subtasks, a bug, a spike, a rewrite of a ticket to the team's format, the links and order between tickets, or a comment that records a deviation. Typical asks - "break this down into tickets", "draft the subtasks", "write a ticket for this", "rewrite this ticket to our format", "which of these block each other", "add a comment on the ticket".
---

# Writing tickets

## Overview

This skill covers what a ticket says, how work is split into tickets, and how tickets are
linked. It names no tool. The calls for an Atlassian tracker are in the `using-atlassian`
skill.

Three things hold throughout:

- **The user sees the literal text before it is posted**: every description, comment and
  summary, grouped by ticket. A summary of the change is not enough.
- **A ticket is a unit that is reviewed and reverted on its own.** It does one complete
  thing, and it never leaves something broken for a later ticket to mend.
- **The description is the contract agreed at grooming.** After that it isn't rewritten to
  match what was built.

## 1. Before drafting

- **Questions for product come first.** Send them as a short write-up of the flow and its
  side effects, with numbered questions. Ticket creation waits for the answer. Record the
  answer with its effect on each ticket.
- **Check every code claim against the code**: a path, a name, "this already validates
  that", how something behaves today. A ticket written from memory goes stale before
  anyone picks it up.

## 2. Splitting the work

In order of preference:

1. **Split.** One ticket does one complete thing and nothing else. Splitting a big piece
   of work is fine. Bundling several small pieces is not, however related they are.
2. **Combine only when either half alone breaks behaviour**, such as a front-end and a
   back-end change that each break the app until the other lands. Say why in the ticket.
3. **Rarely, split a coupled change across tickets.** It needs a stated reason and the
   steps that limit the impact while only one part has landed. Say both in the tickets.

Two checks on every breakdown:

- **Each ticket lands alone without breaking anything.** Limiting what a feature does is
  fine, and a later ticket widens it. Leaving it broken is not.
- **A pass-through layer isn't its own ticket.** A layer that only forwards a call is a
  step inside the ticket of the layer it fronts.

## 3. Names

- One concept has one name in every ticket and at every hop: field names, route paths,
  response keys. Search the whole breakdown for each shared noun and make them identical.
- Where two payloads share a name on purpose but differ in shape, say so in the ticket.
- A new entity reuses the existing status names for the same states. Once values are in a
  migration that ran on a deployed database, they stay: read the migrations before
  proposing a rename.

## 4. The text

- **Format.** Use the format the project has written down. Where none is written, copy the
  headings the team's recent tickets use.
- **Open with the behaviour, then the rule for each case**: what is allowed, what is
  forbidden, what is stored. Examples come after and only illustrate. A table row whose
  outcome follows from a broader rule names that rule.
- **Say what to build, never who asked.** The request that started the work stays out of
  the ticket.
- **Point at code by file plus function, class, constant or route.** Never by line number:
  an earlier ticket shifts the lines.
- **A subtask summary never restates its parent's topic.** A tag in the summary is fine
  only when it adds something the parent doesn't say.
- Leave summary prefixes alone unless the user asks.

## 5. Deployment in the ticket

- A ticket that creates a service includes deploying it: its entry in the infrastructure
  code, its sizes, its deploy workflows, and an acceptance criterion that it deploys.
- A ticket that adds a setting says where the setting goes in each environment's
  deployment, not only in the local files.
- A setting the service can't start without carries one more step: tell whoever owns the
  deployment configuration, with the value for each environment, when the PR opens.
- Check all three against the code. A service that only reaches the local setup works on
  a laptop and is missing everywhere else.

## 6. Links and order

- **"Blocked by" is for a technical blocker only.** Ask of each link: what breaks if this
  ticket lands first? It calls a route the other adds, it needs the other's migration, or
  one of its acceptance criteria depends on the other's behaviour. Name the reason in the
  ticket's dependencies.
- **When nothing breaks, the link is "relates to".** Two tickets that are only ordered
  because the design tells the story in that sequence aren't blocked. Such links make free
  tickets look stuck when several people work in parallel.
- **The planned order goes on the last line of the description**, with full ticket keys
  and the current ticket in bold: `Suggested order: KEY-1 → KEY-2 → **KEY-3** → KEY-4`.

## 7. Doc updates

- "Update these docs once it merges" items go in **one comment on the parent story**, each
  tagged with the subtask that triggers it. They aren't an acceptance criterion on every
  subtask, and they don't go in the story's description, which its owner wrote.
- A doc that must change in the same PR as the code is its own subtask, linked to the code
  subtask.
- Ask before leaving a doc out.

## 8. Rewriting a ticket

A rewrite to the team's format keeps the content. Re-home it under the format's headings,
check each code claim against the code, add the order line when the ticket is part of a
planned sequence, and show the literal new text before editing.

## 9. After grooming

- **A deviation found while building is a comment on the ticket.** The description and the
  acceptance criteria stay as agreed, so a reader can tell the agreed scope from the
  delivered one. A major overhaul is the exception and gets a rewrite. The pull request's
  description calls it out too. Say so to the user when you draft the comment.
- A trivial extra that adds value needs no ticket. A non-trivial extra that the ticket
  doesn't need in order to work gets its own ticket.
- A superseded subtask is renamed with the project's "to delete" prefix when the tracker
  has no "won't do" status.

## 10. Posting

1. Show the literal text, grouped by ticket, and wait for the user's yes.
2. Post it with the tracker tool. For an Atlassian tracker, read `using-atlassian` first.
3. Read back every write. Some calls report success and change nothing.

## Red flags

| Thought | Reality |
|---|---|
| "These three small pieces are related, so one ticket." | Each is its own ticket. Bundling hides which piece a change belongs to (2). |
| "This ticket adds half, and the next one makes it work." | No ticket leaves something broken. Limit the feature instead (2). |
| "The proxy route needs its own ticket." | A pass-through layer is a step in the ticket of the layer it fronts (2). |
| "The design lists this one second, so it is blocked by the first." | Blocked means something breaks. Otherwise "relates to" and the order line (6). |
| "The product owner asked for this, so say so." | The ticket says what to build, never who asked (4). |
| "It's at line 212." | File and symbol. Lines move (4). |
| "The ticket says the service already checks this." | Did you check? Verify each claim against the code (1). |
| "The build differs from the ticket, so update the description." | Add a comment. The description is the agreed contract (9). |
| "Every subtask gets a 'docs updated' criterion." | One comment on the parent, each item tagged with its subtask (7). |
| "I described the change, so I can post it." | The user approves the literal text (10). |
