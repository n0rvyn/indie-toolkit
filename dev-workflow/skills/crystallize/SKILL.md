---
name: crystallize
description: "Use when asked to save settled decisions, crystallize a discussion, or record decisions for planning. Respect preview-only requests. Extracts the decision history from the current conversation into a persistent crystal file that /write-plan and plan-verifier consume. Not when: extracting a postmortem after a fixed bug or completed task — use collect-lesson instead."
effort: medium
---

## Core Principle

This skill **distills what the user has already decided**. It does not surface new candidate decisions, propose AI-perceived structure, or ask the user to evaluate AI inferences. The crystal file must contain only user-traceable content.

**Test for any step, field, or future amendment**: does this let the user lock in a settled conclusion, or does it ask the user to process AI-generated material? If the latter, it does not belong here.

**Unsettled details** stay out of the record. Ask about an inference only if it changes the meaning of a decision the user wants recorded. Include linkages and rejection boundaries only when the user established them.

**Why this matters**: this file is consumed by `/write-plan` and `/verify-plan` without sub-section discrimination — any AI inference left in the file gets treated as a settled decision downstream. Keeping the file 100% user-traceable preserves the integrity of the entire planning pipeline. Any future amendment that adds an AI-generation step (e.g., "AI suggests N more decisions for user review") violates this principle and should be rejected.

## Overview

Extracts settled decisions from the current conversation into a persistent file (`docs/11-crystals/`). This creates a structured, machine-readable record of what was decided and why, consumed by plan writing and verification steps.

## When to Use

- After a `brainstorm` or `design-decision` session that involved trade-offs, rejected alternatives, or changed assumptions
- Before `/write-plan` when the conversation contains decisions that the plan must respect
- Before `/handoff` when decisions from this session need to survive into the next session
- Any time the user says "lock this", "crystallize", "record these decisions"

## Process

### Step 1: Decision Source Identification

Scan the current conversation context for decision signals.

**High-signal sources** (must process if present):
- `brainstorm` output — design document paths, UX Assertions, approach selections
- `design-decision` output — comparison tables with user's selection
- Explicit user decision statements — "用 X 方案", "不要 Y", "选 A", "go with", "let's do", "decided on"
- Revert/rollback events — user requested revert of changes, with the categories of change that were reverted (e.g., "font changes", "layout restructure", "feature removal"). Record only the stated scope of a revert. Reverting one change does not exclude a whole category.

**Medium-signal sources** (less explicit but still real — extract into the same fields as high-signal; the Decision traceability rule below excludes AI inferences):
- AI proposals that the user modified ("originally proposed X → user changed to Y")
- Explicitly rejected alternatives. An unselected option can still be open.
- User-stated constraints ("必须兼容 Z", "不能用 W", "must support", "can't use")

Also search for source context to populate the `## Source Context` section:
- Design doc: search `docs/06-plans/*-design.md` for the most relevant file
- Design analysis: search `docs/06-plans/*-design-analysis.md` for the most relevant file

If no decision signals are found in the conversation, inform the user:

> No significant decisions detected in this session. Crystallization is not needed. If you believe decisions were made, describe them and I'll record them.

Exit without creating a file.

### Step 2: Structured Extraction

Extract from identified signals and assemble into the following structure:

```markdown
---
type: crystal
status: active
tags: [{topic keywords from Discussion Points}]
refs: [{design doc path, design analysis path from Source Context}]
---

# Decision Crystal: {topic}

Date: YYYY-MM-DD

## Initial Idea
{User's original statement with noise removed — preserve the original content and wording.
Only clean up: filler words, repetitions, off-topic tangents, speech-recognition typos.
Do NOT rewrite, do NOT summarize. If the user spoke in Chinese, keep Chinese.}

## Discussion Points
1. **{Point A}**: Initial assumption was {X}, discovered {Y} (code evidence / user feedback), decided {Z}
2. **{Point B}**: {same structure}

## Rejected Alternatives
- **{Alternative name}**: Rejected because — {specific reason}.
- **{Alternative name}**: Rejected because — {specific reason}. Rejection scope: {scope}; does NOT reject {what remains valid}. {append the Rejection scope clause ONLY when the user explicitly distinguished it}

## Decisions (machine-readable)
- [D-001] {clear conclusion in imperative form, traceable to user's words}
- [D-002] {clear conclusion} (linked: D-003 — {relationship description, only if user-stated})
- [D-003] {clear conclusion}

## Constraints
- {Constraints that emerged from the discussion}

## Scope Boundaries
- IN: {item from user's explicit request — quote or paraphrase user's words}
- IN: {item}
- OUT: {item user explicitly excluded, or exact change explicitly reverted}
- OUT: {item}

## Source Context
- Design doc: {path or "none"}
- Design analysis: {path or "none"}
- Key files discussed: {path list}
```

