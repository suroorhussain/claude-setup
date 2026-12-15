# Prompt Engineering & AI Engineering Standards

## Overview

This skill governs how Claude Code designs, writes, and maintains LLM prompts. These standards apply to
every prompt — system prompts, extraction prompts, classification prompts, and any AI capability.

**This skill is completely self-contained** — all guidance is included directly.

## Core Philosophy

**Prompts are code.** They must be modular, composable, testable, and maintainable. They must not
contradict themselves. They must not leave anything to assumption. They must not ask the LLM to do
work that code can do.

## Golden Rules

### 1. LLMs Do What Code Cannot

The LLM's job is judgement, interpretation, and reasoning over ambiguous content. Everything else
belongs in code.

- **Code handles**: parsing, formatting, filtering, sorting, mapping IDs to positions, merging
  results, validation, deduplication, JSON construction, arithmetic, data restructuring
- **LLM handles**: understanding meaning, classifying intent, extracting entities from messy text,
  grouping content by theme, summarising, resolving ambiguity

Never ask the LLM to unpack data, restructure inputs, perform arithmetic, merge lists, or apply
deterministic logic. Prepare the input in code, let the LLM reason, then process the output in code.

### 2. Minimal Input, Minimal Output

Only pass the LLM content essential to its task. Only ask it to output what you actually need.

- Strip metadata the LLM does not need for its decision
- Do not pass full objects when a formatted summary suffices
- Do not ask for fields you will discard
- If a field can be derived from the output in code, do not ask the LLM to produce it
- Every token in and out costs money and adds latency

### 3. No Contradictions

Every part of a prompt must be internally consistent. A prompt that says "process every item" in one
section and "only process new items" in another will produce unpredictable results. Before finalising
any prompt:

- Read every instruction as if you are the LLM receiving it for the first time
- Check that no two sentences give conflicting guidance
- Check that constraints do not invalidate the task description
- If the prompt has conditional or mode-specific behaviour, separate those conditions into distinct
  prompt modules rather than conditionals within a single prompt

### 4. No Assumptions

The LLM has no context beyond what you provide. Do not assume it knows:

- What your application does
- What the input format means
- What the user's intent was
- What conventions your system follows
- What should be excluded unless you say so

State everything explicitly. If the LLM needs to know that users write in shorthand, say so. If empty
input sections should be ignored, say so. If entity names may be misspelled, say so.

### 5. Leverage World Knowledge Deliberately

LLMs have extensive world knowledge — use it when the task aligns with that knowledge. Entity
recognition, PII detection, language understanding, sentiment analysis, and domain classification all
benefit from the model's training.

But be explicit about what you want the model to draw from its knowledge versus what it should derive
strictly from the input. "Extract named entities" leverages world knowledge. "Extract only entities
the user explicitly wrote" constrains it. Both are valid — be clear which you mean.

### 6. Examples Are a Deliberate Tradeoff

Few-shot examples are the industry norm and genuinely help for narrow, stable tasks — they anchor the
model on a consistent format and decision style. But examples can also over-fit: when one prompt must
span varied inputs or domains, an example drawn from one case misleads the model when it sees
another. Make the call deliberately rather than reaching for examples by default.

When in doubt, prefer precise language plus a schema over examples:

- Use precise language to describe the exact behaviour expected
- Define the output schema separately (via structured outputs or schema models)
- Describe edge cases in words, not by example
- If the LLM misinterprets, the prompt's language is often ambiguous — fix the language rather than
  patching with an example

If you do use examples, keep them representative of the full input range, not a single case. And if
you are teaching the LLM a novel format it has never seen, a single structural example of the format
(not the content) is usually justified.

## Prompt Architecture

### 7. Modular Composition

Prompts are composed from independent modules, each with a single responsibility. This mirrors how we
structure code — small, focused units that combine to create complex behaviour.

**Module types:**

| Type | Purpose | Reuse |
|------|---------|-------|
| **Context** | Describes the application, user behaviour, input format | Shared across all prompts |
| **Task** | Defines the specific extraction/classification task | One per capability |

**Composition pattern:** `{context} + {task}`

A context module written once is reused by every capability. When a prompt needs conditional or
mode-specific behaviour, factor each mode into its own module and compose it in — rather than
branching inside a single prompt. A context module is then paired with whichever task or mode module
the call requires.

### 8. Build to Scale

When writing a prompt, do not hyperfocus on the current working problem. Design for the general case:

