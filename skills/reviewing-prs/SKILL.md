---
name: reviewing-prs
description: Use when asked to review, re-review or approve a pull request someone else wrote, to look at a PR again after its author pushed changes or replied, to review a design, assessment or test-results page someone else wrote, or when the user's own change needs a review shown in chat. Typical asks - "review PR #123", "re-review", "check the PR again", "can I approve it", "review the page".
---

# Reviewing PRs

## Overview

A review finds what a careful human reviewer on the team would ask for, proves every
finding before anyone sees it, and posts nothing until the user approves the drafts.

Readability is the first code quality: a person must be able to read the change and
understand it quickly. Simple beats complex, and necessary complexity sits behind a
well-named unit so the calling code stays easy to read. Maintainability follows from
readability; it is not the goal on its own.

## Pick the mode

| Situation | Read |
|---|---|
| First review of someone's PR | this file |
| A PR reviewed before: new pushes, replies, a dismissed approval | [references/re-review.md](references/re-review.md) |
| Several PRs in one session | [references/several-prs.md](references/several-prs.md) |
| The user's own change | [references/self-review.md](references/self-review.md) |
| A design, assessment or results page | [references/reviewing-documents.md](references/reviewing-documents.md) |

Every mode uses "What to look for", "Not findings" and "Prove every finding" below.

## 1. Gather before reading the code

- Read the repo's `REVIEW.md` and project `CLAUDE.md`, and every review outcome the
  project's memory records for this PR or its ticket. They are the review criteria. This
  skill overrides them only where it says so.
- Fetch all three comment kinds, every page of each: review bodies, inline threads and
  conversation comments. The `using-github` skill has the commands. Conversation comments
  can hold a whole test review, and reading only the other two misses it.
- Read the ticket (acceptance criteria, scope, out of scope) and the PR description,
  including the deviations and extras the author called out.
- Note what other reviewers already raised. Never duplicate it.
- If a fetch fails, stop and report the error. Never guess the PR's state.

## 2. Get the code

Read [references/checkout.md](references/checkout.md) before running any git command.

## 3. What to look for

Quote the diff lines that show each finding.

1. **Correctness.** Wrong results, unhandled errors, races between two operations on the
   same record, a status code checked without its body when that code can mean two
   things, data leaks. A truncated fragment of a secret in a log or error message is
   still a leak. For a new route that writes, try edge input against it: an empty value,
   an over-long one, and the same value in a different case. An unhandled error or a
   stored empty value is a finding even when the ticket says nothing about validation;
   which limit or rule to set is a question for the user. Before raising a failure
   scenario, trace the callers and state transitions and confirm the scenario can happen:
   a finding about an impossible case costs the author a round trip.
2. **Scope.** Every change traces to the ticket. A deviation or un-ticketed extra that the
   PR description doesn't call out is a finding. In the other direction, every acceptance
   criterion traces to the change, or to a ticket comment that says why it is left out. A
   criterion with neither is a finding.
3. **Duplication the PR introduces.** New code that repeats logic, branches, constants or
   a helper that already exists, in this PR or in a sibling module. Ask for one shared
   unit. A sibling with the same shape is the evidence of the duplication, never a reason
   to accept it. Team reviewers request changes for this even when the code is correct.
4. **Names and types.** A name says what the unit decides or does. A constant is scoped to
   its entity when similar constants exist. New code gives a field that holds a fixed set
   of values its precise type (a literal or enum type), whatever older siblings use.
5. **Tests, per behaviour.** List every behaviour the change adds: each branch, guard,
   error path, ordering rule, isolation rule, and each log line the ticket requires. For
   each, name the test that fails if that behaviour is removed. A behaviour without such
   a test is a gap. Check that assertions are exact: the exact exception type, the exact
   call made on an error path, the exact count and level of log lines that are part of
   the contract. A test that still passes with its guard deleted verifies nothing.
6. **Docstrings.** A multi-line docstring the PR adds or rewrites carries every section
   `REVIEW.md` requires, even when sibling files skip them ("discipline has to start
   somewhere"). Write the completed docstring in the comment. Leave one-line docstrings
   alone. Never ask for sections on a route handler's docstring: it is the endpoint's
   OpenAPI description. Never post a comment that asks to remove a docstring or a section
   of one; a draft full of removals was cut as too much. Docstrings and comments never
   refer to a design page or ticket; ask for the reason to be stated so it stands on its
   own. When the PR changes what a unit does, read the docstrings of its callers and the
   doc pages that describe it. A description the change makes false is a finding, even
   when the diff doesn't touch that file.
7. **Inline complexity.** Complex logic left inline where a well-named unit would keep the
   calling code readable.
8. **Length that hurts reading.** Raise a file's or a function's length when it makes the
   change hard to read: the unit mixes unrelated responsibilities, so a reader has to work
   through unrelated code to follow this change, or the change adds one more job to a unit
   that already does several. Name the reading problem and give the fix: which functions
   or blocks move to which new module or unit. The line count is never the finding on its
   own, because type hints and formatters spread code over more lines, so the number
   measures formatting as much as content.
9. **Required settings.** A new setting the service can't start without outside local
   development: remind the author to tell DevOps and the team, because the deploy needs
   it before the merge.
10. **Logging.** Check every log line the PR adds against the repo's written logging rules
    in `REVIEW.md` and the standards: one line per meaningful event, the level the rules
    set for that kind of event, and the context they require. A line that repeats what a
    caller or callee already logs for the same event is a finding, whatever siblings do.

## 4. Not findings

- **A line count on its own**, even when `REVIEW.md` says to flag size every time a PR
  touches a large file. Length is raised only as 3.8 describes: with the reading problem
  it causes and a concrete fix.
- **Changes a gate forced**, such as an extraction that clears a lint statement limit, or a
  literal a lint rule requires.
- **Formatting the CI doesn't check.**
- **An unwritten style the repo follows consistently**, such as how test docstrings open or
  how assertions are written. A convention question goes to the convention (`REVIEW.md`
  or the team), never to a feature PR. A rule written in `REVIEW.md` or the standards is
  enforced on new code. Duplicated logic is never a convention.
- **What the ticket asked for.** When the ticket's own text asks for the thing a written
  rule would flag, such as a log level or an error shape, the author did what was asked.
  This is the one case where a written rule isn't enforced on new code. Don't post it on
  the PR. Put it in the list for the user, so the ticket or the rule can change.
- **Pre-existing problems** the PR only touches, and repo-wide questions.
- **Cosmetic findings in test code.** A test gap that leaves a behaviour unverified is a
  finding (3.5).
- **A finding the user silenced**: exactly that finding, at the scope the user named.
  Other findings of the same kind are still raised; the user silences each one by name.
- **Settled items**: anything a recorded review outcome settled for this PR or for earlier
  PRs on the same code, accepted risks included.

Findings outside the PR's scope that the user should know about (ticket scope, a ticket or
a convention that contradicts a written rule, errors in the PR description, product
questions, gaps beyond the ticket, follow-up questions) go in a chat-only list for the
user. They never go on the PR.

