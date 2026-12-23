# Writing review comments

## Shape

- Inline, anchored to a line in the diff, all in one review.
- The first line is an instruction to the author: it starts with the change to make, even
  when the comment is about a problem. What goes wrong comes after it, in the context.
  Replacement text, if any, follows straight after the first line.
- Long replacement text, such as a tested diff or several completed docstrings, goes in a
  collapsed `<details>` block with a `<summary>` line that names it, so the context below
  stays in view. Leave a blank line after the `<summary>` line, or the code fence inside
  doesn't render.
- Several docstring completions on one PR can go in one comment: anchor it to the first,
  and give each completed docstring its own `<details>` block named after its function.
- Then the context: walk what actually happens, with short snippets (the function, the
  schema field, the exact payload or output that results), so the author can either make
  the change without further discussion or challenge the logic. Plain one-liners caused
  back-and-forth.
- No severity tags, no emoji, no praise.
- An optional comment says "Good to have, not blocking" in its first line. A weak finding
  is dropped instead of posted as optional.

## Leave no room for interpretation

An ambiguous comment spins into a review-and-rewrite loop.

- **Restructuring:** spell out every change, file by file, with the target code. Apply it in
  the review's checkout or scratch clone first, then revert it, so the comment can cite
  passing lint, type checks and tests.
- **Removal:** quote the exact text to remove.
- **Rewording:** give the exact replacement.
- **Missing docstring or section:** write it.
- Use a GitHub ` ```suggestion ` block when one anchored range covers the whole change, and
  run the block as it would be committed before posting it.
- When a change depends on another comment being taken, give both versions and say which
  applies when.

## Placement

- When the comment's subject file isn't in the diff, anchor it to the nearest line in the
  diff and name the target file in the body.
- A PR-level ask with no code line to anchor to goes in the review body.

## Count and register

- There is no cap on the number of comments. Cut a finding only because it is weak or out
  of scope, never to reach a number.
- Read recent review comments in the repo before drafting, to match the house register.