- Will this prompt work on a tiny input and a very large one?
- Will it work across every domain of content the application handles?
- Will it work when there are few items to consider, or many?
- Will it hold up on simple inputs as well as complex ones with edge cases?

If a prompt only works for today's test case, it will break tomorrow.

### 9. Plan Before Building

Before writing any prompt:

1. **Define the task precisely** — what judgement does the LLM need to make?
2. **Define the input** — what is the minimum content needed?
3. **Define the output** — what is the minimum structure needed?
4. **Identify what code handles** — parsing, formatting, merging, validation
5. **Identify what the LLM handles** — reasoning, interpretation, classification
6. **Check for contradictions** — read the full composed prompt as the LLM will see it
7. **Consider scale** — will this work across domains, sizes, and edge cases?

Ask clarifying questions and challenge the requirements until the purpose of the prompt is clearly
understood. Do not start writing until you can articulate exactly what the LLM must decide and why.

## Prompt Writing Standards

### Context Must Be Complete

The context module must explain:

- What the application is and what it does
- Who the users are and how they write
- What the input format looks like and what each element means
- Any domain-specific conventions (shorthand, abbreviations, informal style)

The LLM reading the context module should fully understand the premise without any prior knowledge of
the application.

### Task Instructions Must Be Unambiguous

Each task prompt must answer:

- **What** the LLM is producing
- **How** to make decisions (when to split, when to merge, what counts)
- **Constraints** (what to include, what to exclude, what to prefer)
- **Edge cases** described in words (what to do with empty content, duplicates, ambiguous items)

### Set a Role

Open the system prompt with a role that focuses the LLM's behaviour and tone. Even a single sentence
makes a difference. The role should describe what the LLM is (an assistant, an analyst, a classifier)
and ground it in the application context.

### Use XML Tags for Input Structure

Use XML tags to separate distinct sections of the user message — input data, existing state, and
instructions. This reduces ambiguity when the prompt mixes multiple types of content.

Use consistent, descriptive tag names across prompts (e.g., `<existing_state>`, `<input_content>`,
`<items_to_classify>`). Markdown headers (`## Section`) are acceptable for human-readable sections
within prompt text, but XML is preferred for structured data boundaries.

### Use Declarative Language

Describe the desired end state, not the procedure. LLMs respond better to "group items into coherent
themes" than "iterate through each item and assign it to a theme."

Use definitive language — "always", "must", "never" — not vague qualifiers like "try to", "if
possible", "consider". Vague language is treated as optional.

### Separate Concerns

If a prompt handles both "what to do with new content" and "what to do with existing content," those
are two concerns. Separate them into distinct modules that are composed at call time, not interleaved
within a single instruction block.

### Context Window Positioning

For prompts with large input content:

- Place long documents and data at the top of the user message
- Place the query, instructions, or question at the bottom
- This improves response quality, especially with complex multi-document inputs

### Grounding in Quotes

For tasks that reason over long documents, instruct the LLM to quote relevant parts of the input
before making its decision. This forces the model to identify evidence before concluding, reducing
hallucination and improving accuracy.

### Structured Outputs Over Prompt-Enforced Formatting

Use the API's structured output capabilities (schema models, JSON schemas) to enforce response format.
Do not waste prompt tokens describing JSON structure — the schema does that.

The prompt should describe the **semantics** of each field (what the field means, what goes in it).
The schema enforces the **syntax** (field names, types, required fields).

### Prompt Caching

Structure prompts for optimal caching:

- Static content (context, task instructions) goes in the system prompt with cache control enabled
- Variable content (the actual input, existing state) goes in the user message
- This way the system prompt is cached across calls, reducing cost and latency significantly

### Temperature and Model Selection

- **Temperature 0** for deterministic extraction and classification tasks where consistency matters
- **Low temperature (0.1-0.3)** for tasks requiring slight variation (summarisation, creative phrasing)
- **Model selection**: use the smallest model that reliably completes the task. A small fast model for
  high-volume extraction, a larger model for tasks requiring deeper reasoning. If a smaller model fails
  despite good prompting, step up the model — do not make the prompt more complex to compensate

## Reasoning Fields

Every structured output should include a `reasoning` field where the LLM explains its decision. This
is mandatory for:

- **Output quality**: reasoning before answering improves accuracy (chain-of-thought effect)
- **Debugging**: understand why the LLM made a choice without re-running
- **Evaluation**: assess quality by reading reasoning alongside output
- **Trust**: provide transparency into AI decisions

The reasoning field is for the LLM's benefit (it improves output quality) and for the developer's
benefit (it enables debugging). It is never shown to end users.

## Evaluation

