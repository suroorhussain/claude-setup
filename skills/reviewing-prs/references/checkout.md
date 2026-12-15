# Getting the PR's code

## Default: check out the PR branch

Check out the PR's head branch in the user's repo. Run `git status` first: local edits to
tracked config files carry across a checkout, but anything else needs the user's word
before switching. Read files with the normal tools. At the end, say which branch the user
is left on.

Never create a worktree, and never read the PR's files off a remote ref with `git show` or
`git ls-tree`. The user rejected both: a checkout gives the surrounding code and the normal
tools, and reading refs file by file misses context.

## Scratch clone

Use a full clone in the session scratchpad instead of the user's checkout when the user is
in the middle of other work, says not to switch branches, or another review is already
using the checkout:

1. `git clone <local repo path> "$C"`, then set its `origin` to the remote URL, fetch, and
   check out the PR branch. A full clone, never a worktree.
2. Install the project's dependencies inside the clone before running its gates.

### Safety rules for the clone

A scratchpad can vanish between sessions. Once, a vanished scratchpad let a chained
`cd "$SP" && …; git stash; git checkout …` run in the user's own repo: it stashed the
user's work and switched their branch.

- Every git command meant for the clone targets it explicitly: `git -C "$C" …`. Never `cd`
  into the clone and chain git commands after it.
- Destructive verbs (`stash`, `checkout`, `reset`, `clean`, `branch -D`) only ever run as
  `git -C "$C" …`, after a check that `"$C/.git"` exists. If the clone is missing, clone it
  again; never fall through.
- Put `|| exit 1` after each step that matters. `set -e` doesn't stop every failure: it
  kept going after a failed `git fetch` and inside `docker run … sh -c`.

### Space

- Before cloning, check free space on the scratchpad's filesystem and list review clones
  left by earlier sessions (`find <scratch root> -maxdepth 5 -name .git`). A clone with its
  installed dependencies takes up to about a gigabyte. Ask before deleting old clones.
- On a tmpfs, a clone uses RAM, not disk, and can starve the machine.
- At the end of the review, offer to delete this review's clone.

## Which commits to review

- When the PR shares commits with another PR (stacked, or branched from it), review only
  this PR's own range, `<shared commit>..<head>`, and say so.
- A PR whose base is not the repo's main branch may get no CI run; that depends on how
  the PRs are stacked. Check whether CI ran on this head. If it didn't, run the gates in
  the clone and say that CI didn't run.
