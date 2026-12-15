# The pre-PR check

Run this over the whole of our own diff before handing the change over. Each item is
something reviewers asked for on one PR after another. An item skipped here comes back as
a review comment days later.

Fix what the list finds, unless the item says to raise it.

The unit suites are enough for this list. Before running an integration suite or a live
check, do the check in section 7 of the skill: find out what it writes to.

## Repeated code

- **Logic repeated in two places**, or a new helper that copies one that already exists in
  this change or in a sibling module. Make one shared unit.
- **One list or mapping written out in several places.** Define it once and use it from
  there.

## Names and types

- **A name that no longer says what the unit decides or does**, often because the change
  altered its behaviour and kept its name.
- **A name for a vendor or an implementation the code doesn't depend on.** Name the role:
  "object store", never the product.
- **One domain word in every layer.** If the front end says "chat", the back end doesn't
  say "conversation".
- **A one-letter or generic parameter name** where a descriptive one fits.
- **A field with a fixed set of values typed as a plain string.** Give it a literal or
  enum type.

## Tests

- **Break each behaviour the change adds, and run the tests.** One at a time, take out
  the sort, the guard or the filter, run the suite, and put it back. If nothing fails,
  the test for that behaviour passes without the change. Give it data that tells the two
  apart.
- **A test that doesn't assert what its name claims.**

## Data

- **A check and the write it guards in two statements.** A lookup followed by a write
  leaves a gap that two requests can both pass through. Raise it with the user: the usual
  fix is one statement or a row lock, and now and then the gap is accepted on purpose.
- **A new route that writes: try edge input before the PR.** An empty value, an over-long
  one, and one that differs from an existing value only in case or surrounding spaces. The
  owning service's schema mirrors the column limits, so the answer is a client error and
  never a database failure.

## Descriptions

- **Docstrings and doc pages of the callers.** When the change alters what a unit does,
  read what its callers and the docs say about it, and correct every claim the change made
  false.
- **Every function whose signature changed** has the docstring sections the project
  requires.

## Stray changes

- **Nothing in the diff that the ticket didn't need**: a stray ignore-file line, a changed
  dependency pin, a compose setting used only for a local test. Look at the complete diff
  against the base for these, file by file.