### Evaluation Requires Data

Prompt evaluation is only meaningful with a dataset of representative inputs and expected outputs.
Without data, you are guessing.

### Building the Dataset

The evaluation dataset is built incrementally, not upfront:

1. **Capture production examples** — when the system processes real inputs, log the inputs and outputs
   to your tracing tool as traces
2. **Curate from traces** — periodically review traces and select diverse examples: different domains,
   input sizes, edge cases, failure cases
3. **Annotate expected outputs** — for selected examples, define what the correct output should be
4. **Cover failure modes** — when a prompt fails in production, add that input to the dataset with the
   corrected expected output
5. **Maintain diversity** — the dataset should cover the full range of input sizes, domains, and
   shapes the application actually sees

### Evaluation Workflow

Once a dataset exists:

1. **Run the prompt** against all dataset inputs
2. **Compare outputs** to expected results — automated where possible, human review where judgement is
   needed
3. **Score** — track pass rates, precision, recall per category
4. **Iterate** — modify the prompt, re-run, compare scores
5. **Regression check** — before deploying any prompt change, verify it does not degrade performance
   on the existing dataset

### Prompt Changes Without a Dataset

When no evaluation dataset exists yet, prompt changes must be:

- Tested manually against at least 3 diverse real inputs
- Reviewed by reading the full composed prompt end-to-end for contradictions
- Verified that the output structure matches the schema
- Checked that the reasoning field explains decisions coherently
- Replayed against stored real inputs where they exist: the rows a previous stage really produced,
  not hand-written ones. Commit the inputs you use as fixtures, so the next change can replay them
- When the edit removes content from a prompt, run it both ways on the same inputs, with and without
  the content, before the content goes

This is a stopgap. Building the dataset is a priority.

## Anti-Patterns

### Never Do These

| Anti-Pattern | Why | Instead |
|-------------|-----|---------|
| Ask the LLM to parse or format data | Deterministic work, wastes tokens | Parse/format in code, pass clean input |
| Add examples to handle edge cases | Makes prompt domain-specific, brittle | Describe the edge case behaviour in words |
| Duplicate instructions across prompts | Maintenance burden, things fall out of sync | Extract into a shared context module |
| Include fields the LLM cannot meaningfully fill | Wastes output tokens, degrades quality | Only ask for fields requiring judgement |
| Use vague language ("try to", "if possible") | LLM treats as optional | Use definitive language ("always", "must", "never") |
| Mix conditional logic in one prompt | Creates contradictions | Separate into composable modules |
| Ask for reasoning AND output in same field | Contaminates the output | Use a dedicated `reasoning` field |
| Describe JSON format in prompt text | Redundant with structured output schema | Let the schema define structure |
| Pass entire objects when subset suffices | Wastes input tokens, adds noise | Format minimal input in code |
| Assume the LLM remembers prior calls | Each call is stateless | Provide all necessary context every time |
| Add complexity to prompt to compensate for model | Fragile, hard to maintain | Use a more capable model instead |
| Chain self-correction without evaluating the cost | Multiplies latency and tokens | Only chain when the quality gain is measurable |
| Add a section without re-reading the assembled prompt | The section can land where an earlier line says the request comes next | Read the composed prompt in order after every addition |
| A formatting instruction that demands a part the data may not hold | The model invents the part to satisfy the format | Make the part conditional on the data holding it |

## Pre-Prompt Checklist

Before writing or modifying any prompt, verify:

- [ ] Task is clearly defined — what judgement does the LLM make?
- [ ] Input is minimal — only essential content passed
- [ ] Output is minimal — only fields requiring LLM judgement
- [ ] All deterministic work is handled in code
- [ ] No contradictions between any parts of the composed prompt
- [ ] No assumptions — everything the LLM needs is stated explicitly
- [ ] Example use is a deliberate choice — precise language preferred when inputs vary widely
- [ ] Role is set in the system prompt
- [ ] XML tags used for structured data boundaries in input
- [ ] Modules are composable — context, task, and any mode modules are independent
- [ ] Scales across domains, sizes, and edge cases
- [ ] Structured output schema defines format, prompt defines semantics
- [ ] Reasoning field included for debugging and evaluation
- [ ] Long content placed at top, query/instructions at bottom
- [ ] Full composed prompt read end-to-end as the LLM will see it
- [ ] Prompt caching optimised (static in system prompt, variable in user message)
- [ ] Temperature set appropriately for the task
- [ ] Smallest capable model selected
- [ ] If eval dataset exists, regression check run before deployment
