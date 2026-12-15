# LLM Integration Standards

## Overview

This skill governs how Claude Code implements, operates, and maintains LLM integrations. Read this
before writing any code that calls an LLM, handles LLM responses, or manages prompts.

This is the operational counterpart to `prompt-engineering-standards.skill.md` (which covers prompt
design). This skill covers the code, infrastructure, and workflows around LLM calls.

Examples use Python and a generic LLM SDK, with an LLMOps platform (tracing + prompt registry) as the
tracing/prompt tool — adapt the patterns to your stack and tooling. The **principles** (one call
wrapper, two-tier retry, trace everything, prompts out of code) are tool-agnostic.

## Pipeline Architecture

Structure an agentic LLM pipeline around a few general principles:

- **Separate synchronous reasoning from asynchronous follow-up work** — do the LLM reasoning the
  caller is waiting on synchronously; defer everything else.
- **Keep each stage behind a clear entry point** — one function/module owns one stage, so stages can
  be tested and reasoned about in isolation.
- **Run independent LLM calls concurrently** — when two calls have no data dependency on each other,
  fan them out (e.g. via `asyncio.gather`) rather than sequencing them.
- **Defer heavy or slow downstream work to background jobs** — anything expensive, slow, or not
  needed for the caller's response runs in a separate job triggered after the synchronous stage
  commits.

Prepare inputs in code, let the LLM reason, process outputs in code (see
`prompt-engineering-standards.skill.md`, Golden Rule 1).

## LLM Call Helper

**All LLM calls MUST go through a single `call_llm()` helper.** Never call the SDK's
structured-output call or plain completion call directly from feature code.

### What `call_llm` provides:
- Structured output parsing against a schema model
- Validation retry loop (max 3 attempts, feedback appended to the prompt)
- Rate limit handling (wait `retry-after`, retry without counting against validation retries)
- Tracing (span + nested generation)
- Prompt caching (`cache_control: ephemeral` on static content)

### Request object

```python
LLMRequest(
    client=llm_client,
    model="<model-id>",
    system_prompt=system_prompt,
    user_prompt=user_prompt,
    schema=ResponseSchema,        # structured-output schema model
    label="descriptive-label",   # for tracing + logging
    validator=optional_callback, # raises a validation error to trigger retry
)
```

Every `call_llm` site MUST pass a `validator` — a callback that checks the parsed output meets
expectations. Empty or invalid outputs raise a validation error so `call_llm` retries with feedback.

## Retry Logic

Three independent retry mechanisms — they do NOT interact:

### 1. Validation retries (counted — max 3)

For bad LLM output: invalid JSON, failed schema validation, custom validator failures.

- Counted: attempt 1, 2, 3 then raise
- On retry, the validation error is appended to the user prompt so the LLM can self-correct
- After 3 failures: raise a permanent validation error — the input or prompt has a problem

### 2. Rate limit retries (NOT counted — up to a safety valve)

For 429 responses from the API.

- Read the `retry-after` header, wait that duration, then retry
- **Never** counts toward validation retries or job retries
- Safety valve (e.g. 20 attempts): if still rate limited after that, raise a rate-limit error
- The rate-limit error should be caught at the call site, logged, and return a null result — it does
  NOT burn background-job retries

### 3. Server error retries (job-queue level)

For 500/529 responses — raise a transient error that propagates to the job queue for job-level retry
(e.g. max 3 tries, 30s delay).

### Error hierarchy

