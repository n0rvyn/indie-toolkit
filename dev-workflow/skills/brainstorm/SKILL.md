---
name: brainstorm
description: "Explore ideas, alternatives and trade-offs when the user asks to brainstorm, compare directions, or work through an unresolved design. Follow the requested scope and format. Skip for a settled design ready to build, a factual code question, or an execution plan."
effort: low
---

# Brainstorm

Start with the decision or ideas the user wants. If they ask for ten ranked directions, give ten and explain the ranking. If one approach clearly fits, explain why. Match the depth to the stakes. An ideas request alone does not authorize edits, implementation or a persistent design.

## Ground the answer

Use the conversation, supplied examples and settled constraints. For claims about existing behavior inspect the relevant source, rendering or logs. Reuse project terminology from `docs/02-architecture/ubiquitous-language.md` when available. Consult `dev-workflow:kb` when a relevant past decision or failure would change the advice.

When the request is clear, answer directly. If an unresolved choice changes the result, ask only about that choice, with a recommendation and its trade-offs. Group related questions when useful. For exploratory work, state assumptions and show how different answers affect the options. Leave undecided product behavior to the user. Use `../../references/grill-protocol.md` for an explicitly requested deep interview.

## Compare and decide

Compare viable directions against the same criteria. Show the effect on a real user or workflow, important costs, risks, and evidence that would change your recommendation. Use visual examples for visual decisions. Distinguish candidates, rejected options and accepted decisions. Respect requested review stops. Continue already authorized work without another recap or approval round once the material choices are settled.

For visual UI alternatives, consult [the pre-design workflow](../../references/refactoring-ui-distilled.md#section-a-pre-design-workflow) and the sections on hierarchy or spacing as relevant. Keep the approved scope and project design system.

## When saving a design

Save only when requested or authorized by the active workflow. A requested list of ideas stays a list of candidates, even when written to disk. Use the user's destination when specified. For an approved design feeding project planning, use `docs/06-plans/YYYY-MM-DD-<topic>-design.md` with this frontmatter:

```yaml
---
type: design
status: active
tags: [topic]
refs: []
---
```

Use relevant tags and actual source references. Record the goal, scope and trade-offs. For user-facing designs preserve the sections consumed by planning and verification:

```markdown
## User Journeys

### Journey: [Name]
1. User [action] → sees [result]
2. User [action] → [component] responds with [behavior]
3. ...
```

**UX Assertions**

Structured, verifiable assertions. Each captures one specific behavioral expectation with a concrete verification method. These are checkpoints that the plan-verifier uses to validate plan faithfulness.

```markdown
## UX Assertions

| ID | Assertion | Verification |
|----|-----------|-------------|
| UX-001 | [Behavioral expectation in user's language] | [Component or path, action and expected result] |
| UX-002 | ... | ... |
```

Keep stable sequential UX IDs. Describe observable outcomes and name components or code paths for plan review. Where behavior needs a running app, include the action and expected result. Source inspection alone cannot prove runtime behavior.

Include `## Visual Design Decisions` for settled hierarchy, density, spacing, colors and appearances. Use the project's design system. Mark unresolved choices separately. If the user requests a prototype prompt, use `/generate-design-prompt`. When authorized to persist decision history, use `dev-workflow:crystallize` without reopening settled choices.
