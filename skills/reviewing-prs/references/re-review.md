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

## A push dismissed an approval

When the delta is a clean rebase or exactly the agreed fixes:

1. Confirm with `git range-diff` that the earlier commits are unchanged.
2. Confirm that the PR's diff changed only by the agreed fixes.
3. Confirm that CI is green on the new head.
4. Offer the user re-approval.

Anything else in the delta gets a review of the delta.

## Depth

Run a light re-check instead of the full pass only when the user asks for one.
