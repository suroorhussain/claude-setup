# The layout of a contract page

Read this before writing or restructuring a contract page. Where the project has written a
layout down, or already has a contract page, follow that. Otherwise use this order.

1. **Opener.** One bold sentence: this page is the source of truth for the contract.
2. **Property table.** Status, scope, and what is not on this page, with a link to where
   each of those is.
3. **Changing this page.** Who agrees to a change and how it is recorded.
4. **Notation.** The marks the tables use: required, optional, null, not applicable and
   `UNSPECIFIED`, plus the requirement words (MUST, MUST NOT, SHOULD).
5. **Model.** The things the contract is about and how they relate.
6. **Field tables and presence tables.** One row for each field. A presence table shows
   which fields appear in which message or state.
7. **Operations, named by what they mean.** Errors are given as meanings too, not as
   status codes.
8. **Lifecycle**, where the contract has states.
9. **Rules**, as Rule | Detail tables.
10. **Ownership.** For each party: what it does, and what it MUST NOT do.
11. **Compatibility.** What may change without notice, and what may not.
12. **Worked example.** One, end to end. It illustrates the rules and adds none.
13. **Open items.** Things that can be built and aren't decided. Each one matches an
    `UNSPECIFIED` mark on the page.
14. **Current binding (not part of the contract).** Routes, runtime and wire format. It
    comes last and is labelled non-normative.

## What stays off the page

- A user journey, mock-up frame numbers, interface messages, and a map of tickets.
- How a party produces or stores what the contract describes. That is on the companion
  page (section 4 of the skill).
- When a party sends a message.

Before publishing, do the trace in section 4 of the skill: every rule has a source, and
every rule without one is an open item.
