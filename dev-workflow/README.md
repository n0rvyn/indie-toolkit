# dev-workflow

Cross-stack development workflow plugin for Claude Code. Provides a full plan-execute-review lifecycle with model-appropriate task routing.

## Architecture

**Opus thinks, Sonnet does, Opus reviews.** Judgment-intensive steps (planning, fixing) run in main context with Opus and full conversation history. Mechanical execution runs as a dispatched Sonnet agent. Reviews run as dispatched Opus agents for unbiased assessment.

```
run-phase (orchestrator, main context — opus)
  → write plan (main context — opus, full user intent)
  → plan-verifier agent (opus)         → verification report
  → execute-plan agent (sonnet)        → code changes + build/test results
  → feature-spec-writer agent (sonnet) → spec file
  → review agents (parallel — opus)    → consolidated findings
  → fix all issues (main context — opus: execution failures + review gaps)
  → Phase done

finalize (after all phases complete)
  → full test suite (0 fail, 0 skip)
  → cross-phase criteria regression
  → cumulative test coverage audit     → validation report
```

## Workflows

This plugin supports three primary workflows. Pick the one matching the work shape; don't mix.

### Flow A — Multi-phase / large change

For new projects, multi-feature rollouts, or refactors spanning multiple independent units.

```
write-dev-guide                          → docs/04-dev-guide/dev-guide.md (phased task tree)
  ↓ (per phase, repeat until done)
run-phase
  → write-plan         (in run-phase Step 2)
  → verify-plan        (Step 3, dispatches plan-verifier agent)
  → execute-plan       (Step 4, runs Workflow per segment with automatic progress saves and explicit review checkpoints)
  → test-changes       (Step 5, main session for Apple tests, test-runner for other projects)
  → review agents      (Step 6, parallel: ui/design/feature-reviewer when applicable)
  → feature-spec-writer (Step 6, when phase delivers user-facing feature)
  → fix issues         (Step 7, back to main context)
  ↓ (all phases done)
finalize                                 → cross-phase validation report
  ↓
finish-branch                            → merge/PR/discard
```

**When to use**: ≥ 3 independent components, ≥ 2 weeks of work, or work that needs review boundaries between conceptual units.

**When NOT to use**: single-file changes, single-feature additions, bug fixes — use Flow B or C.

### Flow B — Single feature / standalone change

For one feature, refactor, or enhancement that fits within a single review boundary.

```
(optional) brainstorm                    → clarify requirements first
write-plan                               → docs/06-plans/YYYY-MM-DD-<name>-plan.md
verify-plan                              → verification report (catches plan defects before execution)
execute-plan                             → code changes + batch state file
test-changes                             → build/test/lint report
review-before-commit                     → semantic classification + breaking-change detection + risk evidence verification
commit                                   → conventional commit
```

**When to use**: one feature, one bug class, one refactor scope.

**When NOT to use**: trivial single-line edits (just do it); work spanning multiple independent units (use Flow A).

**Review is automatic here, not optional.** `execute-plan` invokes `review-execution` on finish with `mode: advisory` — findings are presented, nothing is auto-fixed, nothing blocks, the decision stays yours. It used to be a suggestion line at the end of the output, which meant it never actually ran on this flow. Lenses are routed from the diff's shape (correctness / test-coverage / breaking-changes / root-cause-depth always; plan-vs-code because a plan is present; Apple reviewers only for the surfaces they own).

`review-before-commit` stays deliberately outside every flow — it is the manual pre-commit double-check you run when you want one, not a pipeline step.

### GitHub issues

`/issue` lists open issues. `/issue #N` reads the report and discussion. An explicit filing request checks ownership and searches open and closed issues before adding evidence or creating a new report. An explicit comment target restricts the write to that issue. [Issue evidence](references/github-issues.md) defines how to recover a failed authentication check and distinguish observations, hypotheses, proposals and approved decisions. The [read-only verifier](skills/issue/scripts/verify_write.py) uses Python 3 and `gh` to check the returned record against the submitted draft.

After a verified GitHub repair, `/fix-bug` reports the issue state and asks once if closure permission is missing. `/issue close #42 if fixed` authorizes closure after verification. Both paths check the latest discussion and read back the result. A request for a plan or status stays read-only.

