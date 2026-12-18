---
name: review-before-commit
description: "Use when the user says 'review changes', 'review-before-commit', '审查变更', '检查改动', '提交前审查', 'pre-commit review', or wants a semantic review of uncommitted changes before committing. Classifies changes into enhancements, fixes, refactors, and removals; explains what each does; detects breaking changes; and flags risks interactively. Not when: user only wants to commit (use commit skill); user wants to fix a bug (use fix-bug); user wants multi-lens deep review covering correctness / test-coverage / breaking-changes / depth (use review-execution — that one dispatches 5 always-on lenses plus reviewers routed by the diff, this one is a single semantic classification pass)."
user-invocable: true
argument-hint: "[path or empty — optional path scopes review to matching files]"
allowed-tools: Read Glob Grep WebSearch WebFetch Bash(git diff:*, git status:*, git log:*, grep:*, wc:*, find:*, ls:*, mkdir:*, python3:*, date:*, git rev-parse:*) AskUserQuestion Agent Write(*/.claude/reviews/*) Edit(*/.claude/reviews/*)
effort: high
---

<!-- cost-posture: the main model also owns full review when dispatch fails. -->

## Input

Trigger this skill when:
- User says "review changes", "review-before-commit", "审查变更", "检查改动", "提交前审查", "pre-commit review"
- User wants to understand what uncommitted changes do before committing
- User wants a safety check before pushing

If user provides a path argument: scope review to matching files (pass it to the agent as `Path scope`; it appends `-- <path>` to every git diff command).

On trigger:
1. Run `git status` to confirm changes exist
2. If no uncommitted changes (unstaged + staged both empty): inform user and stop
3. If changes exist, proceed to Step 1

## Process

### Step 1: Resolve Inputs (inline)

Normally `dev-workflow:change-classifier` performs classification without seeing the conversation. Resolve these inputs for either review path:

1. **Repo root**: `git rev-parse --show-toplevel`.
2. **Change source** from the `git status` above: `staged`, `unstaged`, or `mixed`.
3. **Path scope**: the user's path argument, or none.
4. **Plan file** (Task Contract Awareness): if the current session references a plan file, use its absolute path. Otherwise run `python3 ${CLAUDE_PLUGIN_ROOT}/skills/run-phase/scripts/phase.py status`; if it reports `exists:true` with a non-null `state.plan_file`, use that. Otherwise `none`. A plan that exists only in this conversation is lost unless you pass its path here.
5. **Timestamp**: `date +%Y-%m-%d-%H%M%S`.
6. **Verification context**: pass any user-supplied evidence paths, official sources, constraints or prior corrections relevant to the risks. The agent cannot recover these from conversation history.

### Step 2: Dispatch change-classifier

Call the Agent tool with `subagent_type: "dev-workflow:change-classifier"` and a prompt containing:

```
Repo root: <absolute path>
Path scope: <path or none>
Change source: staged | unstaged | mixed
Plan file: <absolute path or none>
Lens C source: ${CLAUDE_PLUGIN_ROOT}/skills/review-execution/review.workflow.js
Timestamp: <YYYY-MM-DD-HHmmss>
Verification context: <relevant evidence paths, sources and constraints, or none>
```

The agent applies the mechanical 200-line depth rule, classifies change groups (enhancement / fix / refactor / removal), runs breaking-change detection (review-execution's Lens C checklist plus residual-caller grep), compares against the plan's Impact Map, grades risks, and writes `.claude/reviews/review-before-commit-{timestamp}.md`. It returns a `## Change Classifier Result` block with `Status`, `Report`, `Depth strategy`, `Totals`, `Counts`, `Contract comparison`, `Breaking-change check`, `Breaking changes`, a `### Risks` table (`id | severity | description | recommendation`) and `### Verdict`.

**If dispatch is unavailable, fails, times out, or returns incomplete output**, disclose the failed delegation and take over in the main session. Read `${CLAUDE_PLUGIN_ROOT}/agents/change-classifier.md` and apply the same scope, depth, classification, plan comparison, breaking-change checks, risk grading and report format. Validate partial work against the actual diff. Write a separate report if a late agent could overwrite it. Identify the reviewer. Preserve explicit requirements for independent review. If required checks cannot be completed, name the missing evidence and report an incomplete review without a clean verdict or commit handoff.

If the return says `Breaking-change check: NOT RUN (...)`, repeat that line verbatim in the summary — breaking changes were not checked, which is not the same as none found.

### Step 2.5: Verify Risk Evidence (inline)

Read the report and `${CLAUDE_SKILL_DIR}/references/risk-evidence.md`. The classifier's findings are proposals. Verify every proposed high/medium risk's decisive premise before asking the user to accept it; also check any platform or policy premise used to claim a breaking change. Re-read the cited code and affected consumer, and use a safe focused check where it distinguishes failure from an unsupported inference. This is targeted verification, not another full diff review.

For evolving platform capabilities, limits or policies, read the current official documentation and record its URL, relevant version/date and what it actually establishes. Repository rules and old probes are evidence about their own scope, not proof of current platform incompatibility. If the agent could not access an official source, use the available browsing tools here. A failed first access is not a finding about the platform; try a supported alternative within authorization.

Update the existing report with a verification entry for each checked risk: stable risk ID, `file:line`, risk kind, trigger condition, concrete consequence, evidence/source, verification status, and proposed → final severity with reason. Use `confirmed`, `unverified` or `contradicted`. Correct or retract unsupported claims while preserving the original proposal and the reason for the change. A confirmed local-rule violation remains visible as such. Do not automatically demote every finding: retain high/medium severity where demonstrated impact warrants it.

Use the verified report for the Risks table, totals, breaking-change count and verdict. Retain evidence-supported breaking changes; correct an unsupported detection and record why. Never erase or turn `Breaking-change check: NOT RUN (...)` into a clean result.

When a decisive premise remains unverified after available safe checks, keep its proposed severity and the missing evidence in the report. Exclude it from acceptance choices: the user cannot verify a factual claim by acknowledging it. Report the incomplete check and the smallest missing input if user intervention is actually required. Do not report a clean verdict while material verification remains incomplete; continue independent checks and show any confirmed risks normally.

### Step 3: Interactive Risk Confirmation

Apply explicit instructions already given for confirmed risks. Record those decisions without asking again. An authorized repair can proceed within scope when it requires no new product or safety decision. Permission to commit alone does not authorize repairs or risk acceptance. Ask only about confirmed high/medium risks that still require a user decision. Keep informational, contradicted and unverified findings in the report without acceptance questions.

Collect undecided confirmed risks with final severity `high` or `medium` (up to four per prompt, highest severity first. Keep the rest open in the report until resolved). Explain the kind, trigger and consequence in plain language, with the supporting evidence available in the report.

If any remain, present them in a **single** AskUserQuestion call with one question per risk. Use a shared header like "Risk audit" and multiSelect: false for each question:

```
Question: "#{N} [{severity}] {description}"
Options:
- "Fix now" — pause review, fix the issue, then re-run review
- "Acknowledged (intentional)" — mark as acknowledged, proceed
- "Ignore for now" — leave in report, continue
```

After receiving answers, update the `Resolution` column of the report file named in `Report:` (Edit):
- "Fix now" risks: mark as "→ Fix required" in report
- "Acknowledged (intentional)" risks: mark as "Acknowledged — intentional"
- "Ignore for now" risks: leave as-is in report

For “Fix now” or an already authorized fix, return control to the caller to repair, verify and re-review the updated diff in this turn. Reuse decisions only where evidence and impact remain unchanged. Continue independent authorized work while other decisions are pending.

## Output Format

After completing the review, present a compact summary to the user. Take change counts and classification from the completed classification; take risk counts, breaking changes and verdict from the verified report:

```
Pre-commit review complete.

Changes: {N} files, +{A} -{D} lines
Enhancements: {N} | Fixes: {N} | Refactors: {N} | Removals: {N}

Risks: {N} (🔴 {high} / 🟡 {medium} / 🟢 {info})
Breaking changes: {N}

Report: .claude/reviews/review-before-commit-{timestamp}.md
Verdict: ✅ Clean / ⚠️ {N} risks need attention / ❌ {N} breaking changes
```

If verification is incomplete, add `Verification incomplete: <risk IDs and missing evidence>` and use a warning verdict. Separate confirmed risks from unverified proposals; do not count unverified proposals as confirmed faults.

Return the verified report to the caller. A review-only request ends here. For an explicitly authorized commit after a complete review with no unresolved blockers, the caller should invoke `dev-workflow:commit` without asking again.

## Edge Cases

**No changes:** Inform user: "Nothing to review — working tree and staging area are clean."

**Only staged / only unstaged / mixed changes:** pass the matching `Change source`; the reviewer examines that source and labels groups by source when mixed.

**Binary files, huge diffs (>2000 lines), no extractable symbols:** handled inside `change-classifier` (size-only listing; at most 10 deep-dived files; "Breaking change check skipped — no extractable symbols").

**Merge commits in progress:** If `git status` shows merge conflict state, inform user: "Merge in progress — resolve conflicts before reviewing."

## Rules

- **Classify once, verify before disposition.** Use the same classifier contract for delegated and inline work. Check decisive evidence before final grading.
- **Report is durable.** The reviewer writes the full report to `.claude/reviews/`; the caller records evidence verification, final risk grading and resolutions there. Source files and staging remain untouched.
- **Resolve material risks.** Hold affected changes until confirmed material risks have a disposition. Missing factual evidence cannot be resolved through user acceptance.
- **Pure review, no commit.** This skill does not commit, does not suggest commit messages, does not group for commit. That's the `commit` skill's job.

## Completion Criteria

- Classification completed by the agent or the main reviewer, with the same checks and durable report under `.claude/reviews/`
- Decisive premises for proposed high/medium risks checked; final grading and verification evidence recorded, with incomplete checks explicitly named
- Confirmed high/medium risks resolved from existing instructions or the user’s decision. Unverified claims stay outside acceptance choices.
- Summary displayed to user
