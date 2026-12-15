# Answering a review on the user's own PR

## 1. Read everything first

Feedback arrives in three places: review bodies, inline threads and conversation comments.
Fetch all three (the `using-github` skill has the commands) and list every item from each
in the plan shown to the user. A whole review can sit in one conversation comment.

## 2. Decide per thread

For each item, recommend one of two answers: apply it, or push back. Show the user the
list. The user decides.

### Before taking a suggestion

A reviewer's suggestion is checked before it is taken.

- Run a suggested code block as it is written before committing it. One that looks right
  can fail on the first line.
- Check that a suggested test fails without the fix. A test that passes either way proves
  nothing.
- Look for the root cause behind a literal ask. When the cause is deeper than the comment,
  fix the cause and say so in the reply.

### Pushing back

- Give the technical reason, with the evidence where there is some: the neighbouring code
  does the same, the gate doesn't cover this, the case can't happen and here is why.
- Offer a smaller alternative when one exists.
- Don't offer a follow-up ticket in the reply unless the user says to.

## 3. Make the fixes

- The round's fixes go in one new commit. Never amend or squash a commit the reviewer has
  read.
- The commit message states the change and the reason that lives in the code. No reviewer
  names and no "review feedback". Write it as if the change had been made unprompted.
- If the base branch moved, rebase onto it after the fix commit, and ask before the
  force-push (SKILL.md, section 7).
- A suite that CI runs on every push needn't be run again locally after the fixes. Check
  the CI result.

## 4. Reply and hand back

1. Draft a reply for each thread and show the drafts to the user. Post after approval.
2. Reply inside each thread, saying what changed, or why nothing did. Never answer the
   whole review in one summary comment.
3. Re-request the reviewer.
4. Update the PR body: refresh the evidence that the fix changed, and remove a "not taken"
   item that the review overtook.
5. If a rebase changed the user's own code, add a PR comment saying what changed and what
   to review again.