**Extraction rules**:
- **Initial Idea is denoising, not summarizing**: preserve the user's original content and phrasing. Only clean noise (filler, repetition, tangents). AI must not rephrase — rephrasing introduces interpretation bias that gets permanently baked into the crystal.
- **Decision traceability**: Each `[D-xxx]` must be decidable (a plan can be checked against it) AND traceable to a specific user statement. For each D-xxx, the AI must be able to point to the user's words that led to it. If the AI cannot quote or closely paraphrase the user, it is an AI inference — **do NOT enter it into the file** (not as a D-xxx, not as a separate sub-section, not anywhere). Only user-accepted decisions become D-xxx entries.
- **Decision relationships**: Record `(linked: D-006 — {reason})` ONLY when the user explicitly stated the linkage ("A and B should be in the same module", "if A is strict enough, B is unnecessary"). If the linkage is AI-perceived but not user-stated, omit it. Do not split user-linked decisions into independent items without preserving the linkage.
- Do not record pure implementation details (naming, variable splitting); only record decisions that affect deliverables and behavior
- **Rejected Alternative precision**: Required format: `**{Alternative name}**: Rejected because — {reason}`. Optional: append `Rejection scope: {scope}; does NOT reject {what remains valid}` ONLY when the user explicitly distinguished what remains valid (e.g., user said "I'm rejecting the whole Method C design, but Bash fine-grained management as a direction is still open"). Do not infer the rejection boundary; if the user did not distinguish, write only the reason. Record the rejected item at the granularity the user actually rejected — if the user rejected a whole approach, do not split into component rejections; if the user rejected only a specific design within an approach, do not inflate to rejecting the approach.
- **Timeline awareness**: Use Phase headers (e.g., "Phase A: before X discovery", "Phase B: after X discovery") in Discussion Points ONLY when the user explicitly stated a pivot ("我之前想 X，后来发现 Y，现在改成 Z"). Do not auto-detect turning points — most discussions do not have phases, and AI-detected phases manufacture narrative structure the user has to verify. If user-stated phases exist, Rejected Alternatives may note which phase they belong to.
- **Discussion Point fidelity**: Discussion Points must show the pivot (from X to Z), not just the final conclusion. When the user provides concrete examples, routing rules, flow descriptions, or specific scenarios to illustrate a decision, preserve the essential detail in the Discussion Point — do not abstract "微信A triggers, report_to is A, deliver_to is B, approval goes to A" into "end-to-end verification needed."
- **Frontmatter fields:** `type` is always `crystal`. `status` is always `active`. `tags` — derive 2-4 keywords from the Discussion Points topics and Decisions content. `refs` — list the design doc and design analysis paths from Source Context (omit entries that are "none").
- **Scope Boundaries** distinguish user-authorized work from AI inference. IN items must trace to user's words (direct quote or close paraphrase). OUT items come from: explicit user exclusion ("不要改 X"), the specific changes the user explicitly reverted, or user-stated constraints. If the user did not explicitly authorize an item, it is NOT an IN item — do not infer scope from design docs or AI analysis. If the conversation produced no explicit scope signals (no user-stated items to include or exclude), omit the `## Scope Boundaries` section entirely.

### Step 3: Check scope and authorization

- A request to save, lock or crystallize the decisions, or an authorized workflow that includes this record, is sufficient. Save settled decisions directly. Do not require a second approval of your transcription.
- If the user wants a preview or review first, present the draft and wait. A discussion, a plan request or agreement with a design alone does not authorize a separate file.
- If two statements conflict, honor a clear later correction. Otherwise ask only about material ambiguity. Save independent authorized content when separable and identify any omissions. Never infer acceptance from silence.
- If nothing was decided, say so. Do not manufacture a crystal from candidate ideas.

### Step 4: Save

Write to `docs/11-crystals/YYYY-MM-DD-{topic}-crystal.md`.

If the `docs/11-crystals/` directory does not exist, create it.

`{topic}` source:
- If a brainstorm design document exists: extract from the design document filename (e.g., `feature-sync-design.md` → `feature-sync`)
- If no design document: infer a short topic keyword from the Discussion Points

If the target filename already exists, insert a sequence number before the `-crystal` suffix: `YYYY-MM-DD-{topic}-2-crystal.md`, `-3-crystal.md`, etc. This keeps the `-crystal.md` suffix intact for consumer glob patterns (`*-crystal.md`).

### Step 5: Verify

Read back the saved file. Check the decision IDs, sources, scope and exclusions against the user's words. Report its path and any outstanding ambiguity. Continue any already authorized work. A saved record alone does not authorize planning or execution.
