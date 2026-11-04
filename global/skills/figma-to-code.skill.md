# Figma-to-Code Workflow

How to turn a Figma design into code without producing throwaway markup. This is the **bridge**
discipline — `figma-ux-designer` (the skill folder next to this file) is the design *mindset*; this
file is how a design becomes maintainable code.

## The Core Discipline: names map 1:1 to code paths

**Every Figma component name maps to exactly one code file path.** Agree the mapping once, keep it
stable, and the design file becomes a readable index of the codebase.

A naming convention worth copying — prefix by layer:

| Figma name | Code path |
|------------|-----------|
| `ui/<Name>` | `@/components/ui/<name>.tsx` — design-system primitives |
| `shared/<Name>` | `@/components/shared/<Name>.tsx` — cross-feature shells |
| `<feature>/<Name>` | `@/components/<feature>/<Name>.tsx` — feature compositions |

Why it matters:
- A designer renaming or restructuring components signals a code refactor — the diff is legible
- An implementer never has to guess where a component lives or whether it already exists
- Keep layer/element names (`label`, `title`, `count`) stable so designers can override per-instance
  and the code reads the same overrides

When you design in Figma, use the names that match the code. When you implement, never create a
component that doesn't correspond to a Figma component name.

## Design-to-Code Steps

### 1. Get the design
Pull the design context for the node (the Figma MCP server's primary tool returns code, a screenshot,
and contextual hints). The hints vary with the designer's setup — Code Connect snippets, component
docs links, design tokens as CSS variables, or raw hex + absolute positioning.

Read calls are metered — the free Starter plan and View/Collab seats get 20 a month. Ask for a link
to the specific frame, not the whole file; fetch each node once and work from that result; don't
re-fetch to double-check.

### 2. Audit what already exists — before writing anything
- Is there already a primitive for this (button, card, input, modal)? Use it or extend it. Never
  hand-roll a primitive that exists.
- Is there a shared shell for this layout (sidebar, detail panel, page frame)? Compose from it.
- Only build new when nothing fits.

### 3. Adapt, don't paste
MCP output is a **reference, not final code**. Always adapt it to the target project:
- Code Connect snippet → use the mapped codebase component directly
- Design tokens as CSS variables → map to the project's token system; never hardcode hex
- Raw hex / absolute positioning → the design is loosely structured; use the screenshot as intent and
  rebuild with the project's layout primitives and tokens
- Match the project's component conventions (see `frontend-coding-standards.skill.md` and the
  project-level `.claude/CLAUDE.md` component model)

### 4. Build from the layer stack
Compose pages from the established stack — primitives → shared shells → feature compositions. Don't
reinvent the page shell or hand-roll primitives.

## Don'ts

- ❌ Hand-roll a button / card / input / dropdown when a design-system primitive exists
- ❌ Inline a layout shell that already exists as a shared component
- ❌ Paste MCP output verbatim without adapting to project conventions and tokens
- ❌ Create a component that doesn't correspond to a Figma component name
- ❌ Hardcode colors, spacing, or typography — use the project's design tokens
- ❌ Modify a shared component's internals to fit one screen — use an instance / props instead

## Project-specific Figma operating manual

A real project usually needs a project-level Figma note: the file key, attached libraries, the
component-naming prefixes that team uses, canonical states, and any plugin-API gotchas for that
specific file. Keep that in the **project-level** `.claude/CLAUDE.md` (or a project skill) — this
global skill stays generic.
