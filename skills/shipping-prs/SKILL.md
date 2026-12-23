---
name: shipping-prs
description: Use when the user's own change is ready to leave the working tree - committing it, pushing it, opening its pull request, writing or updating the PR description, answering review comments on it, bringing its branch up to date, deciding whether to stack it on another PR, or confirming that it merged and deployed. Typical asks - "commit this", "raise the PR", "open a PR", "update the PR description", "address the review comments", "rebase onto main", "should we stack these", "is it deployed".
---

# Shipping PRs

## Overview

This skill takes the user's own change from the first commit to a merged PR that is running
where it should. It says what to do and in what order. The commands are in the
`using-github` skill.

Three things hold throughout:

- **The user approves what other people will see before it happens**: a push, a PR, a
  comment, a force-push. An approval covers what was shown, never the next thing.
- **The PR tells the reviewer what the diff can't**, and nothing else.
- **What a reviewer has already read is never rewritten.**

## Pick the reference

| Situation | Read |
|---|---|
| Writing or updating the PR description | [references/pr-body.md](references/pr-body.md) |
| Reviewers commented or requested changes | [references/answering-a-review.md](references/answering-a-review.md) |

## 1. Committing

- **Before the first commit of a change**, run section 9 of `implementing-changes` ("Before
  handing over") if it hasn't run in this session.
- **Check the branch in the same command** as every commit, push and PR creation:
  `[ "$(git branch --show-current)" = "<branch>" ] && git commit …`. Printing the branch
  isn't a check. The user may have switched branches in the same checkout while the session
  waited. If the branch differs, stop and tell the user; switch only when they say so.
- Verification counts only if it ran on the branch being pushed.
- **Stage by explicit path.** Never `git add -A` or `git add .`. Planning files (a plan, a
  spec, a design draft) and the user's local config edits are never committed, even when
  another skill's workflow says to commit one.
- **Commits follow the structure of the change**: one per service, inner layer first, or
  one per ticket. Sibling tickets of the same shape may share a PR, one commit each.
- A fix the gates require in a file the change touches, such as formatter drift that would
  turn CI red, is kept, in its own commit, and stated plainly.
- A review fix, or a fix nobody ticketed, is its own commit.
- **The message states what changed and the reason that lives in the code**: the old name
  was ambiguous, the constant was duplicated. No reviewer names, no "review feedback on
  PR N", no reasoning that only made sense in the conversation. Write it as if the change
  had been made unprompted.

### What ships together

- A change that breaks a consumer ships with the consumer's change in the same PR, so the
  base branch stays green. Two tickets share a PR only for that reason, and each ticket
  gets a comment saying so.
- Coupled changes aren't split into separate PRs or commits to make the review easier. A
  split needs a reason and a plan for the state in between.
- When a change does land in several PRs, each PR says what is inconsistent until the rest
  land. Otherwise a reviewer finds the interim state and reports it as a bug.

## 2. Before opening the PR

- **Know what CI really runs.** A job can pass while running nothing: a target no project
  defines, a marker filter, an excluded project. Never cite a green check as evidence for a
  suite it doesn't run. Run that suite locally, and report failures that are already on the
  base branch as such.
- **A PR that adds a database migration:** check against the latest base that the migration
  history still has a single head. When the fix is known, push it at once. Reviewers merge
  on approval, and a fix that sits unpushed gets overtaken.
- **A PR that makes a service need something new outside a local run** (a required setting,
  a permission, a resource): when the PR opens, not at merge, tell whoever owns the
  deployment configuration the name and the value for each environment, and tell the team
  that the next release fails without it. Check that every environment gets it, not only
  the first one. Draft both messages for the user, and write the step into the ticket.
- **Pages that describe the current implementation** are updated in the same PR as the
  change. For a page stamped "checked at commit X", diff every file the page cites since
  that commit before moving the stamp. Put the page update on the PR's checklist: left to
  memory, it gets missed.

## 3. Whether to stack

- Stack a PR on another only when it needs the parent's code, or its tests need something
  the parent adds. Otherwise it targets the base branch.
- "Stack" means the child PR's base is the parent PR's branch, so each PR shows only its
  own commits. Never build a branch that merges the parents in while the PR still targets
  the base branch.
- "Should we stack these?" is a question. Answer it with a recommendation and wait.
- Whether a child PR gets CI depends on how the PRs are linked. Check before writing "CI
  runs after the retarget" in a PR body or a plan. `using-github` has the check.

## 4. Opening the PR

1. Read [references/pr-body.md](references/pr-body.md) and draft the body.
2. Show the user the draft, and open the PR after they approve it.
3. Pass the head and the base branch explicitly, and read the PR back after creating it.
4. **Move the ticket to review, where its workflow has that step.** When the ticket's
   tracker has an in-review status, say with the PR draft in step 2 that the ticket moves
   there once the PR opens, so one yes covers both. Skip it for a draft PR, for a PR that
   covers only part of the ticket (move it when the last one opens), and for a tracker
   with no such status. Change the assignee only where the project's own instructions say
   who holds a ticket in review. Read the status back.

## 5. Self-review, right after opening

- Run the self-review from the `reviewing-prs` skill (its `references/self-review.md`): a
  subagent on Sonnet, the whole review shown in chat, nothing posted to the PR.
- Run it now, even when you have already found problems yourself. Don't put it off until
  after the fixes. Show its findings and yours as one list.
- Never skip it to save usage. If it can't run, say so.
- The user decides which findings to apply, yours and the self-review's. Say so when you show
  the findings, and say that the ones not taken go at the end of the PR body, each with its
  reason (see the body reference). Add them there once the user has decided.

## 6. When reviewers respond

Read [references/answering-a-review.md](references/answering-a-review.md) before replying or
changing anything.

## 7. Keeping the branch up to date

- Bring a PR branch up to date by rebasing it onto the base. Never merge the base in. The
  PR's history stays its own commits on top of the base.
- Each rewritten commit passes its tests. A conflict fix goes into the commit that
  introduced the clash.
- Commits a reviewer has read are never amended or squashed. A review fix is a new commit,
  and a rebase onto a moved base comes after it.
- A rebase needs a force-push. Ask first, every time, and push with a lease on the old
  head.
- If resolving the rebase changed behaviour, add a PR comment saying what to review again.
- **In a stack**, a fix on a parent reaches its children by rebasing the stack, never by
  merging the parent into the child. That force-pushes every PR in the stack and can
  dismiss the approvals on each, so say so when asking. After a rebase done on the host's
  side, sync the local branches before the next commit.

## 8. After the merge

Merged isn't deployed. Before saying a fix is running in an environment, check the deploy
jobs' conclusions or the service's start time.

## Red flags

| Thought | Reality |
|---|---|
| "I printed the branch and it was the right one." | Printing isn't a check. Guard in the same command (1). |
| "`git add -A` is quicker." | It commits plan files and local config. Stage by path (1). |
| "The other skill's flow says to commit the design doc." | Write the file and skip the commit (1). |
| "Splitting this makes the review easier." | Coupled changes ship together. A split needs a reason and a plan for the gap (1). |
| "CI is green, so the integration suite passed." | Only if CI runs that suite. Find out (2). |
| "The next ticket follows this one, so stack it." | Stack only when it needs the parent's code (3). |
| "Usage is low, so skip the self-review." | Never skip it (5). |
| "I'll amend the fix into the commit it belongs to." | Reviewed commits are never rewritten. The fix is a new commit (7). |
| "The base moved, so merge it in." | Rebase, and ask before the force-push (7). |
| "They approved the PR, so the force-push is covered." | An approval covers what was shown. Ask again (7). |
| "It merged, so it's live." | Check the deploy jobs or the start time (8). |
