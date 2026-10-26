# Frontend Architecture Standards

Structural decisions and resilience guardrails for the frontend. The coding standards file covers
syntax, naming, and formatting — this file covers **how to think about building features**.

Examples are React/TypeScript, but the rules apply to any component-based frontend.

## Core Principle

**Failure must never lead to data loss or a confused user.** Every error state must have a clear
message and a path to recovery.

## Component Architecture

Dependencies flow top-to-bottom. Higher layers compose lower layers.

```
Layer 1: Pages (app/)           → route-level, data loading, layout
Layer 2: Features (components/) → business-specific UI compositions
Layer 3: Primitives (ui/)       → reusable presentational components
Layer 4: Hooks (hooks/)         → reusable stateful logic
Layer 5: API (api/)             → backend communication
Layer 6: Utils (utils/)         → pure functions, no state, no side effects
Layer 7: Types (types.ts)       → shared type definitions
```

| Layer | May Import From | Never Imports |
|-------|----------------|---------------|
| Pages | Features, Primitives, Hooks, API | — |
| Features | Primitives, Hooks, API, Utils, Types | Pages |
| Primitives | Hooks, Utils, Types | Pages, Features |
| Hooks | API, Utils, Types | Pages, Features, Primitives |
| API | Utils, Types | Pages, Features, Primitives, Hooks |
| Utils | Types only | Everything else |

## Error Handling Rules

### Rule 1: Every async operation handles four states

Every fetch call, file upload, or async action must account for:

| State | UI Requirement |
|-------|---------------|
| Loading | Show indicator (spinner, skeleton, "Saving...") |
| Success | Update UI, show confirmation if needed |
| Error | Show message + recovery action (retry, dismiss) |
| Timeout | Show message + retry after configurable duration |

No silent failures. No empty catch blocks.

### Rule 2: Errors propagate with context

```typescript
// BAD — swallows error, user has no idea what happened
try { await save(content) } catch { /* */ }

// BAD — generic message, no recovery
try { await save(content) } catch { setError('Something went wrong') }

// GOOD — specific message + recovery action
try {
  await save(content)
} catch (error) {
  setSaveStatus('error')
  // Content is still in the user's input/work surface — not lost
  // User sees "Error saving" with auto-retry on next change
}
```

### Rule 3: Error boundaries wrap major sections

Place error boundaries around:
- Any primary content area
- Any sidebar or navigation region
- Individual high-risk widgets
- Any component that renders external data

Each boundary shows a user-friendly fallback, not a blank screen.

### Rule 4: Distinguish error types

| Error Type | User Sees | System Does |
|------------|-----------|-------------|
| Network error | "Connection lost. Retrying..." | Retry with backoff |
| 401 Unauthorized | Redirect to login | Refresh token first |
| 404 Not Found | "Not found" | Remove from UI |
| 500 Server Error | "Error — Try again" | Log, show retry |
| Timeout | "Taking too long — Try again" | Cancel, show retry |
| Validation error | Field-level message | Prevent submission |

## Data Integrity Rules

### Rule 1: Never lose user content

- Auto-save debounces (e.g. 1 second)
- Flush pending saves on `visibilitychange: hidden` (tab switch, close)
- Flush pending saves on component unmount
- If save fails, content stays in the UI — never clear on error
- Show save status at all times: idle → saving → saved → error

### Rule 2: Save before risky operations

Before any destructive or navigating action — deletion, switching records, page navigation, starting
another long-running operation — flush pending saves first.

### Rule 3: Optimistic updates require rollback

If the UI updates before the server confirms:
- Track the previous state
- On failure, revert to previous state
- Show error message explaining what happened

### Rule 4: Prevent race conditions in saves

- Auto-save requests must be serialized (FIFO queue)
- If save A is in flight and save B is triggered, queue B
- Never let a slow response overwrite a newer one
- Use content versioning to detect stale saves

## Resilience Patterns

### Retry with backoff

For transient failures (network, 500, timeout):

```
Attempt 1: immediate
Attempt 2: after 1 second
Attempt 3: after 2 seconds
Attempt 4: after 4 seconds
Give up: show error + manual retry button
```

### Timeout handling

Every async operation must have a timeout. Pick a duration appropriate to the operation; on timeout,
show a clear message and a retry path.

| Operation type | Example timeout | On timeout |
|----------------|-----------------|-----------|
| Quick save | 10 seconds | Show "Error saving", auto-retry |
| Large upload | 60 seconds | Show error + retry button |
| Long processing job | 30 seconds | Show "Error" + "Try again" |
| Standard API fetch | 15 seconds | Show error state |
| Streaming connection | 30 seconds | Reconnect with backoff |

### Graceful degradation

When a subsystem fails, the rest of the app continues:
- Primary upload path fails → fall back to a secondary path
- Live connection drops → show indicator, auto-reconnect, backfill on reconnect
- A processing step fails → show "Error" + retry; the user's source data is safe
- A background refresh fails → keep showing stale data, retry silently

