# Architecture Standards

Structural decisions and guardrails for backend services. You already know the underlying principles
(Clean Architecture, Repository pattern, etc.) — this file tells you **which choices to make** and how
to apply them consistently.

Examples are in Python, but the rules are language-agnostic — apply the spirit to whatever stack the
project uses.

## Layer Model

Dependencies flow top-to-bottom only. No layer may import from a layer above it.

```
Layer 1: API           → receives requests, returns responses
Layer 2: Services      → business logic orchestration
Layer 3: Pipeline      → event-driven / async orchestration   (only if the project needs it)
Layer 4: Agents        → AI logic, LLM calls                  (only if the project has AI features)
Layer 5: Domain        → pure data, no dependencies
Infrastructure         → storage, queues, external clients — accessed via Protocols/interfaces
```

A smaller project may only need API → Services → Domain. Add Pipeline and Agents layers when the
project genuinely has async orchestration or AI logic — don't add empty layers for their own sake.

| Layer | May Import From | Receives/Returns |
|-------|----------------|------------------|
| API | Services, Domain | transport ↔ domain objects |
| Services | Pipeline, Agents, Domain | Domain objects |
| Pipeline | Agents, Domain, Events | Events |
| Agents | Domain only | Plain data containers only |
| Domain | stdlib + typing only | — |

## Hard Rules

1. **Dependency Rule**: outer layers depend on inner layers, never the reverse. Inner layers (Agents,
   Domain) must never import from the API or Services layers.

2. **Inner layers get plain data, not ORM models**: Agents and Domain receive and return plain data
   containers (`@dataclass` or equivalent). The service layer converts between ORM and domain.
   A project may agree a named exception with its reviewers where it makes the code easier to read.
   It is written in the project's CLAUDE.md, and the rule stays the default everywhere else.

3. **Protocols over ABCs**: All cross-layer interfaces use structural typing (`typing.Protocol`). No
   abstract base classes for service/repository contracts.

4. **Repository pattern**: Domain defines the Protocol, infrastructure implements it. Domain never
   imports an ORM, database drivers, or graph/vector store clients.

5. **Event-driven decoupling**: the API publishes events (`resource.saved`), the pipeline subscribes.
   No direct function calls from API into pipeline.

6. **Events are data with IDs**: Events carry entity IDs, not full objects. Subscribers fetch fresh
   data. Event names are past tense.

7. **Error translation at boundaries**: Each layer catches exceptions from below and raises its own.
   Infrastructure exceptions never leak to API responses.

8. **Configuration via injection**: One settings object created at startup. No environment-variable
   reads inside domain or agent code.

9. **Group by change reason (CCP)**: Code that changes together lives together. Group all the steps of
   a workflow in one package, not split across `validators/` + `processors/` + `handlers/` trees.

10. **Deep modules over shallow splits**: A class with a single public method orchestrating 3 private
    steps is better than 3 separate classes the caller must orchestrate. Split only when parts are
    genuinely independent.

## When to Extract a Library

All three criteria must be true — if any fails, keep it in the monorepo:

| Criterion | Question |
|-----------|----------|
| Own lifecycle | Does it need independent versioning? |
| Standalone reusable | Useful without this project? |
| Stable interface | Has the API settled? |

When in doubt, don't extract. In-repo coupling is easier to change than cross-repo coupling.

## Module Size Guidelines

| Signal | Threshold | Action |
|--------|-----------|--------|
| Too large | Mixes unrelated responsibilities, so a reader works through unrelated code to follow one change | Split by responsibility. A line count alone is never the signal |
| Too small | < 15 lines, single function | Merge into related module |
| Too flat | > 8 modules in one package | Sub-packages by concept |
| Too deep | > 3 nesting levels | Flatten |

## Key Anti-Patterns

```python
# BAD — inner layer imports from an outer layer
from myproject.api.schemas import OrderCreateRequest

# BAD — domain imports infrastructure
from sqlalchemy.orm import Session

# BAD — agent reads config directly
api_key = os.environ["SOME_API_KEY"]

# BAD — shallow split forces caller to orchestrate
context = StageOne().run(item)
refined = StageTwo().run(item, context)
result = StageThree().run(refined, context)

# GOOD — deep module hides orchestration
result = processor.process(item)
```

## Enforcement

Use an import-linter in CI to codify layer contracts:

