# Editing a diagram in Lucid

Read this before changing a diagram through Lucid's MCP connector.

Lucid's own pages describe what the connector can do in plain words. They name no tool and
no script function. A line marked **Seen** below is behaviour that was observed. Check the
connector's tool list before relying on a name, because names can change, and check the
result after each call.

## Connecting

- The server is `https://mcp.lucid.app/mcp`. A read-only variant is at `/mcp/readonly`.
- Sign in through the client (`/mcp`). When an action Lucid documents is missing, sign in
  again: a new capability can need a fresh sign-in.
- Fetch a diagram through the connector, never with a plain web fetch. A web fetch can't
  sign in.

## Edit in place

- **Change the existing diagram. Never rebuild it** as a new document or a new page.
  Other pages embed it, people have commented on it, and its layout was arranged by hand.
- Before the first edit, read the page and note what is on it: the blocks, the lines, the
  header text, the open comment threads.
- Tell the user each change in words before making it: which page, which block, the old
  text and the new text.
- **After editing, read the page again and compare it with your note.** Nothing else may
  have changed. **Seen:** a header text disappeared during an editing session, removed by
  an action that was not one of the edits.
- Leave alone what you weren't asked to change: a stray note, an open comment thread, a
  page marked superseded.

## Quirks

- **A text edit fails.** **Seen:** editing an old text block failed with "disposed Pipe".
  Create the block again with the new text and remove the old one.
- **Line ends.** **Seen:** a position given for a line's anchor is ignored. A connection
  accepts only the four side midpoints of a block, which
  `skills.lines.getConnectionPoints` lists. Any other point attaches to a side, with no
  error.
- **Line labels.** **Seen:** `createLine({label})` draws the label about twice the size
  of the existing ones. Copy an existing line with `copyPasteItems` and re-point it.
- **A new class block.** **Seen:** a new UML class block arrives with placeholder
  operations. Blank them. Copying an existing class block and then setting its text keeps
  the box style.
- **Tables.** **Seen:** a table can't be given new rows. Put the addition in a note block
  under the table.
- **Which call edits what.** **Seen:** `skills.uml.setText` edits a class box,
  `skills.tables.setCellText` edits a table cell, and `basecanvasediting.setText` with
  the text area `t0` edits a line label.

## What the connector can't do

- Export to anything but PNG.
- Create a diagram that stays linked to its data source.
- Reach a document the signed-in user can't open.
