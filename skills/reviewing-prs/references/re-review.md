# Re-reviewing a PR

Use this for a PR that was reviewed before: the author pushed changes, replied to threads,
or a push dismissed an approval. The lens, "Not findings" and "Prove every finding" in
SKILL.md still apply.

## Gather

- Read the recorded outcome of the earlier review: what was posted, settled, dropped and
  held back. Never raise a settled item again, in this PR or in a later PR on the same code.
  An accepted risk counts as settled.
- Fetch all three comment kinds again, and list every item from each, including new
  conversation comments.

## Scope

Review the delta since the last reviewed head, plus every open thread. After a rebase,
use `git range-diff <old base>..<old head> <new base>..<new head>` to separate the author's
changes from the rebase.

## Check each thread

- Compare the applied code with the drafted comment. A variation on the draft is fine when
  it is correct; verify it like any other change.
- Check the code, not the thread state. Authors sometimes resolve threads without
  replying, or reply without changing the code.
- A new regression test must fail on the code before the fix. Check it.
- Run the gates on the new head before approving. CI results count for what CI runs.

## New findings on a re-review

A bug is raised like any finding, whether it is in the delta or the first review missed
it. A quality finding that is not a bug, whether the first review missed it or the fixes
introduced it, doesn't open a second round on a PR that now works and has the changes it
was asked for. Put it in a list for the user, with file and line, for a later refactor
ticket. The user decides whether any of them is worth posting. Record the list with the
outcome, so it doesn't have to be found again.

## A push dismissed an approval

When the delta is a clean rebase or exactly the agreed fixes:

1. Confirm with `git range-diff` that the earlier commits are unchanged.
2. Confirm that the PR's diff changed only by the agreed fixes.
3. Confirm that CI is green on the new head.
4. Offer the user re-approval.

Anything else in the delta gets a review of the delta.

A rebase of a whole stack dismisses the approvals on every PR in it at once. Run the
three checks for each PR against its own base, and offer the re-approvals together.

## Depth

Run a light re-check instead of the full pass only when the user asks for one.
