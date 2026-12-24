---
name: implementing-changes
description: Use when the user asks to implement, build or start a ticket or a code change - planning it, creating its branch, writing it, verifying it, or getting it ready to commit. Also for a rename, a change to a route's contract, or a dependency bump. Typical asks - "pick up this ticket", "implement this", "start on the ticket", "plan this ticket", "rename X to Y", "bump the library", "run the checks", "is this ready for a PR".
---

# Implementing changes

## Overview

This skill takes a ticket from "pick this up" to a change that is ready to commit. It says
which checks to make and when. The `shipping-prs` skill takes over at the first commit.

Three things hold throughout:

- **The ticket is checked against the code before anything is planned.** A ticket is a
  set of claims written at some earlier date.
- **The diff holds what the ticket needs and nothing else.** The user has to read and own
  every line of it.
- **Every planned verification step runs.** Done is never reported with a step skipped.

## Pick the reference

| Situation | Read |
|---|---|
| The change is written and about to be handed over | [references/pre-pr-check.md](references/pre-pr-check.md) |

## 1. Check the ticket against the code

Do this before planning, on the current base branch.

- Treat every statement in the ticket as a claim to verify: file paths, function and field
  names, "no change needed here", and how the code behaves today.
- In the plan, list each claim that differs from the code, with what the code really does
  and how you propose to handle it. Wait for the user's answer on each.
- Check that the change doesn't undo later work: look at what merged into the files it
  touches since the ticket was written.
- **Names.** When the ticket's name for a concept differs from the name the code already
  uses upstream, raise it before building. Building to the ticket's text costs a rename
  across services later.
- **Stored values.** Before proposing to rename a stored value, such as a status, read the
  migrations. A value already in a migration that ran on a deployed database stays as it
  is.

## 2. Plan the fallout of a rename or a contract change

- Before renaming or moving a module or a symbol, search the whole repo for its importers
  by name. A rename can pass its own project's gates and break another package.
- Before changing a route's contract, such as a new required parameter or a renamed field,
  search for every caller, tests and other services included. Put the fallout in the plan
  before the change.
- A change to a test helper that touches many call sites is asked about first.

## 3. Plan the tests

- End-to-end tests enter at the outermost edge, and assert the outcome the change is
  about through that edge too: in the edge's response, or read back through the edge,
  such as a list or a detail route.
- A test calls an inner service directly only for one of these: a route that nothing
  else calls; data the test's user can't create through the edge, such as another
  user's rows; or a check that nothing was saved, which the edge can't show. Comparing
  the edge's answer with an inner service's answer is none of these.
- An inner route that the main flow already exercises doesn't get its own end-to-end test.
- In the plan, list each direct inner call with the exception it falls under.

## 4. The branch

- Name a new branch the way the tracker's "create branch" names it: the ticket key, then
  the ticket summary as a slug, with no `feature/` prefix. A naming convention the project
  has written down applies instead.
- Never rename a branch that already exists.
- Branch from another PR's branch only when the work needs that PR's code, or its tests
  need something that PR adds. Otherwise branch from the base branch.
- Confirm the base with the user before the first commit.
- **Start the ticket in the tracker, where its workflow has that step.** When the ticket
  isn't assigned to the user, or its tracker has an in-progress status the ticket isn't
  in yet, the plan lists the tracker writes that close the gap: assign it to the user
  (naming who holds it now, if anyone), and move it to that status. They run once the
  plan is approved, before the first code edit. Skip a write that is already true, a
  tracker with no such status, or a project whose own instructions say otherwise. The
  `using-atlassian` skill has the assignee format; read both fields back.

## 5. Building

- **Follow the agreed newer pattern.** Where the codebase holds an old and a new way of
  doing the same thing, new code follows the newer one, never the legacy neighbour in the
  same file. The ticket's contract outranks neighbouring code.