```toml
# pyproject.toml
[[tool.importlinter.contracts]]
name = "Layer ordering"
type = "layers"
layers = [
    "myproject.api",
    "myproject.services",
    "myproject.pipeline",
    "myproject.agents",
    "myproject.domain",
]
```

If the import-linter fails, fix the import — don't disable the rule.

## Error Handling & Resilience

### Rule 1: Every IO operation has explicit error handling

IO operations: database queries, object storage read/write, queue/pub-sub, external API calls, file
system operations.

```python
# BAD — exception swallowed, data silently lost
try:
    await storage.put_object(...)
except Exception:
    pass

# BAD — generic catch, no context
except Exception as exc:
    raise HTTPException(500)

# GOOD — specific catch, logged, translated to domain error
try:
    await self._files.write(file.id, data)
except StorageClientError as exc:
    logger.exception("Storage write failed: file=%s", file.id)
    raise StorageError(file.id) from exc
```

### Rule 2: Error categories determine handling

| Category | Example | Action |
|----------|---------|--------|
| Transient | Network timeout, 503, connection reset | Retry with backoff (max 3 attempts) |
| Permanent | 404 not found, invalid data, auth failed | Fail immediately, return error to caller |
| Terminal | Missing API key, corrupt config, missing table | Log error, do not retry, alert |

### Rule 3: Services translate errors from infrastructure

Each layer catches exceptions from the layer below and raises its own:

```python
# In FileService (services layer):
try:
    await self._files.write(file.id, data)
except StorageClientError as exc:
    raise FileUploadError(file.id) from exc

# In API layer:
try:
    result = await service.upload(...)
except FileUploadError as exc:
    raise HTTPException(502, detail="Upload failed") from exc
```

Infrastructure exceptions (storage-client errors, ORM errors) never leak to API responses.

### Rule 4: Workers retry, services don't

- **Background workers / job queues**: configure automatic retry on unhandled exceptions (e.g. max 3
  tries, 30s delay).
- **Services**: catch expected errors, translate, and return. Let unexpected errors propagate to the
  worker for retry.
- **Only catch what you can handle**: if you can't recover, don't catch it.

### Rule 5: Data protection

- **Commit before publish**: always commit to the database before publishing an event. Other consumers
  must see committed data.
- **User-provided source files are sacred**: never delete the original uploaded file because a
  downstream processing step failed. The raw source must survive.
- **Soft delete, not hard delete**: records use a soft-delete flag. Hard delete only via explicit
  cleanup.
- **Idempotent operations**: confirm endpoints, event handlers, and retry-able jobs must be safe to
  call multiple times.
- **A check and the write it guards are one statement**, or they run under a row lock. A lookup
  followed by a write leaves a gap that another request can get into. Where the two-step form is
  kept on purpose, raise it with the user and say so next to the code.

### Rule 6: Cross-cutting concerns live at the lowest layer that knows the fact — never at the caller

If every caller of a function needs to do the same follow-up work — emit an event, write an audit row,
log a metric, invalidate a cache, validate input, increment a counter, tag a trace — that work belongs
INSIDE the function, not at each call site.

**Why**: every caller is a chance to forget. The duplication is invisible until a new caller silently
drops the behavior, and then a bug surfaces months later as "feature X missed events from path Y" or
"audit log incomplete from screen Z". The function that created the fact owns the responsibility for
telling the rest of the system about it.

**The smell**: you're about to copy-paste a 2–5 line block (publish, log, audit, cache.invalidate,
metrics.inc) right after every call to function `f()`. Stop. That block belongs inside `f()`.

**The general principle**: a function's responsibility is the *complete consequence* of what it did,
not just the primary side effect. If "merge two records" implies "audit row written + event published
+ cache invalidated", all three are part of `merge()`, not optional follow-ups for each caller to
remember.

**Test when reviewing code**:
- Grep the codebase for the function call. For each caller, ask: does it have a follow-up block that
  looks suspiciously similar to other callers' follow-ups?
- For a behavior the system depends on (event, audit, log), grep for the publishing/writing call. If
  you find more than one call site for the same behavior, ask why — duplication is usually a bug
  waiting to happen.

