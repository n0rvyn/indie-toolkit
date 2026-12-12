---
name: verify-plan
description: "Use when a plan has been written and needs validation before execution, or the user says 'verify plan', 'check the plan', 'review the plan', 'validate plan', '检查计划', '验证计划'. VERIFY-ONLY — does not execute the plan; invoke execute-plan separately. Applies Verification-First method with falsifiable error candidates, failure reverse reasoning, optional Design Token consistency checks, Design Faithfulness anchoring, and Architecture Review. Not when: code already executed — run /review-execution with plan_path (it dispatches implementation-reviewer as a lens; the agent itself is not user-invocable). Not when: plan does not yet exist — use write-plan first."
user-invocable: true
effort: medium
---

## Overview

This skill dispatches the `dev-workflow:plan-verifier` agent to validate an implementation plan in a separate context so it starts with a fresh, unbiased perspective.

**Mode:** VERIFY-ONLY. The verifier records findings under `.claude/reviews/`. The caller records revisions, decisions and the verdict in the plan as authorized. Do not edit source or start execution. Technical approval grants no user authorization.

**Optional flag: `--fast`**
When passed: use Sonnet instead of Opus for verification.
Appropriate for plans with < 5 tasks or simple single-concern changes.
Default (no flag): Opus for thorough verification.

## Process

### Step 1: Gather Context

Collect the following before dispatching:

1. **Plan file path** — identify from:
   - Most recent `write-plan` output in conversation
   - User-specified path
   - Search `docs/06-plans/*-plan.md` for recent plan files
2. **Design doc path** — check the plan header for a `Design doc:` reference; if none, set to "none"
3. **Design analysis path** — check the plan header for a `Design analysis:` reference; if none, search `docs/06-plans/*-design-analysis.md`; if none found, set to "none"
4. **Crystal file path** — resolve in this order:
   - If the plan header has a `Crystal file:` reference → use that path
   - Else search `docs/11-crystals/*-crystal.md`: if exactly 1 file → use it automatically
   - If multiple files → ask the user which one applies
   - If no files → set to "none"
5. **Bug diagnosis value** — read the plan header's `**Bug diagnosis:**` field verbatim. Three possible shapes: (a) `not applicable` → pass through as `not applicable`; (b) inline structured bundle → pass through verbatim; (c) `see .claude/bug-diagnosis-{slug}.md` path reference → pass through the path string (plan-verifier opens the file itself per its Inputs item 7). Do not interpret or summarize the field — let plan-verifier's BD strategy parse it.
6. **Project root** — current working directory

If the plan file path is unclear, ask the user.

### Step 1.5: Retrieve Error Patterns (via `dev-workflow:kb`)

After collecting plan and design doc paths, extract technical keywords from the plan (framework names, API names, component names found in the plan file) and search for known error patterns:

1. Invoke `dev-workflow:kb` skill via the Skill tool with the technical keywords as the query. The kb skill searches `~/.claude/knowledge/` (categories: api-misuse / api-usage / architecture / bug-postmortem / data-research / platform-constraints / workflow) for error patterns and lessons related to the plan's technologies.
2. If results are returned: collect them as `retrieved_context` — a compact list of (source_path, section, content preview) for each hit
3. If the kb skill returns no matches, or the knowledge directory is empty: set `retrieved_context` to empty and continue

### Step 2: Dispatch Agent

Use the Agent tool to launch the `dev-workflow:plan-verifier` agent:
- Default (no --fast): add `model: "opus"` to the Agent tool call
- With --fast flag: add `model: "sonnet"` to the Agent tool call

Note: must explicitly set model to ensure the agent uses the intended model regardless of parent session configuration.

Before dispatching, extract any **previously resolved decisions** from the plan file:
- Search the plan's `## Decisions` section for entries with `**Chosen:**` (not just `**Recommendation:**`)
- Build a summary list: `DP-xxx: Title → User chose Option {A|B|C}`
- If no resolved decisions exist, set to "none"

