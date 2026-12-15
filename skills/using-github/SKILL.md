---
name: using-github
description: Use when running `gh` or `git` against GitHub - creating or editing a pull request, reading a PR's comments or checks, replying on a PR, pushing or force-pushing a branch, checking, linking, rebasing or merging stacked PRs (with or without the `gh stack` extension), reading a repository without cloning it, or finding out what a GitHub Actions run really did. Typical asks - "open the PR", "update the PR description", "is this PR in a stack", "rebase the stack", "did CI run", "what did the reviewers say".
---

# Using GitHub

## Overview

This skill holds the commands and the pitfalls for GitHub: how to do a thing, and how to
know it happened. It doesn't decide when to open, stack, force-push or merge a PR. A push,
a comment, an edit and a merge are all seen by other people, so the user approves each one
first.

Two habits prevent most of the failures below:

- **Read back after every write.** Several commands report success when nothing changed.
- **Check, never assume**: which branch a PR targets, whether it is in a stack, whether CI
  ran.

If a `gh` call fails, stop and report the error. Never guess the state of a PR or a run.

## Pick the reference

| Situation | Read |
|---|---|
| Stacked PRs: checking, linking, rebasing, merging | [references/stacks.md](references/stacks.md) |
| The repo has a second remote in another organisation | [references/second-remote.md](references/second-remote.md) |

## 1. The shell

Find out which shell runs the commands (`echo $0`) before writing a loop or a refspec. In
zsh:

- An unquoted variable stays one word, so `for b in $LIST` runs once. Write the list
  literally, or run the loop under `bash -c`.
- A colon after a variable starts a modifier: `"$A:refs/heads/x"` applies `:r` to `$A` and
  mangles the refspec. Brace the name: `"${A}:refs/heads/x"`.
- `?` and `*` in an unquoted URL are globs. Quote any API path that has a query string.

In any shell, never pipe `git push` into `grep`, `tail` or `head`. The pipeline returns the
last command's status, so a rejected push looks like a success. Let the push print, or send
its output to a file and test its exit status.

## 2. Pushing

- Name the remote and the branch on every push: `git push origin <branch>`.
- A force push carries a lease with the expected hash: `--force-with-lease=<branch>:<hash>`.
  Take the hash from `git rev-parse origin/<branch>` after a fetch. Never type a hash or
  splice one together by hand.
- A rejected lease means the remote moved. Fetch and look at what changed. Never retry
  without the lease.
- If a push is accepted but the PR doesn't show the commits, or CI doesn't start, check
  GitHub's status page before pushing again.

## 3. Creating and editing a PR

- Always pass the head and the base: `gh pr create --head <branch> --base <base>`. Without
  `--head`, `gh` takes the current branch, which may not be the one meant.
- Write the body to a file and pass `--body-file <file>`.
- `gh pr edit` can fail with a GraphQL error about classic projects (`projectCards`) and
  leave the PR unchanged. When it does, write over REST:

  ```sh
  gh api -X PATCH "repos/{owner}/{repo}/pulls/<n>" -F body=@body.md   # the body, from a file
  gh api -X PATCH "repos/{owner}/{repo}/pulls/<n>" -f base=<branch>   # the base branch
  ```

- Read back after every create or edit:
  `gh pr view <n> --json title,body,baseRefName,headRefName,isDraft`.

`gh api` fills in `{owner}` and `{repo}` from the current repository.

## 4. Reading a PR

Feedback on a PR arrives in three places. Fetch all three before acting on a PR, and list
every item from each:

```sh
gh api --paginate "repos/{owner}/{repo}/pulls/<n>/reviews"     # review bodies
gh api --paginate "repos/{owner}/{repo}/pulls/<n>/comments"    # inline threads
gh api --paginate "repos/{owner}/{repo}/issues/<n>/comments"   # conversation comments
```

A whole review can sit in one conversation comment, and reading only the other two misses
it.

- Whether an inline thread is resolved is only in GraphQL (`reviewThreads { isResolved }`
  on the pull request).
- Reply inside a thread, not in a new comment:
  `gh api "repos/{owner}/{repo}/pulls/<n>/comments/<comment id>/replies" -f body=<text>`.
- A top-level comment: `gh pr comment <n> --body-file <file>`.
- Re-request a reviewer: `gh pr edit <n> --add-reviewer <login>`, then read back with
  `gh pr view <n> --json reviewRequests`.
- Checks: `gh pr checks <n>`. "No checks reported" is a result to report, not a pass.

## 5. What CI really did

A green run doesn't prove that a job ran.

- A job is skipped when a job it `needs` was skipped or failed, unless its `if` uses a
  status function such as `always()`. A skipped job counts as a success, so a deploy run
  can be green and build nothing.
- List the jobs and look for `skipped`:
  `gh run view <run id> --json jobs --jq '.jobs[] | "\(.conclusion)\t\(.name)"'`.
- A workflow that triggers on `pull_request` with a `branches` filter runs only for PRs
  whose base matches. A PR based on another PR's branch then gets no CI at all, unless the
  two are linked as a GitHub Stack (see the reference).

Check the job conclusions before saying that a change was tested or deployed.

## 6. Reading a repository without cloning it

```sh
gh api "repos/<owner>/<repo>/contents/<path>?ref=<branch>" -H 'Accept: application/vnd.github.raw'
gh api "repos/<owner>/<repo>/git/trees/<branch>?recursive=1" --jq '.tree[].path'
gh api -X GET search/code -f q='<term> repo:<owner>/<repo>'
```

Pass `-X GET` with the search: any `-f` field switches `gh api` to POST.

In an organisation behind single sign-on where SSH isn't authorised, clone over HTTPS with
`gh` as the credential helper (`gh auth setup-git`, then
`git clone https://github.com/<owner>/<repo>.git`). An expired sign-on needs the user at the
browser. Stop and say so.

## 7. Stacks, in short

"Stack" names three different things:

- a **manual chain**: the child PR's base is the parent's branch, and GitHub knows nothing
  more;
- a **GitHub Stack**: the PRs are linked as a stack on GitHub, which then runs CI on every
  PR, retargets and rebases the rest when one merges;
- **`gh stack`**: an optional CLI extension that drives a GitHub Stack from the terminal.

The default is a GitHub Stack, whether or not the extension is installed. Never assume
which kind a PR is. Ask GitHub:

```sh
gh api "repos/{owner}/{repo}/stacks?pull_request=<n>" \
  --jq '.[] | {number, open, base: .base.ref, prs: [.pull_requests[].number]}'
```

No output means the PR is in no stack. Read
[references/stacks.md](references/stacks.md) before linking, rebasing or merging one.

## Red flags

| Thought | Reality |
|---|---|
| "The command printed no error, so the PR is updated." | Read it back (3). |
| "The push went through; the output just got trimmed." | A pipe hid the exit status. Push without the pipe (1). |
| "The lease was rejected, so push with plain `--force`." | The remote moved. Fetch and look (2). |
| "I'll paste the hash into the lease." | Take it from `git rev-parse` (2). |
| "I read the review comments." | There are three kinds. Fetch all three (4). |
| "The run is green, so it deployed." | List the jobs and look for `skipped` (5). |
| "The child targets its parent's branch, so CI waits for the retarget." | In a GitHub Stack, CI runs on every PR. Check the stack and `gh pr checks` (7). |
| "It's a stack, so the parent must merge with a merge commit." | That rule belongs to a manual chain only (reference). |
| "`gh stack` isn't installed, so there are no stacks here." | Stacks live on GitHub. The REST API reads and links them (reference). |