| Error | Where caught | Counts as retry? |
|-------|-------------|-------------------|
| SDK rate-limit error (the SDK's 429 exception) | inside the rate-limit retry loop | No — waits and loops |
| App rate-limit error | at the call site | No — returns null |
| App transient error | job-queue worker | Yes — job retry |
| App validation error | `call_llm` retry loop | Yes — validation retry |
| Schema validation error | `call_llm` retry loop | Yes — validation retry |

## Tracing

Trace every LLM call. With an LLMOps platform, use the tool's span/trace context managers — NOT
its observation decorators.

```python
tracer = get_tracer()

# Outer span for the orchestration/retry logic
with tracer.start_as_current_observation(as_type="span", name="label") as span:
    # ... retry logic ...

    # Inner generation for the actual LLM call
    with tracer.start_as_current_observation(
        as_type="generation", name="label", model="<model-id>",
        input=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    ) as generation:
        response = await client.structured_output_call(...)
        generation.update(
            output=response_text,
            usage={"input": in_tokens, "output": out_tokens},
        )
```

### Why context managers, not decorators
- Auto-instrumentation may not cover every SDK call path — structured-output calls in particular are
  often missed even when plain completion calls are instrumented. Verify your tracing actually
  captures the calls you make.
- A decorator with input capture disabled logs nothing useful
- Context managers give precise control over what's logged

### Operational rules
- Tracing must capture: model name, input (truncated), output, input_tokens, output_tokens
- Flush the tracer at job boundaries (after each background job completes)
- Never shut the tracer down between jobs — only on worker process exit
- Graceful when disabled: empty env vars = no-op, never fail application logic

## Prompt Management

### Source of truth: the prompt registry

All prompts are fetched from a prompt registry (the LLMOps platform) at runtime, with the
`production` label.
Local `.md` files in the repo (e.g. `prompts/`) are **fallback defaults only** — code loads them when
the registry is unreachable; they are not the runtime source of truth in deployed environments.

### Deployment workflow

1. Develop and test the prompt in the dev project of your prompt registry
2. When ready, tag the prompt with a `release` label
3. On merge to staging/production, CI migrates `release`-tagged prompts to the target environment
4. Register every new prompt name in the migration script's prompt-name list
5. Keep a local `.md` fallback file in the repo for every prompt

### Prompt caching

Static content (system prompt) uses cache control so it is cached across calls. Variable content (the
user message) changes per call. See `prompt-engineering-standards.skill.md` for prompt-side detail.

## Structured Output

### Schema as chain-of-thought

For complex reasoning tasks, add ordered step fields to the schema model that force the model to
reason before producing the final output:

```python
class ResponseSchema(BaseModel):
    step_1: str = ""
    step_2: str = ""
    step_3: str = ""
    result: list[ItemSchema]
```

The model fills the step fields as part of structured output, reasoning through each step before
producing the result. These fields are not persisted — they exist only to improve output quality.

This is more reliable than:
- Extended thinking (model can skip steps)
- Free-text reasoning before JSON (incompatible with strict structured parsing)
- Decorator-based tracing (no control over reasoning)

### Why structured parsing over free-text

- Guarantees valid output matching the schema
- No need to extract JSON from a free-text response
- Automatic retry on malformed output
- Ordered schema fields → the model fills them sequentially (chain-of-thought)

## Model Selection

Use the smallest model that reliably completes the task. Keep model names in named constants, not
scattered through the code. If a smaller model fails despite good prompting, step up the model — do
not make the prompt more complex to compensate.

## Worker Configuration

Values below are illustrative — tune them to your workload and provider limits.

```python
WorkerSettings:
    max_tries = 3      # job retries (for server errors only)
    retry_jobs = 30    # seconds between retries
    job_timeout = 600  # generous — rate-limit waits can be long
```

## Backfill / Migration

New pipeline capabilities should be backwards compatible wherever practical:

1. **Graceful degradation** — the system works without any capability that hasn't shipped yet
2. **Retroactive backfill** — when a new capability is verified in production, reprocess qualifying
   existing data with a one-off, idempotent reprocessing script, tagged for cleanup in a later
   release
3. **Idempotent processing** — reprocessing scripts and processors must be safe to re-run
4. **Track processing state** — every processable artifact needs a status or version so the system
   knows what has and hasn't been processed
5. **Throttle enqueues** — space out enqueued jobs (e.g. a `--delay` flag) to stay within API rate
   limits

## Testing LLM Code

- Tests that call a live model are part of the suite. Never turn a red run green by deselecting or
  skipping them. A skip for missing credentials ends when the credentials exist.
- A live test is flaky when it asserts the route the agents took. Assert what must hold whichever
  route they take.
- A prompt change is checked by replaying stored real inputs. See the Evaluation section of
  `prompt-engineering-standards.skill.md`.

## Pre-Implementation Checklist

Before writing any LLM integration code:

- [ ] Read this file
- [ ] Read `prompt-engineering-standards.skill.md` if writing/modifying a prompt
- [ ] All LLM calls go through the `call_llm()` helper
- [ ] Structured-output schema defined
- [ ] Validator callback for business-logic validation
- [ ] Prompt registered in the migration script's prompt-name list
- [ ] Prompt file committed as a local fallback
- [ ] Prompt pushed to the registry with the `production` label
- [ ] Tracing uses context managers, not decorators
- [ ] Rate limit errors handled (not counted as retries)
- [ ] Every structured output includes a `reasoning` field
- [ ] Test covers the happy path and the validation failure path