- **Leave alone what the change doesn't need.** Untouched blocks stay byte-identical to
  the base, even where a formatter would rewrite them. The change does need the calls
  that put its new code to use, and fixes to names and docstrings it made wrong.
- **Keep to the ticket's design.** When the work looks better placed elsewhere, such as
  in another service, ask; don't plan or propose the move as part of the change.
- **Drop scope that isn't the ticket's job**, even when the ticket's text lists it, and
  say that you dropped it.
- **Tests outside the ticket's scope aren't rewritten** to follow a new rule. Change the
  in-scope tests when the change needs it. Ask before deleting or moving a test.

## 6. Dependency bumps

- Read the changelog between the two versions for behaviour changes on the paths the
  project uses.
- Check each environment's configuration against those changes before the bump is
  promoted to it.
- A scanner's "fix version" isn't automatically the right floor. Read what else changed
  in that version.

## 7. Verifying

- **Unit suites run freely. Nothing else runs until you know what it writes to.** Before
  the first run of an integration suite or a live check, read its setup and find the
  database path it uses by default. Looking after the run is too late: the user's local
  data is already gone.
- When that path is the database the local stack serves, or the run tears the stack
  down, say so first, and point the run at an isolated database or a copy of the data.
  Having no isolated database yet is an obstacle to clear, never a reason to skip the
  run. Restore the stack afterwards.
- Run every verification step the plan lists: unit tests, integration tests, and the live
  check against the running service.
- An obstacle, such as a stopped container, is something to clear. It is never a reason to
  skip. "Mostly covered by other tests" doesn't justify a skip either.
- If a step truly can't run, say exactly why and ask. Never report done with it skipped.
- **After a rename or a move**, run the gates of the dependents found in step 2, not only
  the owning project's.
- **After a live check on a shared environment**, report what the check didn't cover and
  what test data it left behind.

## 8. Found outside the scope

- A problem found outside the ticket's scope is offered to the user as a follow-up. It is
  never fixed in this PR, and no ticket is written for it unless the user asks.
- When the user says so, it goes to whoever reported the ticket as a message. Draft the
  message and show it first.
- A follow-up the user declined isn't offered again unless something changes.

## 9. Before handing over

1. Read the whole of our own diff and simplify it: a shared helper in place of repeated
   blocks, no constant with a single use, nothing a reader new to this code can't follow.
2. Revert churn on lines the base already had: leftovers from a spike, reformatting,
   rewording.
3. Run the list in [references/pre-pr-check.md](references/pre-pr-check.md) and fix what
   it finds.

## 10. Handing over

Say what the reader could not have predicted from the ticket, and nothing else.

- A change to neighbouring code that the ticket's own gates require is the work. It needs
  no callout.
- Formatting churn in files the change touched is stated as done, never asked as a
  question.
- Every verification step is listed with its result, and every step that didn't run with
  the reason.

Then the `shipping-prs` skill takes the change from the first commit. Its self-review runs
right after the PR opens.

## Red flags

| Thought | Reality |
|---|---|
| "The ticket says this part needs no change." | That is a claim. Check it against the code (1). |
| "The ticket calls it X, so I'll build X." | The code already has a name upstream. Raise the difference first (1). |
| "The project's own tests pass after the rename." | Other packages import it. Search the repo and run their gates (2, 7). |
| "The function next to it does it this way." | The neighbour may be the legacy way. Follow the agreed one (5). |
| "The formatter tidied the rest of the file." | Untouched blocks stay byte-identical to the base (5). |
| "The container is down, and the integration tests cover it anyway." | Bring it up and run the step (7). |
| "I'll run all the test commands in the README." | One of them may drop the database the user's stack is serving. Read its setup first (7). |
| "I found a bug next door, so I'll fix it while I'm here." | Offer it as a follow-up. It doesn't go in this PR (8). |
| "I'll mention the extracted helper, to be safe." | A gate required it. It is the work, so no callout (10). |