Some clients send the selected skill separately from the text. Use the original request and any explicit selection confirmed by the host. A skill name in an example or an automatically loaded skill conveys no publication intent. The plugin cannot change the host's approval transcript or override a rejection.

### Flow C — Bug fix

For reported errors, unexpected behavior, build failures, or batches of issues against a verification surface.

```
fix-bug                                  → state the symptom and goal once, reproduce, repair and replay the user action and relevant state change
  ↓ (small, local fix)
  direct edit + verify
  ↓ (multi-file / architectural / replacing a design)
  write-plan with the diagnosis evidence → execute-plan + test-changes
  ↓ (optional, post-fix)
kb-collect                           → docs/09-lessons-learned/ or ~/.agents/knowledge/<category>/
```

**When to use**: error with stack trace, unexpected behavior, build/test failures, multi-issue batches.

**When NOT to use**: feature additions (use Flow B); explanation-only questions with no defect to fix (answer directly).

**Multi-issue mode**: when input is N issues against a running verification surface (API/CLI/REPL/agent), fix-bug auto-switches to loop mode — diagnoses per issue, bundles into a single plan, dispatches once.

### Skill Index by Role

Skills are categorized by how they enter the runtime. This governs `user-invocable` frontmatter and how each skill appears (or doesn't) when users type `/`.

| Role | Frontmatter | Skills |
|---|---|---|
| **Flow entry** (user types or model routes) | `user-invocable: true` | write-dev-guide, run-phase, write-plan, verify-plan, fix-bug, brainstorm, commit, review-before-commit, review-execution, finalize, finish-branch, issue, kb, crystallize, kb-collect, review-rules, handoff, fork-this, audit-tokens |
| **Inline only** (dispatched by other skills, never user-typed) | `user-invocable: false` | execute-plan, test-changes, feature-spec-writer (agent), design-analyzer (agent), reviewer agents (ui/design/feature/apple-reviewer) |
| **Long-tail / on-demand** (rarely needed, kept for the case when needed) | `user-invocable: true` | next-increment, distill-discussion, generate-bases-views, design-parity-audit (apple-dev), characterization-test (apple-dev) |
| **Guide / reference** (advisory pattern doc, not executable workflow) | should be a reference, not a skill | parallel-agents (now at references/parallel-agents.md); use EnterWorktree tool directly for worktree operations |

**Adding a new skill?** Decide its role first. Flow-entry skills must map to A/B/C or justify a new flow. Inline-only skills must have a named driver (another skill that dispatches them). Long-tail skills must have a stated trigger condition (typically "when user mentions X" or "when N commits since Y"). Guide-type entries should be reference files under `references/`, not SKILL.md files.

**Why this matters**: every SKILL.md with `user-invocable: true` consumes system-prompt bytes in every session for routing-model triggering. Adding skills indiscriminately taxes cache without proportional value. Inline-only and reference moves keep the `/` menu lean.

## Agent Dispatch Guidelines

### Explore-Intent Dispatch

When dispatching a subagent (via Agent tool) for exploration/understanding purposes, include this instruction in the dispatch prompt:

> Return your findings as:
> 1. Summary (3-5 sentences): what you found, key patterns, notable concerns
> 2. Key files (5-10): `{file_path} — {one-line relevance}`
> 3. Do NOT paste full file contents into your response.

The main context reads specific files as needed based on the returned list.

This pattern applies to "understand X" / "explore Y" dispatches. Verification agents ("verify X" / "audit Y") should continue returning inline evidence.

## Agents

| Agent | Model | Tools | Purpose |
|-------|-------|-------|---------|
| execute-plan | sonnet | Glob, Grep, Read, Write, Edit, Bash, LSP | Per-task plan executor — invoked by the execute-plan Workflow, runs one task + Verify, returns a structured result. Writes no bookkeeping files; the main agent is sole writer of the checkpoint and execution report |
| test-runner | sonnet | Glob, Grep, Read, Write, Bash | Runs build/test/lint suite, filters output to errors + summary, writes structured report |
| design-analyzer | opus | Glob, Grep, Read, Write | Multi-modal design prototype analysis (dual-channel image+code) |
| flow-tracer | opus | Glob, Grep, Read | End-to-end call chain tracing with break detection (read-only) |
| implementation-reviewer | opus | Glob, Grep, Read, Bash, Write | Plan-vs-code verification and design fidelity audit |
| plan-verifier | opus | Glob, Grep, Read, Bash, Write | Verification-first plan validation (S1/S2/U1/DF/CF/AR) |
| dev-guide-verifier | opus | Glob, Grep, Read, Bash, Write | Dev-guide quality verification (coverage, dependencies, data flow, code overlap, terms, criteria, structure) |
| feature-spec-writer | sonnet | Glob, Grep, Read, Write | Design-vs-implementation feature spec generation |
| distill-discussion-reader | sonnet | Read, Glob, Grep | Discussion file classification and structured extraction (read-only) |
| bug-diagnoser | inherit | Glob, Grep, Read, Bash | Read-only root-cause diagnosis (cause, same-cause sites, bug-vs-design verdict, or "need experiment X"). Dispatched by fix-bug when the cause is unconfirmed / at the Circling point, and by run-phase Step 7 per failure |
| change-classifier | inherit | Glob, Grep, Read, Bash, Write | Pre-commit semantic review: classify changes, breaking-change detection (Lens C checklist), proposed risk grading with trigger/consequence/evidence, report to `.claude/reviews/`. Dispatched by review-before-commit; caller verifies decisive premises before disposition |

## Skills

### Daily entry points

| Skill | Type | Description |
|-------|------|-------------|
| run-phase | orchestrator | Presents the same proposal as write-plan. Requires passing format checks before verification and segmented execution, then tests, reviews and fixes the phase. State + dev-guide parsing owned by `scripts/phase.py`, the sole writer of `.claude/dev-workflow-state.json` |
| review-execution | dispatcher | **The single review dispatcher for this marketplace.** 5 always-on lenses (correctness / test-coverage / breaking-changes / root-cause-depth / secrets-and-transport) + `implementation-reviewer` when given a plan + Apple reviewers routed by what the diff touches. Inputs: `plan_path`, `scope_files`, `mode` (`gated` \| `advisory`). Callers pass inputs, not agent lists — `run-phase` Step 6, `execute-plan`'s standalone finish, `/afk` dev-guide mode's per-phase gate and `/afk`'s terminal stop all route through it |
| fix-bug | interactive | Choose direct or independently assisted diagnosis based on evidence. Reproduce the failure, test probable causes, keep unresolved issues and carry diagnosis into plans. Replay the user's actions and relevant state changes. External actions require explicit authorization. |
| write-plan | interactive | Presents a decision-focused proposal in chat. Keeps tasks, Impact Map and verification in one execution plan when writing is authorized. Checks each versioned task for its Task Contract. |
| write-dev-guide | interactive | Writes phased dev-guide for multi-unit work |
| commit | main session (inherit) | Groups each change with its build dependencies, preserves unrelated staged work, applies scoped ignore rules and cleans up verified disposable artifacts when authorized |
| review-before-commit | interactive | Pre-commit review via `change-classifier` with main-session fallback, evidence checks and questions only for unresolved decisions. Incomplete checks stay visible. |
| issue | interactive | Read GitHub issues and comments, match existing reports, record evidence and verify writes |
| finish-branch | interactive | Test, document, merge/PR/discard |

### Advanced / internally routed capabilities

| Skill | Type | Description |
|-------|------|-------------|
| execute-plan | dispatcher | Segmented plan execution — Workflow per segment with automatic progress saves and explicit review checkpoints + cross-session resume |
| afk | setup for native `/goal` (manual entry, inherit) | Two entry points: goal mode (below) and **dev-guide mode**, which drives an already-verified, already-planned multi-phase dev-guide across phase seams — the one case goal mode does not cover; a stopped dev-guide run resumes when the user types `/afk` again (it picks up `.claude/dev-workflow-state.json` and hands back a fresh `/goal` line), and its fixed parts (resume branch, DP sweep over plans and verify-plan reports, stop rows, `**Chosen:**` write-back, stop card, goal line) live in the tested `afk/scripts/guide.py`. **Setup, not a loop** — Claude Code's own [`/goal`](https://code.claude.com/docs/en/goal) already runs the loop with an independent evaluator, so this skill does not reimplement it. It does the four things that must happen *before* the user leaves: distill `[范围]` once plus a `[目标 N]`/`[判据 N]`/`[分辨力 N]` block for **every** goal handed over (silently picking one is a defect, and all of them still fold into a single `/goal` line — `/goal` holds one goal per session); **run each judge twice with nothing changed between, on top of whatever prior readings `.claude/afk/logs/` already holds for it** (a check nobody has seen fail is not a check; a check whose own noise spans the threshold is a coin — one red reading cannot tell those apart, and every threshold carries a mechanism line naming where its headroom comes from); clear the human-required unblocks that kill unattended Apple runs (device auto-lock first — AFK *causes* the lock — then wired transport, then a real UI-test probe for the on-device trust dialog, never an xctrunner reinstall); then hand back a ready-to-paste `/goal` line whose second branch is an **artifact** (a `## 终止：` section in the run log), never a turn count — an intention-shaped escape clause gets refused, and only the user can `/goal clear`. Routes by two write-it-down tests, not by judgment: end state writable + route known → the plan pipeline; end state writable + route unknown → here; end state not writable → the user stays. Two mechanical gates during the run — a done-claim carries freshly-run raw output (which is also what the transcript-only evaluator needs), and no prose hand-back once the model already holds a view |
| self-pacing | pointer stub | A pointer to `/afk` dev-guide mode, which absorbed the one case this skill covered: driving an already-verified multi-phase dev-guide across phase seams. `afk/DESIGN-dev-guide-mode.md` holds the moved invariants. `phase` / one-plan requests route to `/execute-plan` instead |
| test-changes | dispatcher | Runs scoped Apple tests in the main session on an authorized destination. Other projects use the test-runner agent. |
| brainstorm | interactive | Explore ideas and trade-offs at the requested depth |
| design-decision | interactive | Trade-off analysis with essential/accidental complexity |
| review-rules | main session | On request, assess [rule candidates](references/rule-candidates.md). Changes require explicit decisions. |
| handoff | main session (inherit) | Session-end entry with a scoped, evidence-led workspace tidy review (recommendations only; protects baselines, unfinished work and uncertain artifacts; no cleanup hook/script): on 'handoff' writes a handoff with relative paths for the next session or collaborator; on 'handoff or done' decides between that and closing with nothing to hand off (dirty tree or any open item → handoff). Both user-driven branches use the `kb-collect` screen and pass qualifying findings one at a time with the original save instructions. The callee `/afk` invokes at **every** stop (its only handoff outlet), where the lesson screen is skipped; in dev-guide mode the card is written by `guide.py card`, not this skill. **Not forked** — `context: fork` was dropped in `2ea667f`, and a fork would break both consumers: a forked agent cannot see the live session, and it runs in the background so the doc would not exist on disk before the calling turn ends |
| generate-design-prompt | interactive | Cross-platform design tool prompt generation (iOS/macOS → Stitch DSL; Web → Figma placeholder); supports initial and refinement modes |
| understand-design | dispatcher | Dual-channel design prototype analysis, token extraction, platform translation |
| verify-plan | dispatcher | Dispatches plan-verifier and retains the full report. After a proposal, surfaces the verdict and material changes or open choices. |
| next-increment | interactive | Proposes 3-5 archetype-diverse next-step candidates for mature codebases, writes mini-spec for chosen one |
| write-feature-spec | dispatcher | Gathers context, dispatches feature-spec-writer agent |
| audit-tokens | fork (sonnet) | Multi-dimensional Claude Code token consumption analysis with self-contained HTML report; auto cost-posture recommendations; auto-invokes its own scripts/diagnose.py for root-cause attribution |
| fork-this | fork (sonnet) | Mid-session orthogonal split: when topic A's discussion surfaces problem B, generate minimal seed prompt for B in a new session WITHOUT polluting current A context |
| crystallize | interactive | Save authorized decisions directly, respecting review requests and unresolved choices |
| kb-collect | main session (inherit) | Keep verified, new, reusable findings. Check both stores, save when authorized, report project Git status and distinguish corrections from replacements. |
| kb | fork (sonnet) | Search project and shared knowledge together. Check titles, keywords and text in both languages, confirm matches by reading, follow replacements and flag platform version changes. |
| distill-discussion | interactive | Extract structured outputs (crystals, lessons) from raw discussion files |
| generate-bases-views | interactive | Generate Obsidian Bases (.base) views over crystals, lessons, and vault notes |
| finalize | interactive | Cross-phase validation: full test suite, acceptance criteria regression, cumulative coverage audit |

## Hooks

| Event | Script | Purpose |
|-------|--------|---------|
| UserPromptSubmit, PostToolUse, PostToolUseFailure | kb-recall.py | Checks prompts, diagnostics and API calls in Bash, Read and Grep results. Filters common transcript records and quoted fixtures. Suppresses repeat paths within a session. Claude Code reports tool failures separately. |
| Stop | unfinished-work.py | Requests one more pass when a reply defers work, explicitly leaves the task unfinished, recommends further investigation after failed acceptance, or retracts a recommendation while reporting an unresolved issue. Separates explicit task lists and respects status-only and pause signals in the reply. |
| SessionStart | check-workflow-state.sh | Detects in-progress phase, prompts resume |
| PreToolUse | rule-review.py | Flags unsourced restrictions in instructions and project records. Codex blocks the write with guidance to cite the source, record observations or use rule candidates. Claude Code asks for review. Checks common edits, patches and shell writes. Distinguishes simple print-only examples, historical observations and discussion questions from instructions. Candidate files stay inert. Lexical detection cannot verify approvals or resolve dynamically constructed scripts. |
| PreToolUse | bug-fix-gate.py | Claude Code checks the first matching edit after explicit `/fix-bug` for either a complete `[预期]` line or Current / Expected pair. Codex `apply_patch` and Codex transcripts rely on the skill instructions. |
| PreToolUse (Bash) | [git-backup/hook.py](hooks/git-backup/README.md) | Saves recoverable local snapshots before supported Git restore, path checkout, hard reset and clean commands. Python 3.11+. |
| PreToolUse (Bash, `git *`) | scan-secrets.sh | Intercepts git commit (incl. `git -C <path> commit`, `--git-dir`, `cd <dir> && git commit`), blocks if secrets detected in the target repo's staged content |
| PreToolUse (Edit / Write / MultiEdit / NotebookEdit, Bash) | guard-state-file.py | Denies hand writes of `.claude/dev-workflow-state.json` / `.yml` — file-tool edits, and shell writes (`>`, `tee`, `sed -i`, `cp`/`mv` onto it, interpreter one-liners); `phase.py` is the only writer |

### Completion check

The Stop command checks only the latest assistant message, in Chinese or English. It reads no transcript, writes no state and returns a fixed continuation instruction. It asks the assistant to honor the latest user request, finish independent authorized work, keep genuine blockers visible and avoid repeating external actions. A continuation grants no permissions.

This bilingual phrase check asks for review, not automatic execution. The extra sign-off checks skip messages with recognized blockers or status-only requests. A failed test, pending check or withdrawn recommendation alone is insufficient. A status-only request absent from the reply is invisible to this hook. It skips common quoted examples, common same-clause blockers and a Stop retry already in progress. It cannot detect silent omissions or retract text already displayed. A missed exception can trigger an extra review. Run `python3 -B dev-workflow/hooks/tests/test_unfinished_work.py` from the repository root to test the registered command. After updating the plugin, review the new Stop command in Codex Settings → Hooks or /hooks. Editing the checkout alone leaves the installed plugin unchanged.

### Local knowledge lookup

Use `/kb` to look up prior work and `/kb-collect` to evaluate, deduplicate and save a verified finding. The search skill and the non-blocking hook share [kb_search.py](scripts/kb_search.py). Both read the current project and the shared store directly. Newly saved Markdown participates on the next search. No external service, index build or additional model call is required by the hook.

The hook sends up to two matching references per event to the current conversation. Metadata includes title, path and available project, date and version fields. The host sends this context to its model. Body text stays out of the hint. Verify the source against current conditions. Broken replacements stay visible to manual lookup only. Session deduplication uses empty hashed markers in the system temporary directory.

Automatic lookup samples bounded text and favors specific identifiers, diagnostics and combinations of uncommon terms. Generic queries, synonyms and large logs can miss. Use `/kb` for deeper bilingual lookup. To inspect candidates locally run `python3 -I -B /path/to/dev-workflow/scripts/kb_search.py -- "query"` from the project. Run `python3 -B dev-workflow/hooks/tests/test_kb_recall.py` from the toolkit checkout for regression coverage.

After updating, check hook trust in Codex and verify delivery in both hosts. The four Swift checks from the legacy standalone `kb-tripwire.py` now live in apple-dev. Keeping that registration alongside the updated Apple plugin can duplicate hints.

### Git recovery and KB location

The plugin owns Git Backup again. Use the [recovery guide](hooks/git-backup/README.md) to verify the active registration and export snapshots. A previous standalone `backup-before-checkout.py` can duplicate backups when both registrations run.

New shared lessons live in `~/.agents/knowledge/`. Before upgrading an existing installation, migrate the old shared knowledge folder with its untracked notes and preserve a compatibility link while older clients still write there. Project lessons remain in `docs/09-lessons-learned/`.

> **2026-09-05 迁出记录，Git 备份现已回归插件。** 九个 hook 移到了 `~/.claude/hooks/`（注册改在 `settings.json`）：
> `backup-before-checkout.py` / `nudge-named-source.py` / `design-sync-guard.py` / `kb-tripwire.py` /
> `cost-hint.sh`（原 `suggest-agent-dispatch.sh`） / `suggest-read-routing.sh` / `verify-agent-output.py` /
> `lint-claude-md.py` / `check-repeated-edit.py`。
>
> 判据是**规则源在哪**：这九个执行的都是全局 `~/.claude/CLAUDE.md` 里定义的规则（成本路由 / Read 路由 /
> 用户原文指定的信息源 / sub-agent 报告是 claim 不是 fact / 开局先查知识库 / Claude Design 访问 /
> `git checkout` 前备份 / Edit 前陈述预期），或以全局 CLAUDE.md 本身为作用对象（`lint-claude-md` 扫的是
> 这台机器上**所有** plugin 的 skill 目录），不是本插件任何 skill 的规则。
>
> 当时留下的四个反过来——各自绑着本插件的 skill 或状态文件：`bug-fix-gate` ↔ `/fix-bug` 模板、
> `check-workflow-state` 与 `guard-state-file` ↔ `dev-workflow-state.json`（后者 2026-09-24 随 `phase.py` 新增）、
> `scan-secrets` ↔ `/commit` 流程（且失效代价是密钥泄漏，不为归属整洁去动它）。


## Workflow State

`run-phase` persists progress to `.claude/dev-workflow-state.json` via `run-phase/scripts/phase.py` — the sole reader/writer, and the sole dev-guide parser, shared by `finalize`, `execute-plan`, `review-before-commit` and `/afk` dev-guide mode (legacy `.yml` is auto-migrated via `phase.py migrate` on first encounter), enabling cross-session resume. The SessionStart hook detects this file (through `phase.py status --hook`) and prompts the user to continue.

## Design Principles

- **Opus thinks, Sonnet does, Opus reviews** — model routing based on task type, not context conservation
- Bug fix, plan verification, and design decision skills use universal methodology (value domain tracing, reverse reasoning, entry point uniqueness, complexity analysis) that works across tech stacks
- UI design choices use [design guidance](references/refactoring-ui-distilled.md). Rendered views use [the per-view rubric](references/refactoring-ui.md#part-b--auditable-metrics-per-view-checklist).
- iOS-specific checks (Design Token consistency, Swift concurrency) are provided by the `apple-dev` plugin's references
- Review agents run in separate contexts for unbiased assessment; writing tasks run in main context to benefit from full conversation history

## Companion commands

After installing, run `/less-permission-prompts` (built into Claude Code 2.1.111+) to scan your recent transcripts and generate a read-only Bash/MCP allowlist tailored to your usage — reduces permission prompts when running this plugin's dispatchers.