Structure the task prompt as:

```
Verify this implementation plan:

Plan file: {path}
Design doc: {path or "none"}
Design analysis: {path or "none"}
Crystal file: {path or "none"}
Bug diagnosis: {verbatim value from plan header **Bug diagnosis:** field, or "not applicable"}
Project root: {path}

Previously resolved decisions (do not re-ask these):
{List of "DP-xxx: Title → Chosen Option X" or "none"}

Retrieved error patterns and lessons (from knowledge base):
{retrieved_context — one entry per line, or "none" if empty}

Out-of-scope archive (read before generating any DP):
{project_root}/dev-workflow/.out-of-scope/  (contains rejected ideas — see README.md inside for format)
```

### Step 3: Present Results

When the agent completes:

1. Check the agent's return for a `Report:` path. If present, read the report file.
   - If the agent was truncated (no `Report:` in return): search `.claude/reviews/plan-verifier-*.md` for the most recent file. If found with `**Status:** in-progress`, the agent was truncated — use the partial results and note: "⚠️ Verifier was truncated. Partial results below — some strategies may not have run."
2. Keep the complete report, verdict, advisories and decision records for the caller. When the proposal was already shown, give the verdict and only new findings, changes or outstanding choices that affect the decision or acceptance. Say what changes for the user and why. With no material change, a short verdict suffices. For standalone review, give enough context to understand the finding. Keep implementation details in the linked report.
3. Report the verdict. The verdict is mechanical — zero **blocking** findings means approved; advisory findings never block (see plan-verifier's `Verdict rule`):
   - **Approved** — flag consequential advisories as non-blocking. Leave the full list in the report. Do not re-dispatch the verifier to clear advisories.
   - **Must revise** — explain each blocker and its consequence. Apply only authorized revisions to the plan. Keep new choices open for item 5. **One verification round per plan: do not re-dispatch by default.** Re-verify only when the user asks, or when the revision changed the plan's structure (tasks added or removed, a different architecture). A structural rewrite is effectively a new plan. Measured across 57 plans before this rule: each round cost ~$5 / 18 min, 2.7 rounds per plan on average, and only 13 plans ever reached `Approved`. The verdict rarely converged, and at least 15 of the 40 plans still at `must-revise` were executed anyway, so repeated rounds bought little.
   - ⛔ Do not treat an advisory item as a reason to revise, and do not ask the user to adjudicate one before proceeding. Prior to this rule the verifier returned `must-revise` on 54 of 63 runs with **zero** approvals in 30 days, and every run ended by the orchestrator overriding it — which is what made the verdict meaningless.
4. Treat any new scope, behavior or material trade-off as a proposal for the user to decide before adopting it. Preserve settled decisions.
5. **Decision Points:** Check the agent's return for `Decisions:` count.
   - If Decisions > 0:
     - First time this session: Read `${CLAUDE_PLUGIN_ROOT}/references/decision-points.md`
     - Apply the rules with parameters:
       - Source file: the verification report
       - Mode: `mixed`
       - Recording: `default`
6. After task edits rerun `python3 "${CLAUDE_PLUGIN_ROOT}/skills/write-plan/scripts/lint_plan.py" <plan-file>` and resolve format errors before handoff. Follow Step 4 for approved plans.

### Step 4: Mark Verified

When the plan is approved:

1. Append a verification marker to the end of the plan file:

```markdown

---
## Verification
- **Verdict:** Approved
- **Date:** {YYYY-MM-DD}
- **Advisories:** {N, carried not fixed — one line each; or `none`}
```

2. Return the verdict and report path to the caller. Respect its approval boundary.

## Completion Criteria

- Plan file has `## Verification` section with `Verdict: Approved` appended, plus the `Advisories:` line (`none` is a valid value)
- Or: `Must revise` with every blocking item revised in the plan and shown to the user (append `Verdict: Revised` plus the list of items addressed); or the user chose to proceed with items still open (verdict noted as "partial")