## Logging Strategy

### What to log

| Category | Examples | Level |
|----------|---------|-------|
| State transitions | upload: idle → uploading → uploaded | INFO |
| API failures | Save failed: 500, Upload timeout, connection disconnect | ERROR |
| Recovery actions | Retry attempt 2/3, Token refreshed, Backfill completed | WARN |
| User actions | Record created, Record deleted, Action submitted | INFO |

### How to log

Use a structured logger (not `console.log`):

```typescript
// Create src/utils/logger.ts
// In dev: outputs to console (exempt from no-console ESLint rule)
// In prod: could send to a monitoring service

logger.info('upload.completed', { recordId, sizeBytes })
logger.error('save.failed', { recordId, status: 500, attempt: 2 })
logger.warn('connection.reconnecting', { attempt: 3, backoffMs: 4000 })
```

### What NOT to log

- User content (privacy)
- Auth tokens
- Passwords
- Full request/response bodies (log IDs and status codes instead)

## Pre-Feature Checklist

Before writing any feature code, answer these questions:

### Failure modes
- [ ] What happens if the network drops mid-operation?
- [ ] What happens if the server returns 500?
- [ ] What happens if the operation times out?
- [ ] What happens if the user closes the tab mid-operation?
- [ ] Can the user recover without losing data?

### User feedback
- [ ] Does the user know the operation is in progress?
- [ ] Does the user know it succeeded?
- [ ] Does the user know it failed? What can they do about it?
- [ ] Is there a loading state, or does the UI feel frozen?

### Data safety
- [ ] Is there unsaved content that could be lost?
- [ ] Are we saving before doing something destructive?
- [ ] Can the user undo this action?
- [ ] Are concurrent saves handled (no race conditions)?

### Edge cases
- [ ] What if the input is empty?
- [ ] What if the input is very large?
- [ ] What if the user double-clicks?
- [ ] What if the user performs this action on a different record/page?
- [ ] What if this runs while another operation is in flight?

### Generalization (run before adding a new branch to a renderer/dispatcher)
- [ ] Is the variant space open-ended (will keep growing)? If yes, push variance into data.
- [ ] Counting the files that change to add one new variant — is it > 1? If yes, the dispatcher is
      per-case; generalize.
- [ ] Is there a `Set<SpecialKinds>` next to a dispatch table? Collapse the set into the data shape.
- [ ] Does the fallback silently hide "we forgot to handle kind X" bugs? Replace with a structured
      renderer that fails loud on missing data.

### Cross-cutting concerns (run before modifying any function/hook with callers, OR before adding a new caller)
- [ ] Grep all callers. What follow-up work does each do (toast, log, refetch, navigate, analytics)?
- [ ] Are any of those follow-ups duplicated? If yes, push them inside the callee or shared hook.
- [ ] For new callers: do they need the same follow-ups? If I have to remember to add them at the call
      site, that's a bug — fix the callee instead.
- [ ] For each shared behavior (toast, analytics, cache invalidation): is there exactly ONE place that
      triggers it? If not, consolidate.

## Key Anti-Patterns

```typescript
// BAD — silent failure, user loses data
try { await save(content) } catch { }

// BAD — no loading state, UI feels frozen
const data = await fetchRecord(id)
setContent(data)

// BAD — no timeout, hangs forever
await fetch('/api/process')

// BAD — race condition, slow save overwrites fast save
onChange={() => save(content)}

// BAD — no error state shown to user
catch (error) { console.error(error) }

// GOOD — user sees status, data is safe, errors have recovery
setSaveStatus('saving')
try {
  await save(content)
  setSaveStatus('saved')
} catch {
  setSaveStatus('error')
  // Content still in the UI, will retry on next change
}
```

## Shared Data Patterns

When the same data-fetching + live-update pattern appears in more than one feature, extract it into a
shared hook in `src/hooks/`. These hooks are the **single source of truth** for that data concern — no
feature should re-implement the same fetch + live-refresh logic inline.

### Rules

1. **Never inline a fetch + live-update pattern that already has a shared hook.** Check the project's
   hooks registry/index before writing custom fetch logic.
2. **Extract when a pattern appears twice.** The first time you fetch data in a component, you might
   inline it. The second time the same pattern appears elsewhere, extract to a shared hook.
3. **Hooks own their subscriptions.** The hook subscribes to relevant live events internally — callers
   don't need to know about the transport. This prevents every page from manually wiring up the same
   event handlers.
4. **Keep the registry up to date.** When adding or modifying a shared hook, update the hooks
   registry/index. This is the discovery mechanism — always check it before building new
   data-fetching logic.

## Cross-Cutting Concerns Live at the Lowest Layer That Knows the Fact

If every caller of a function or component needs to do the same follow-up — fire an analytics event,
log an error, refresh dependent state, show a toast, invalidate a query, push a route — that work
belongs INSIDE the callee, not at each call site.

