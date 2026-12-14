# Reviewing the user's own change

Use this when the change is the user's own: right after its PR is opened, or before, when
the user asks. The review is shown in chat and never posted: the user wants it in the
conversation, not on the PR.

- Run it in a subagent with `model: sonnet`, so the review doesn't inherit the reasoning
  that wrote the code. Never skip it to save usage.
- The subagent applies SKILL.md sections 1 to 5 and returns the review in the order of
  section 7.
- Show the full review in chat. Never run `gh pr comment`, `gh pr review`, or any other
  command that writes to the PR.
- The user decides which findings to apply and which to skip. The skipped ones, each with
  its reason, go at the end of the PR description; the workflow for shipping the PR does
  that.
