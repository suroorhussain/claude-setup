# A second remote in another organisation

Some repositories have two remotes: the team's own, and one that belongs to another
organisation (a client's, or an upstream). A bare `git push` there can send branches to the
wrong organisation, so nothing is left to defaults.

## Pushing and branching

- Name the remote and the branch on every push. Never run a bare `git push`, and never
  push with `-u` towards the other organisation's remote.
- Create branches without tracking, so that no branch has that remote as its upstream:
  `git switch -c <branch> --no-track <remote>/<base>`.
- Fetch the remote again before cutting a branch from it or pushing to it, and check that
  the base is fresh: `git fetch <remote>`, then
  `git log -1 --format='%h %cd' <remote>/<base>`. A branch cut from a stale ref carries old
  code into the PR.
- Read back after a push: `git ls-remote <remote> <branch>` against `git rev-parse <branch>`.

## `gh` with two remotes

`gh` works against one default repository, and `{owner}/{repo}` in a `gh api` path resolves
to it. See which one with `gh repo set-default --view`. When the command is meant for the
other repository, pass `-R <owner>/<repo>`, or write the owner and the repository out in
the API path.

With the `gh stack` extension, pass `--remote <name>` to every command that fetches or
pushes.

## Carrying a change from one remote to the other

- `git cherry-pick -m 1 -x <merge commit>` picks a merged PR as one commit. It takes the
  merge commit's message ("Merge pull request …"), so amend the message to describe the
  change. `-x` records the source commit.
- `git replay --onto <new base> <old base>..<branch>` rebases a branch that isn't checked
  out. It is experimental, and whether it updates the branch or prints the update commands
  depends on the git version: read `git replay -h` (`--ref-action`) before relying on it.