**Why**: every new call site is a chance to forget. Duplicated wrapper logic across components silently
breaks when a new entry point skips it. "Toast didn't show on screen X", "analytics missing the action
from button Y", "cache stale after path Z" — all symptoms of the same anti-pattern.

**Examples**:
- ❌ Every component that calls `apiClient.deleteRecord(id)` does its own
  `toast.success() + queryClient.invalidate('records')` afterwards
- ✅ `apiClient.deleteRecord()` (or a shared `useDeleteRecord()` hook) owns the toast + invalidation,
  callers just call it
- ❌ Every form submission handler logs its own analytics event
- ✅ The submission helper / form hook fires the event; callers don't repeat it

**The smell**: about to copy-paste a 2–5 line block (toast, log, refetch, navigate) right after every
call to the same function. Stop. That block belongs inside the function or behind a shared hook.

**The general principle**: a function or hook's responsibility is the *complete consequence* of what
it did, not just the primary action. If "delete a record" implies "toast shown + list refreshed +
analytics logged", all three are part of the delete operation, not optional follow-ups for each caller
to remember.

**Test when reviewing code**: grep for the function call. For each caller, ask — does it have a
follow-up block that looks suspiciously similar to other callers' follow-ups? If yes, push it down.

**The exceptions** (don't push down):
- **Caller-specific UI state**: setting local component state (form mode, modal open) — only the
  caller knows what to do
- **Caller-specific navigation**: where to go after success depends on context

**Pre-implementation question** for any new function/hook OR new caller of an existing one:
- What follow-up work do existing callers do after this call?
- If they all do the same thing: does it belong inside the callee?
- If at least one path forgets it: is that a bug, or legitimate caller-specific opt-out?

## Generalize the Dispatcher, Parameterize via Data

When the set of variants is **open-ended** — event kinds, notification types, entity types, form field
types, role-based UI — build ONE generalized renderer that interprets a structured data payload,
instead of branching per case in code.

**Why**: every per-case branch is paid for every time a new variant lands. New event kind = new render
function + new entry in some `KINDS_WITH_BADGE` set + a test. Three places to remember; one of them
gets forgotten and the new variant ships "almost right". Variance belongs in data, not in the renderer.

**The smell** — a renderer that grows with each new variant:

```typescript
// BAD — per-kind branching; every new event kind is a code change in three places
const BODY_BY_KIND: Record<string, (body) => Node> = {
  created: createdBody,
  updated: updatedBody,
  deleted: deletedBody,
  // ... 12 more
}
const KINDS_WITH_BADGE = new Set(['created', 'updated', 'deleted', /* must remember */])

function bodyFor(event) {
  const fn = BODY_BY_KIND[event.kind]
  if (KINDS_WITH_BADGE.has(event.kind) && fn) return fn(event.body)
  if (event.body.message) return event.body.message  // silent fallback hides bugs
  ...
}
```

**The pattern** — variant ships its complete behaviour as data; one component renders it:

```typescript
interface FieldSchema {
  kind: 'text' | 'number' | 'select' | 'checkbox'  // open-ended; grows over time
  name: string
  label: string
  options?: { value: string; label: string }[]     // only for 'select'
}

function SchemaField({ schema, value, onChange }: SchemaFieldProps) {
  switch (schema.kind) {
    case 'select':
      return <Select label={schema.label} options={schema.options} value={value} onChange={onChange} />
    case 'checkbox':
      return <Checkbox label={schema.label} checked={value} onChange={onChange} />
    default:
      return <Input type={schema.kind} label={schema.label} value={value} onChange={onChange} />
  }
}
// New field type = add one case here + the schema describes the rest. Forms never change.
```

**The same principle, other contexts**:
- Form fields: schema-driven form > per-field-type switch
- Notifications/toasts: declarative `{tone, title, action}` over per-call markup
- Layouts: layout grammar (rows/cols/slots) over component-per-page-shape
- Permissions: capability flags in data > role-checks scattered through render trees

**When NOT to generalize**:
- Closed, finite set (HTTP method, semver level — won't grow).
- Two variants only AND no pattern of growth — premature.
- Each variant has a fundamentally different *interaction* model (input vs. checkbox vs.
  drag-and-drop). Render data may differ; the dispatcher should encode the input affordance as data
  anyway.

**Pre-implementation question**:
- Does the data model encode the variance, or does the renderer hard-code it?
- If a new variant lands next month, is the diff a code change or just data?
- Is there a `Set<SpecialKinds>` adjacent to a dispatch table? That's a smell.

**Test when reviewing code**: count the places that must change to add one new variant. If > 1, push
the variance into data so the renderer stays closed.

## Project-Specific Patterns

Frameworks with their own discipline — rich-text editors, canvas/drawing surfaces, real-time
collaboration, media capture — carry mandatory patterns that don't generalize across projects (focus
handling, transaction atomicity, lifecycle ordering, "never corrupt the user's work" rules). Capture
those in the **project-level** `.claude/CLAUDE.md`, not here. This file stays stack-agnostic; the
project file holds the framework-specific contracts.
