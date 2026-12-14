# Reviewing several PRs in one session

Run each review in its own subagent with `model: sonnet`. Only the review comes back to the
main conversation, which keeps its context and usage small.

- **Order:** run the subagents one after another when they use the user's checkout, because
  they share its working tree. Run them in parallel when each review is diff-only or has
  its own scratch clone.
- **Each brief names:** this skill (the subagent reads SKILL.md and the reference for its
  mode), the repo and PR number, the ticket, and the project memory files to read. It tells
  the subagent to switch back to the original branch, to leave local edits untouched, and
  to post nothing.
- **Each subagent returns** the review in the order SKILL.md section 7 sets.
- **Then, in the main conversation:** check that every drafted anchor falls inside its PR's
  diff, show all the drafts, and wait for the user's approval before posting anything.