**The exceptions** (don't push down):
- **Workflow-context concerns**: things only the caller knows (e.g. "this queue item is now resolved" —
  the mutation doesn't know about queues; "this pipeline stage finished" — the mutation doesn't know
  about pipeline ordering). These stay at the caller layer that owns that workflow context.
- **Caller-specific policy**: rate limiting, auth checks, request shaping — properties of the entry
  point, not the operation.

**Pre-implementation question** for any new function OR new caller of an existing function:
- What follow-up work do existing callers do after this call?
- If they all do the same thing: does it belong inside the function?
- If at least one path forgets it: is that a bug, or a legitimate caller-specific opt-out?

**One name, one publisher**: when a behavior is shared across callers, exactly one place in the
codebase should be responsible for triggering it. Multiple publishers / loggers / auditors of the same
fact = inconsistency waiting to happen.

### Rule 7: Generalize the dispatcher, parameterize via data

When the set of variants is **open-ended** — event kinds, message types, entity types, role-based
behaviour, schema-driven flows — build ONE generalized handler that interprets a structured data
payload, instead of a per-case branch in code.

**Why**: the cost of a per-case branch is paid every time a new variant is added — a new function,
often a new entry in a `SPECIAL_CASES` set, a new test. Worse: new variants get silently "almost right"
because someone forgets the third place. Variance belongs in data, not in the dispatcher.

**The smell**: a `dict[kind, handler]` next to a `set(kinds_that_need_special_behaviour)` next to a
fallback path. Every new variant requires touching all three places.

```python
# BAD — per-kind branching; every new kind is a code change in three places
RENDERERS: dict[str, Callable] = {
    "created": render_created,
    "updated": render_updated,
    "deleted": render_deleted,
    # ... 12 more
}
NEEDS_BADGE = {"created", "updated", "deleted", ...}  # must remember to add new ones

def render(event):
    fn = RENDERERS.get(event.kind)
    if event.kind in NEEDS_BADGE and fn:
        return fn(event.body)
    if event.body.message:
        return event.body.message  # silent fallback that hides bugs
    ...

# GOOD — variant ships its complete behaviour as data; one renderer interprets it
@dataclass
class Notification:
    template: str                       # "{actor} assigned you {item}"
    slots: dict[str, Slot]              # {actor: {...}, item: {...}}

def render(notification: Notification) -> Node:
    return interpolate(notification.template, notification.slots)
# New variant = backend emits {template, slots} with the right shape. Renderer untouched.
```

**The same principle, other contexts**:
- LLM prompts: composed from fragments by config, not per-task hand-coded
- Permissions: rules engine over `if user.role == "admin"`
- Validation: schema-driven over per-field handler functions
- Pipeline steps: declared as a list of step descriptors, not chained in code
- Workflow state machines: transition table over per-state if/elif

**When NOT to generalize**:
- Closed, finite set with no expected growth (e.g. HTTP method).
- Each variant has fundamentally different downstream consequences AND the dispatcher cannot be
  expressed as data without leaking implementation.
- Only two variants today AND no pattern of growth — premature generalization.

**Pre-implementation question**:
- Does the data model encode all the variance, or does the dispatcher hard-code it?
- If we add variant N+1 next month, is the diff a code change or a data change?
- Is there a `set(SPECIAL_CASES)` next to the dispatch table? That's a smell — it doesn't scale.

**Test when reviewing code**: count the places that must change to add one new variant. If > 1, push
the variance into data.

### Rule 8: Refuse before the stream opens or the task is queued

A streaming response can't change its status once it has started, and a queued task has no caller
left to answer. A streaming or queued route therefore validates its input in the request schema or
in a dependency, before the stream opens or the task is queued. An error raised inside a stream
generator reaches the client as an empty 200. A refusal that depends on stored state (a 404, a 409)
needs a non-streaming route.

### Rule 9: Value rules live in the service that owns the data

In a chain of services, every service checks types and shape, so a malformed id or a missing field
is refused at the first hop. Value rules (lengths, bounds, non-empty) live only in the service that
owns the data. The other services forward the call and relay the owner's 4xx. They copy no limits:
a copied bound drifts the first time the owner moves it. A rule that a forwarding service owns
itself stays in that service.

## Logging Strategy

### Every service module has a logger

```python
import logging
logger = logging.getLogger(__name__)
```

### What to log

| Level | When | Examples |
|-------|------|---------|
| INFO | Operation started/completed | "Starting job: {id}", "Record saved: {id}" |
| WARNING | Retryable failure, degradation | "Storage timeout, retrying (attempt 2/3)", "Subscriber disconnected" |
| ERROR | Operation failed permanently | "External API failed: {exc}", "File not found: {id}" |

### Refusals

- A refusal the caller is expected to cause logs at INFO: a 404 for an id the user supplied, a 409
  for an action repeated too late. Any other 4xx logs at WARNING.
- A 404 or 409 that isn't routine for that caller stays at WARNING. A service that is a route's only
  caller has no reason to ask for a row that doesn't exist.
- **One layer logs an event.** The layers above it don't log it again.

### Logging a caught exception

- Inside an `except` block, log with `logger.exception`: it keeps the traceback, and `logger.error` drops it.
- Outside an `except` block, use `logger.error`. `logger.exception` there logs `NoneType: None`.
- A handled, expected condition is logged with no traceback: a retry about to happen at WARNING, a refusal at the level given under Refusals.
- Use `logger.error` inside `except` only when the traceback is left out on purpose, and say why.

### Log at boundaries

- **Entry**: "Starting job for {entity_id}"
- **Exit**: "Completed job for {entity_id}" or "Failed job for {entity_id}: {reason}"
- **IO calls**: log before and after storage, queue, and external API calls with timing
- **Events**: log event publish with event type and entity IDs

### What NOT to log

- User content (privacy)
- API keys, tokens, passwords
- Full request/response bodies — log IDs and status codes
- An expected 404 above INFO (see Refusals)

### Structured context

Always include entity IDs in log messages:

```python
logger.info("Job complete: entity=%s parent=%s", entity.id, entity.parent_id)
logger.exception("Upload failed: entity=%s", entity.id)  # inside an except block
```

- Where the project's log formatter carries context fields (`extra`), entity IDs go there. Check
  that the formatter prints them before moving an ID out of the message text.
- Don't wrap a value that may be `None` in `str()`: it logs the literal `"None"`.

## Pre-Feature Failure Checklist

Before implementing any feature that involves IO, answer:

- [ ] What happens if the database is down?
- [ ] What happens if object storage is unreachable?
- [ ] What happens if the queue / cache disconnects?
- [ ] What happens if an external API rate-limits or times out?
- [ ] Can the operation be retried safely (idempotent)?
- [ ] Is user data protected if the operation fails mid-way?
- [ ] Are errors logged with enough context to debug?
- [ ] Does the API return a meaningful error to the client?

## Pre-Structural-Decision Checklist

- [ ] Dependencies point inward (outer → inner only)
- [ ] Inner layers receive/return plain data containers, not ORM models
- [ ] Cross-layer interfaces are structural Protocols
- [ ] API publishes events; pipeline subscribes
- [ ] Each layer translates errors from below
- [ ] Config injected, not read from the environment in inner layers
- [ ] No module mixes unrelated responsibilities
- [ ] Splitting justified by independent concerns, not file size
- [ ] No premature library extraction (3 criteria)
- [ ] Import-linter contracts enforce boundaries

## Pre-Implementation Generalization Checklist (Rule 7)

Run this BEFORE adding a new branch to a dispatcher OR introducing a new dispatcher:

- [ ] Is this dispatcher open-ended (variants will keep being added)? If yes, push variance into data.
- [ ] Count the files/functions that change when one new variant arrives. Target: 1 — and only because
      the variant's data is being authored. Render code stays closed.
- [ ] If there's a `set(SPECIAL_CASES)` adjacent to a dispatch table — collapse the special-case set
      into the data shape itself.
- [ ] If the fallback path silently hides "we forgot to register kind X" bugs — replace with a
      structured handler that fails loudly on missing data.
- [ ] If the dispatcher hard-codes shapes that should be parameterized (templates, schemas, configs) —
      externalize them.

## Pre-Implementation Cross-Cutting-Concern Checklist (Rule 6)

Run this BEFORE writing or modifying any function that has callers, AND before adding a new caller to
an existing function:

- [ ] Grep all callers of this function. List the follow-up work each does (logs, events, audit, cache
      invalidation, telemetry).
- [ ] Are any of those follow-ups duplicated across callers? If yes, push them inside the function.
- [ ] If I'm about to add a new caller: does it need the same follow-ups? If I have to remember to add
      them at the call site, that's a bug — fix the function instead.
- [ ] For each behavior the system relies on (event, audit row, log line): is there exactly ONE place
      in the codebase that triggers it? If more than one, justify why or consolidate.
- [ ] Legitimate exception (workflow context / caller policy)? Document it in a comment so the next
      reader knows it's intentional.
