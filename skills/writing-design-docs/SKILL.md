---
name: writing-design-docs
description: Use when the user asks to write, draft, restructure, update or check a design document or a wiki page - a design or decision page, a contract or schema page, a page that records the current implementation, a gap analysis of a page against the code, a process or strategy page, an infrastructure document for an upcoming feature - or to edit the diagram that belongs to one. Typical asks - "write the design page", "document this contract", "check the page against the code", "update the diagram", "write this up for the infra team".
---

# Writing design docs

## Overview

This skill covers what a design page says, at what level, and how it is kept true. It names
no tool. The calls for an Atlassian wiki are in the `using-atlassian` skill.

Three things hold throughout:

- **Say which kind of page it is before writing.** The kind decides when the page is
  written, what goes on it, and which of the page and the code is right when they differ.
- **Never invent a rule to fill a gap.** People and agents build from these pages, so a
  plausible rule that nobody decided gets built.
- **The user sees the literal text before it is published**, and the exact old and new
  wording for an edit.

## Pick the reference

| Situation | Read |
|---|---|
| Writing or restructuring a contract page, or a design page that several parts build from | [references/contract-page.md](references/contract-page.md) |
| Editing a diagram in Lucid | [references/lucid-diagrams.md](references/lucid-diagrams.md) |

## 1. Which kind of page

| Kind | Written | Holds |
|---|---|---|
| Design or decision page | Before its tickets | The desired state and the decisions behind it |
| Contract page | Before the code that depends on it | What several services agree on, and nothing about how it is produced |
| Current-implementation page | After the code, in the same PR | What the code does today. Non-normative. |
| Working page | While a problem is worked out | Functional problems and their solutions only |
| Comparison page | Before a decision | The options. No recommendation when the user asks for a neutral one. |
| Process or strategy page | When the process is agreed | The end state |
| Infra document for a feature | Before the rollout | What that feature needs from the infrastructure |

- Name the kind in your plan. A diagram that states a design, such as an entity diagram,
  is a design page.
- "Docs first" and "docs last" are both right, for different kinds. A design page comes
  before its tickets. An as-built page comes after the code, so it records what was
  actually built. When the user's order is unclear, ask which kind is meant.
- Lower-level detail for a working page goes on a child page for each area. The child
  page later feeds the tickets and the developer docs.

## 2. Before writing

- **Fetch a living page again before proposing a change to what it covers**: a service
  boundary, a contract, a pipeline. Never work from an earlier summary. These pages are
  edited often, and an open item may have been settled since.
- **Draft in a notes file first.** The file holds the full text of the page, or the exact
  old and new wording of each edit. A pointer to the chat is not a draft: the chat is
  lost on a restart. That file stays the source. After each publish, bring it in line
  with the published page and record the page's version in it.
- Read the team's existing page of the same kind and follow its format.

## 3. Level of detail

- **Say what each part does, not how.** A design page carries no file paths, no function
  or hook names, and no library options. Those belong to the engineer who builds it.
- **A design page that several parts build from uses the contract page layout too**,
  unless the project has its own layout for design pages. Read
  [references/contract-page.md](references/contract-page.md). Name operations and errors
  by what they mean, say for each part what it does and what it MUST NOT do, and put
  routes, status codes and runtime details in the last section, labelled as not part of
  the contract.
- A ground-level trap found while researching goes to the implementing ticket as a
  proposed comment, not on the page.
- **Leave out what can't be built.** A feature in a mock-up that the API can't support
  gets no line on the page: no open item, and no sentence saying the page doesn't cover
  it. Tell the user in chat that it was left out. Open items are things that can be built
  and aren't decided. An unbuildable item on the page reads as scope.
- **Flow pages stay generic.** They give the reader an idea of what happens. They carry
  no column-level shapes, no per-stage counts, and no detail that changes often. Update
  one only when the flow itself is wrong: a route, who fetches what, how it completes.
  Add no implementation caveats unless the user asks.

## 4. Contract pages