## 5. Prove every finding

Nothing untested is posted.

- **A code change you ask for:** apply it in the review's checkout or scratch clone, run the
  gates the CI runs (lint, types, tests), then revert it. Cite the results in the comment.
  Try it on malformed and empty input as well as the normal case, and check what it makes
  the file import: a new home for a constant or helper must not make an inner layer
  import an outer one.
- **A claim about behaviour:** trace the code and back it with data or a probe.
- **A suggestion block:** run the exact block text as it would be committed.
- **A test you suggest:** show that it fails without the fix.
- **Acceptance checks:** when the PR's evidence fakes the failure (stubs, mocks, screenshots
  of a stubbed state), run the check live if a local stack allows it. Report every check
  that neither the author nor you ran.
- **CI evidence:** CI results count as evidence for what CI runs. Anything CI skips, such as
  integration tests, runs locally or is reported as not run.
- **A step you can't run** (credentials, environment): say exactly what didn't run, and cite
  only what did.

## 6. Draft

Read [references/comment-style.md](references/comment-style.md). A required change carries no
label: its first line says what to do. An optional one starts with "Good to have, not
blocking". When one bigger change makes several
smaller findings moot, such as a built-in feature replacing custom code, draft only that
comment and list the others as dropped.

## 7. Hand the review to the user

The review handed back is, in this order:

1. **Verdict:** approve, comment (changes wanted), or not approvable yet (conflicts with its
   base, or CI red because of the PR).
2. **Acceptance criteria:** each criterion, where it is met, and the test that covers it.
3. **Behaviour-to-test table** from 3.5, gaps marked.
4. **Drafted comments**, ready to post: file and line inside the diff, then the text.
5. **Dropped candidates**, one line each with the reason.
6. **Out-of-scope list** for the user only.
7. **Not run:** what wasn't verified, and why.

Post nothing until the user approves the drafts.

## 8. Post, after approval

- Fetch the PR head and all comments again. If the head moved or another reviewer raised
  the same point, update the drafts and show them again.
- Check that every anchor falls inside the diff.
- Post one review. APPROVE when every comment is good to have: a certain but non-blocking
  fix doesn't hold back approval. COMMENT when any comment is a required change, and
  approve at the re-review. Don't approve a PR that conflicts with its base; ask for the
  rebase and re-review. Leave the body empty, except for a PR-level ask with no code line
  to anchor to, such as "rebase onto the main branch to clear the red CI job". Post single
  inline comments instead of a review only when the user asks for that on this PR.
- An outcome the user confirms for the author, such as an un-ticketed behaviour accepted,
  a question answered, or a pointer to a follow-up ticket, goes as one top-level PR
  comment, never inside a review thread. Draft it and show it first, like any comment.
- Record the outcome in the project's memory: what was posted, settled, dropped and held
  back, so a re-review doesn't raise it again.
- Offer to delete the review's scratch clone.

## Red flags

| Thought | Reality |
|---|---|
| "It matches the sibling, so it's consistent." | A copy of a sibling's logic is duplication this PR adds. Raise it (3.3). |
| "The sibling uses `str`, so `str` is fine." | New code takes the precise type (3.4). |
| "The sibling does it too." | A rule written in `REVIEW.md` or the standards applies to new code, whatever siblings do. Check the new code against the rule (4). |
| "The file is over the size limit, so flag it." | Raise length only with the reading problem it causes and a concrete fix (3.8). |
| "The file is long, but that's a repo-wide question." | When this change is harder to read because of the unit it lands in, raise it, with the fix (3.8). |
| "Every acceptance criterion has a test." | Coverage is per behaviour. Build the table (3.5). |
| "It works, so the readability point is optional." | Readability findings are regular findings. The user decides what becomes optional. |
| "No bugs, so approve." | Check duplication, names, types and test precision first. Reviewers request changes for these. |
| "Probably fine; I can't verify it." | An unverified finding isn't posted. Report what didn't run. |
| "The review guide forbids it, so post it." | When the ticket asked for it, the author did what was asked. Tell the user instead (4). |
| "The fixes are in, and I found a few more quality points." | Leftover quality findings on a working PR go to the user as a list, never into a second round (re-review). |
