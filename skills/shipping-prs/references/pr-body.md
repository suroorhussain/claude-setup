# Writing the PR description

## Before drafting

- Open the repository's PR template file (often `.github/pull_request_template.md`) and
  read it. Never trust recall of its sections. Build the body from those sections, also
  when the body is written from scratch on the command line.
- Keep every checklist item. Never trim one. Tick only what is true, and leave the rest
  unticked with a one-line reason.
- A box is ticked only when the thing it names was done. "Tests added" isn't ticked
  because an existing suite ran, and "tested locally" isn't ticked before the local run.
  When it isn't known whether a box is true, leave it unticked and say what is missing.
- With no template: a short list of what changed, then the evidence.

## Voice and scope

- First person, in the user's voice, as if the user wrote it. No assistant narration.
- Terse. Don't restate the ticket: it already says what is being built.
- The description is one line per change: what changed, then why. Not grouped prose.
- No links to plan or spec files. They aren't committed, so the link leads nowhere.
- No header that frames content as advice to the reviewer. If something is worth saying,
  state it as plain content.

The body covers this PR's diff and nothing else:

- **No approach that was considered and dropped.** State what the code does ("the length
  rule stays in the data layer"), not the deliberation ("I kept the rule in the data layer
  rather than duplicating it").
- **No local-environment detail.** A stale image, a rebuilt container and a workaround for
  one machine didn't change in the PR, so they don't belong in it.

What deserves a callout is what the reader couldn't have predicted from the ticket:

- A change to neighbouring code that the ticket's own gates required is the work. It needs
  no callout.
- Formatting churn in the files the change touched is stated as done. Never ask the
  reviewer whether to keep it.

## Evidence

- **An API change:** one runnable command for each endpoint added or changed, with its real
  output pasted beneath it (status line and body), captured against the service running
  locally. No screenshots, and no prose in place of the command.
- Never write output that wasn't captured. If a command hasn't been run, run it, or say
  that it wasn't run.
- Test numbers come from a run on the branch being pushed.
- After review fixes, a suite that CI runs on every push needn't be run again locally. Say
  in the body that the local numbers predate the fixes, and check the CI result.
- Never cite a CI check as evidence for a suite it doesn't run.

## Deviations and extras

- **A deviation** from the ticket's description, its acceptance criteria or its suggested
  implementation is called out in the body, and also added as a comment on the ticket. The
  ticket's description and criteria aren't rewritten, except in a major overhaul: they are
  the contract that was agreed, and rewriting them erases the fact that a deviation
  happened. Draft the comment and show it to the user before posting it.
- **An extra**, anything built that the ticket doesn't ask for, is called out in the body.
  A trivial extra that adds value is fine. A non-trivial one that the ticket doesn't need
  in order to work gets its own ticket.
- When the change lands in several PRs, say what is inconsistent until the rest land.
- When two tickets share the PR, say why.

## Review suggestions not taken

After the self-review, list each finding the user decided to skip, with its reason, at the
end of the body, under "Automated-review suggestions I didn't take, and why". Use the
template's notes section when it has one. This is the one exception to "no approach that
was considered and dropped".

A human reviewer may raise the same point. With the reason already there, the PR can merge
on the first pass. Without it, each repeat costs another review round, which across time
zones is a day or more.

## Keeping it current

- After review fixes, refresh the evidence that the fix changed, and remove a "not taken"
  item that the review overtook.
- Read the body back after every edit. The `using-github` skill has the command, and the
  fallback for an edit that changed nothing.