- **The contract doesn't depend on the transport.** Wire mechanics go in one section at
  the end, labelled as the current binding and as not part of the contract. The transport
  may change, and the page must survive that.
- **Say what a message means, not when a service sends it.** When it is sent is
  implementation.
- **A gap stays a gap.** Where the meeting or the diagram left a shape undecided, write
  `UNSPECIFIED (do not implement)` and add an open item. Put the mark on the undecided
  part only. A field that was agreed, with a type nobody stated, is still built: the open
  item is its type.
- **Trace every rule before publishing** to a line of the transcript, a cell of the
  diagram, or an explicit answer from the user. A rule without a source becomes an open
  item. Search the draft for transport words in the same pass.
- **How the contract is produced goes on a companion page**: how a payload is built,
  routing, persistence. That page is non-normative and states what the code does today.
  The contract page gets one scope line and a link to it.

## 5. Desired state and gap analysis

- **A design page declares the desired state.** Where the code differs, the code is the
  gap. Don't rewrite the page toward what runs today: a quirk of the current code would
  then read as a decision.
- The exception is a statement that the system works by something it doesn't. Correct it.
- **Sort each difference into one of three groups:**
  1. The code is wrong. Propose a ticket.
  2. The page is stale because a decision changed. Update the page.
  3. Detail churn. Leave it.
- Write the sorted list and the exact old and new wording of each page edit into the
  notes file. Then show them to the user, before any ticket or edit.

## 6. An infra document for an upcoming feature

- It covers what that feature needs and the problems it could hit, and nothing else.
- The test for each point: does the feature break or misbehave without it? If it doesn't,
  drop the point, or mention it to the user in chat.
- General fixes to the existing infrastructure stay out, even real ones. They bury the
  asks.

## 7. Process and strategy pages

- State the end state only. No cutover story and no dates.
- Use roles, not names.
- A superseded page gets an `[Archived]` prefix in its title. Its body is left alone.

## 8. Keeping pages current

- **A current-implementation page is updated in the same PR as the change it describes.**
  "Keep this page current" fails when it is left to memory, so the update goes on the PR
  checklist.
- **A page stamped "checked at commit X":** before moving the stamp, diff every file the
  page cites between the old stamp and the new commit, and update what changed. A stamp
  moved without the diff certifies text that nobody checked.

## 9. Publishing

1. Show the literal text in your reply, or the exact old and new wording for an edit,
   copied from the notes file. A pointer to the file doesn't show it. Wait for the
   user's yes.
2. Publish with the wiki tool. For an Atlassian wiki, read `using-atlassian` first: a
   page that may carry inline comments is edited as HTML.
3. Read the page back and check that its version moved.
4. Bring the notes file in line with the published page and record the version.

## Red flags

| Thought | Reality |
|---|---|
| "The meeting didn't settle this, so I'll write the sensible rule." | `UNSPECIFIED (do not implement)` and an open item. An invented rule gets built (4). |
| "The code does it differently, so I'll correct the page." | The page declares the desired state. Sort the difference first (5). |
| "I'll describe the messages as they go over the wire." | Transport goes in one binding section at the end (4). |
| "The page should name the function, so the reader can find it." | What each part does, not how (3). |
| "The mock-up shows it, so I'll list it as an open item." | It can't be built. Leave it out (3). |
| "I read this page earlier in the session." | Fetch it again. It may have changed (2). |
| "While I'm here, the deploy settings could be better too." | Does the feature break without it? If not, it stays out (6). |
| "Nothing much changed, so I'll move the stamp." | Diff every cited file first (8). |
| "I'll update the page after the PR merges." | Same PR, on the checklist (8). |
| "I'll write the page straight into the wiki." | Notes file first, and it stays the source (2). |
| "The wording is in my reply, so the notes file can point at it." | The notes file holds the wording itself. The chat is lost on a restart (2). |
| "They asked for a comparison, and one option is clearly better." | No recommendation when a neutral page was asked for (1). |
