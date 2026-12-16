# Stacked PRs

## Three things called a stack

| Kind | What it is | CI on a child PR | When the parent merges |
|---|---|---|---|
| Manual chain | The child PR's base is the parent's branch. GitHub knows nothing more. | Only if the workflow triggers for that base branch | The child is retargeted only when the parent's branch is deleted; after a squash it must be rebased by hand |
| GitHub Stack | The PRs are linked as a stack on GitHub. | Runs as if every PR targets the stack's base | GitHub rebases and retargets the remaining PRs |
| `gh stack` | An optional CLI extension that drives a GitHub Stack from the terminal. | Same as a GitHub Stack | Same as a GitHub Stack |

The default is a GitHub Stack. The extension is optional: use it when it is installed, and
never depend on it. When a stack needs a rebase and the extension is missing, offer the
install once (`gh extension install github/gh-stack`); if the user declines, use the
commands under "Without the extension".

## Which kind is this PR?

```sh
gh api "repos/{owner}/{repo}/stacks?pull_request=<n>" \
  --jq '.[] | {number, open, base: .base.ref, prs: [.pull_requests[].number]}'
```

- **A stack comes back:** the PR is in that GitHub Stack. `prs` runs from the bottom to
  the top, and `base` is the branch the whole stack targets.
- **Nothing comes back:** the PR is in no stack. If its base is another PR's branch, it is
  a manual chain.
- **404:** stacked PRs aren't enabled for the repository. Every chain there is manual.
  Say so.

GraphQL gives the same answer through `stack { number size baseRefName }` and
`stackEntry { position }` on the pull request.

Don't read the `stack` field on `repos/{owner}/{repo}/pulls/<n>`. It is documented, but it
came back `null` for stacked PRs when it was tested.

Whether the extension is installed: `gh extension list`.

## With the extension

`gh stack <command> --help` is the authority for flags. GitHub also ships an agent skill
for it (`gh skill install github/gh-stack`); when that skill is installed, follow it for
the commands.

Some commands open a prompt or a full-screen editor and then block. Never run them bare:

| Run | Never run | Why |
|---|---|---|
| `gh stack view --json` | `gh stack view` | Opens a full-screen view |
| `gh stack submit --auto` | `gh stack submit` | Asks for a title per PR. `--auto` creates drafts; add `--open` for ready PRs |
| `gh stack merge <pr or stack number> --yes` | `gh stack merge`, `gh pr merge` | Opens a wizard; `gh pr merge` can't merge a stack |
| `gh stack unstack`, then `gh stack init <branches>` | `gh stack modify` | Has no non-interactive form |

The commands used most:

- Adopt existing branches: `gh stack init --base <trunk> <bottom> … <top>`.
- Link existing PRs into a GitHub Stack: `gh stack link <pr> <pr> …`, bottom to top.
- Carry a fix on a lower branch to the branches above it: `gh stack rebase --upstack`, then
  `gh stack push`. The push is atomic, with a lease per branch.
- Fetch, rebase, push and refresh in one step: `gh stack sync`.
- With more than one remote, pass `--remote <name>` to `push`, `submit`, `sync`, `rebase`
  and `link`.

Branch on the exit code, never on the message text: 3 is a rebase conflict (resolve,
`git add`, then `gh stack rebase --continue`, or `--abort` to restore every branch), and 9
means stacked PRs aren't enabled for the repository.

## Without the extension

### Link existing PRs into a GitHub Stack

```sh
echo '{"pull_requests": [101, 102, 103]}' | \
  gh api --method POST "repos/{owner}/{repo}/stacks" --input -
```

The numbers run from the bottom to the top, and each PR's base must be the head of the PR
before it. Add PRs on top of an existing stack with
`repos/{owner}/{repo}/stacks/<stack number>/add` and the same body. GitHub's website also
offers to link PRs whose branches line up.

Read back with the command under "Which kind is this PR?".

### Rebase the whole stack in one command

Every branch of the stack must exist locally and match its remote first. Run the rebase
from the top branch, so that `--update-refs` moves the branches below it too:

```sh
git fetch origin
git switch <top branch>

# A lower branch got a fix, and the branches above need it:
git rebase --update-refs <fixed branch>

# The trunk moved:
git rebase --update-refs origin/<trunk>

# The parent was squash-merged or rewritten, so its old commits must be left behind:
git rebase --update-refs --onto <new base> <old parent tip>
```

When a lower branch got a fix and the trunk also moved, run the first command and then the
second. Never rebase the branches one at a time: each extra rebase needs an old base picked
by hand.

`--update-refs` skips a branch that is checked out in another worktree. Check the result
before pushing: `git log --oneline --decorate <trunk>..<top branch>` shows each branch
name on its own commit, in order.

Push every branch in one atomic push, with a lease per branch. Start with the branch check,
as on every push. After the rebase the checkout is on the top branch:

```sh
[ "$(git branch --show-current)" = "<top branch>" ] && git push --atomic origin \
  "--force-with-lease=<b1>:$(git rev-parse origin/<b1>)" <b1> \
  "--force-with-lease=<b2>:$(git rev-parse origin/<b2>)" <b2>
```

If one lease is stale, nothing moves. Then compare each `git rev-parse <b>` with
`git ls-remote origin <b>`.

This force-pushes every PR in the stack. It changes what the reviewers saw and can dismiss
the approvals on each of them, so the user approves it first.

### The "Rebase Stack" button

The button on the website rebases the stack on GitHub's servers and force-pushes every
branch. The commits it creates aren't signed, so don't suggest it where the repository
requires signed commits. Afterwards the local branches are behind: fetch, and for each
branch check that it holds nothing the remote lacks before resetting it to
`origin/<branch>`. Ask before the reset.

## Merging

Merging is the user's action. This is what happens when they do it.

**A GitHub Stack:**

- Merge, squash and rebase merges all work, whichever the repository allows.
- Merging a PR merges every unmerged PR below it in the same step. A PR in the middle can't
  merge alone.
- GitHub then rebases and retargets the PRs that remain. Never plan a retarget by hand, and
  fetch before the next local change.
- Every PR below the one being merged must also pass its checks and reviews, and the
  history between the branches must be linear.
- Auto-merge and bypassing branch rules aren't available for a stack.
- `gh pr merge` can't merge a stack. Use the website or `gh stack merge <n> --yes`.

**A manual chain:**

- With a merge commit, and the parent's branch deleted afterwards, GitHub retargets the
  child to the parent's base.
- After a squash or rebase merge, the child still holds the parent's old commits. Rebase it
  with `git rebase --onto origin/<trunk> <old parent tip> <child>`, push with a lease, and
  retarget it if GitHub didn't:
  `gh api -X PATCH "repos/{owner}/{repo}/pulls/<n>" -f base=<trunk>`.

A project's own merge rules come first. They are in the project's `CLAUDE.md`.

## Limits of a GitHub Stack

- Every branch is in the same repository. A stack can't cross forks.
- A stack is one line: each PR has one parent and at most one child.
- Closing a PR in the middle blocks every PR above it.
- A stack whose PRs have all merged can't be extended. New work starts a new stack.
