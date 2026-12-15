---
name: using-atlassian
description: Use when reading or writing an Atlassian issue tracker or wiki through its MCP connector - fetching an issue or a page, searching issues, creating or editing an issue, assigning, linking, commenting, ranking or transitioning it, or updating a wiki page. Also when the connector's tools are missing, when a write seems to have done nothing, or when the user asks for something the connector may not support, such as an issue cover or deleting a link.
---

# Using Atlassian

## Overview

This skill holds the calls and the quirks of Atlassian's MCP connector for its tracker and
its wiki. What a ticket should say is in the `writing-tickets` skill.

- Tool names are given without a server prefix. The project's configuration decides the
  server's name.
- A line marked **Seen** is behaviour that was observed, and Atlassian's pages don't
  describe it. Read the tool's own parameter description before relying on it, and read
  back after the call.
- **Every write is shown to the user as literal text first, and read back afterwards.**

## 1. Connecting

- **Fetch tracker and wiki pages through the connector, never with a plain web fetch.** A
  web fetch can't sign in.
- One server covers the tracker and the wiki: `https://mcp.atlassian.com/v2/mcp`. A
  project that still lists two servers, or an older endpoint, has an outdated config.
- **When the tools go missing, sign in again** with `/mcp` before suspecting the config.
  To change which sites are reachable, disconnect and reconnect.
- Every call needs a `cloudId`. Get it once with `getAccessibleAtlassianResources`.
- Only the main tools are listed directly. The rest are reached with `discover`, then
  `executeRead` or `executeWrite`.

## 2. Issues

**Reading**

- `getJiraIssue` reads one issue. Ask for the fields you need.
- `searchJiraIssuesUsingJql` searches. `listJiraIssueComments` lists an issue's comments.

**Writing**

- **Read back after every write**: `getJiraIssue` with the field you changed. Several
  calls report success when nothing changed.
- **Assignee.** Send it as an object: `{"assignee": {"accountId": "<id>"}}` in the fields
  of `editJiraIssue`. `lookupJiraAccountId` finds the id. **Seen:** a bare id string
  returned success and assigned nobody.
- **Links.** `createJiraIssueLink` creates one, and `listJiraIssueLinkTypes` gives the
  type names. Never pass its `comment` parameter. **Seen:** the comment was posted on the
  other issue of the pair, not the one its description names. Create the link, then post
  the comment with `addOrEditJiraIssueComment` on the issue you mean. Read the link back
  to check its direction.
- **Rank.** **Seen:** `editJiraIssue` with `rankBeforeIssue` or `rankAfterIssue` moves an
  issue, with no field change. To put several issues in order, rank each one before the
  same anchor, one call at a time, starting with the issue that goes first. Each call
  puts its issue directly above the anchor, below the ones ranked before it. Read the
  order back.
- **Status.** `listJiraIssueTransitions` gives the transitions an issue allows, and
  `transitionJiraIssue` makes one.

## 3. What the connector can't do

- **Delete an issue link.** No tool does it.
- **Delete a comment.** The tool is in a group that is off by default, so assume it is
  unavailable.
- A misplaced link or comment therefore stays in front of the team. Tell the user exactly
  which one to remove by hand, with its issue key.
- **Read or set an issue's cover.** **Seen:** it appears in no field, property or
  changelog. Say at once that it is done in the tracker's own interface, and list the
  target issues for the user. A search gives the list.
- When an operation seems unsupported, make one `discover` call, then say so. Don't spend
  many calls reaching "not possible".

## 4. Wiki pages

- `getConfluenceContent` reads a page and `updateConfluenceContent` writes one.
  `getContentFormatGuide` describes the content formats. The tool names have changed
  before, so check the tool list.
- **A page that may carry inline comments is edited as HTML.** Fetch the body as HTML,
  change only the target strings, and write it back as HTML. **Seen:** a full-body
  replace in markdown removed the inline comments anchored to the body.
- **An empty comment list doesn't prove a page has no comments.** **Seen:** the list came
  back empty for a page whose comments were visible in the app. Treat any shared page as
  carrying comments.
- Show the exact old and new wording before the write. Read the page back after it, and
  check that the version moved.

## Red flags

| Thought | Reality |
|---|---|
| "I'll open the ticket URL with a web fetch." | It can't sign in. Use the connector (1). |
| "The tools are gone, so the config is broken." | Sign in again first (1). |
| "The call returned success." | Read it back. A bare assignee id returns success and does nothing (2). |
| "The link tool takes a comment, so one call does both." | The comment lands on the wrong issue and can't be deleted from here (2, 3). |
| "Let me keep looking for a way to set the cover." | One `discover` call, then tell the user and list the issues (3). |
| "A markdown replace of the page is simpler." | It strips inline comments. Edit as HTML (4). |
| "The comment list is empty, so a full replace is safe." | An empty list proves nothing (4). |
