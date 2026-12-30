# indie-toolkit

继续 app-marketing 插件开发时，**新会话第一件事：读 docs/06-plans/HANDOFF-2026-12-20-2111.md**（仅本机，如有）。

继续审计 `self-pacing` 或 `distill-discussion` 时，先读本机 `docs/06-plans/HANDOFF-*.md` 中最新的相关交接（如有）。其他任务跳过。

Multi-plugin monorepo for Claude Code plugins, published to the `indie-toolkit` marketplace.

## Suggestion Hygiene (Anti-Fabrication Rule)

When closing out a response with a "next step" suggestion or follow-up plan:

**禁止**: 引用不存在的工作流入口。常见违例：
- "下一个 session 跑 /run-phase" — 没有 dev-guide 时禁止
- "继续执行计划" — 没有已写的 plan 文件时禁止
- "下一阶段" — 没有 phased dev-guide 时禁止
- "按既定流程" — 当流程并不存在时禁止

**自检**: 发出每一条 suggestion 前问：「我是否在引用一个具体存在的文件/状态机/已运行的 skill？」回答"我以为有"或"应该有"= 禁止发送。

**Why:** 主上下文 Claude 反复出现"凭空发明工作流"模式。这与全局 CLAUDE.md 的「未读不评 / 先验证再结论」是同一类失败的运行时表现。

**How to apply:** 在每次 response 结尾的"下一步"建议前停顿，对照已知 artifact 列表（plan file / dev-guide / state file / running task）。无对应 artifact → suggestion 改写为"如果你想 X，可以 ..."（条件式），不是"我建议下一步 Y"（断言式）。

## Skill Cost Posture

**Authoritative rule + classification**: `skill-master/skills/plugin-master/cost-posture.md`

1. Small models only for lookup work (search, read logs/output, CLI wrappers), and only through `context: fork` or an agent definition.
2. Everything else — judgment, synthesis, orchestration, anything that writes code or files — stays on the main model: no `model:` pin.
3. Every skill/agent pins `effort:` to what its task needs (low lookup · medium writing · high review/verify/bugfix · xhigh autonomous). The pin overrides session `/effort` in both directions on purpose. Probed 2026-09-26: agent / forked skill / typed `/skill` honor it; an inline skill auto-invoked by Claude does **not** (turn keeps session effort) — see cost-posture.md. When quality or cost is off, change `effort` before changing the model.

**Never write an inline `model:` (without `context: fork`).** Probed on CC 2.1.281 (2026-09-24): it switches only when the user types `/skill`, never when Claude auto-invokes the skill; inline `haiku` did not switch at all. 16 such pins were removed on 2026-09-24. Evidence: `~/.claude/knowledge/platform-constraints/2026-09-24-inline-skill-model-switches-only-on-typed.md`.

**Why the old "~20× a Sonnet turn" rule is gone**: at current list prices Opus 5.5 vs Sonnet 5 is 2× on input/output and equal on cache reads; over 60 days all Sonnet/Haiku downgrades together saved ~1.4% of spend. The real win in `execute-plan` came from pinning its Workflow **agents** to sonnet, not the skill.

**When this rule fires:**

- **Creating a new skill/agent**: `skill-master:plugin-master` Step 2a.5 checks the posture.
- **Auditing**: `skill-master:plugin-reviewer` Dimension 7.5 flags inline pins, small models on judgment/writing work, and lookup skills that should be forked.
- **Refactoring an existing skill**: if you change what a skill *does*, re-classify.

**Operating principles**: see `dev-workflow/skills/audit-tokens/SKILL.md §Principles` for the two governance rules (enhance-not-break; recover-unwarranted-cost-only).

## Refactor Closure (跨 skill 改动收尾)

改一个 skill 的对外契约（谁调它、传什么、返回什么）时，两条硬规则：

**1. 断言旧行为的 eval，会给新 bug 放行。**

改 SKILL.md 之前，先 grep 一遍 `*/eval.md` 和 `*/evals/**`（`claude plugin eval` 用例的 grader）里有没有断言旧行为的条目。实证 2026-09-04：`execute-plan/SKILL.md:128` 从 `Suggest implementation-reviewer` 改成真调用，而 `execute-plan/eval.md:17` 断言的正是 `Output suggests implementation-reviewer` —— **那条 eval 会绿着放行刚被修掉的缺陷**。测试写的是旧行为时，它从守卫变成帮凶。

**自检**：我改的这个行为，有没有哪个 eval.md 或 `evals/` 用例正在断言它的反面？

**2. 「改完了」是 grep 出来的，不是想出来的。**

同一次改动里，我先凭印象说「全套关联的都弄完了」，用户追问后 grep 出 **6 处漏网**（另一个 skill 保留着自己的 agent 清单、两个 eval.md、README、两处 checklist）。

**动作**：声明收尾前跑一遍 `python3 .claude/skills/call-graph/scripts/call_graph.py --plugin <name>`（本地工具，`.claude/` 未纳入版本控制），核对新边出现、旧边消失；再 grep 一次被改行为的关键词。**⚠️ 静态图只能证明「边接对了」，证明不了运行时行为对** —— 契约类改动仍需一次真实运行。

**3. 靠段落名跨环节传数据的，加一个检查器。**

`reviewer agent → review-execution → run-phase` 这条链现在中间一跳走 schema：`review.workflow.js` 用 `agent(prompt, {schema})` dispatch 每个 reviewer，必填字段对应该 reviewer 的契约字段，漏一个 StructuredOutput 直接拒收并重试——这一跳不再是散文。仍未在运行时校验的是**字段名**：`review.workflow.js` 里 `CONTRACT` 这个单一常量的 heading 是否还和各 producer agent 的 **Return** 块一致，以及 run-phase / afk 等消费端引用的 `passthrough['<agentType>'].<field>` 是否命中 CONTRACT 里真实存在的字段。2026-09-04 一天之内断了两次：一次是 agent 只返回计数而 dispatcher 承诺逐字透传，一次是 `gated` 把交回内容截断成 must-fix。两次都没有测试发现，因为没有测试。

`python3 dev-workflow/skills/review-execution/scripts/test_contract.py`（tracked，随插件发布）核对这三件事：producer 的 Return 块含有 CONTRACT 要求的每个 heading；消费端每处 `passthrough[...].field` 引用命中 CONTRACT 里的真实字段；run-phase/SKILL.md 对 run-phase 实际消费的每个字段至少引用一次——**零引用必须报红，不许报「干净」**（`check_section_contract.py:100-104` 记录过更早那次「查出零个、报告干净」的失败）。本地工具 `.claude/skills/call-graph/scripts/check_section_contract.py` 已被这条测试**取代**，现在只是转调它（旧的按 heading 核对的逻辑保留在 `legacy_main()`，SKILL.md 不再按 heading 派发后，那段逻辑必然报红）。

⚠️ **这条链在本仓能测到 reviewer 这一端，run-phase 那一端测不到**：「哪个 diff 派哪个 Apple reviewer」由 `review-execution/scripts/route.py` 计算，`test_route.py` 用临时 git 仓库覆盖。Apple reviewer 真的被派出、字段真的回来，**不需要真 Apple 项目**：在 scratchpad 建一个临时 git 仓库，放 `Package.swift` + 一个已提交的 `*View.swift`，改它、再加一个未跟踪的新 View，先跑 `route.py --root <tmp>` 确认 `apple_reviewers` 非空，再用仓库里的绝对路径真跑一次 `review.workflow.js`，看 `status.ok` 与各 `passthrough` 字段（2026-09-24 实跑：ui / design / feature 三个 reviewer 的字段全部到达，`contract_warnings` 为空）。**测不到的是 run-phase 在一个真 Phase 里读这些字段**——那要真项目。

## Plugin Evals（`claude plugin eval`）

规则正本：`skill-master/skills/plugin-master/eval-rules.md`（随插件发布，下游仓库同样生效）。调研与实测记录：`docs/99-references/claude-plugin-eval.md`。

要点：每个插件一个 `evals/`，按 `evals/<skill>/<case>/` 分组；每个 skill 两边都存在（`skills/<skill>/eval.md` 与 `evals/<skill>/`），没内容的一边留一句说明，原因只认 `cross-plugin` / `interactive` / `workflow-tool` / `host-env` 四类；同一条断言只放一处；`evals/` 随插件发布，`*/evals/results/` 已 gitignore；只在本地按需跑，不进 CI；写完用例先跑 `--max-cost-usd 0` 加载校验（$0）。新建插件直接按此布局；已有 skill 在下次修改时迁移。

## 退役记录（`docs/12-retired/`）

**做新 skill 之前，先 `grep` 一遍 `docs/12-retired/`。** 十有八九以前做过 —— 里面记的是「当初为什么做、后来为什么不要了、再做要哪里不一样」，这些从 git log 重建不出来。

**退掉一个 skill 之前，先写记录，再删目录。** 顺序反了就写不出来了：理由只在当轮的上下文里，目录一没，剩下的只有 diff。

形态判据（2026-09-04 从九次退役里归纳，全文在该目录 README）：只读检查 → `review-execution` 下的一个 lens；生成/写入 → 保留 skill；读一份参考再复述 → reference，挂进 `apple-swift-context` 的 Topic Router。**大多数「死掉的 skill」不是内容不好，是形态选错了。**

## Plugin Lifecycle

### When Creating a New Plugin

> **Exception — Claude Design host plugins:** A plugin that runs *inside Claude Design* (not Claude Code) — currently `design-handoff/` — is intentionally **NOT** added to `marketplace.json`, **NOT** added to `auto-version.yml` (`ALL_PLUGINS` + `paths`), and **NOT** added to `release-plugin.yml`. It is vendored into the repo only for raw-URL distribution to Claude Design's contract pipeline. See `design-handoff/README.md` § "Why in repo but NOT in marketplace". Do **NOT** "fix" its absence from these files — the absence is deliberate. (The steps below apply only to real Claude Code plugins.)

1. **Create plugin directory** with `.claude-plugin/plugin.json`
2. **Add to `marketplace.json`**: add entry with `name`, `source`, `description`, `version`, `category`, `tags`
3. **Add to `.github/workflows/auto-version.yml`**:
   - Add plugin directory path to the `on.push.paths` list
   - Add plugin name to the `ALL_PLUGINS` array in the `push` branch of the sentinel discriminator (indie-toolkit native path only; downstream callers pass their own `plugins` input)
4. **Add to `.github/workflows/release-plugin.yml`**:
   - Add plugin name to the `target.options` list under `workflow_dispatch`
   - Add plugin name to `PLUGINS_WHEN_ALL_STR` in the `workflow_dispatch` branch of the sentinel discriminator (indie-toolkit native path only)
5. **Create plugin README** at `plugins/*/README.md`
6. **Update root `README.md`**: add plugin to the plugins table

### When Updating a Plugin

1. **Update plugin README**: ensure description, skills, agents, and architecture are current
2. **Update root `README.md`**: sync any description or metadata changes to the plugins table
3. **Update `marketplace.json`**: sync description and tags if changed

Version bumps happen automatically via `.github/workflows/auto-version.yml` (conventional commit based) or `.github/workflows/release-plugin.yml` (manual trigger).

## Shared Reusable Workflows

`.github/workflows/auto-version.yml` and `release-plugin.yml` both support invocation from downstream repos via `workflow_call`. Downstream repos (ops-toolkit, personal-os, etc.) should use a thin 5-line caller file.

### Pin Strategy

Downstream repos must pin to a specific tag, not `@main`:
- Recommended: `@workflows/v1` (mutable major version, picks up non-breaking changes within v1)
- Strict: `@<sha>` or `@workflows/v1.0.0` (if immutable patch tags are introduced in the future)

### Input Contracts

Read `on.workflow_call.inputs` in `.github/workflows/auto-version.yml` and `release-plugin.yml` — that is the authoritative contract (names, types, required flags, defaults).

### Upgrade Impact

Changing internal implementation without touching inputs contract → no downstream impact (v1 patch).
Adding input with default → no downstream impact (v1 minor).
Removing/renaming input or changing default behavior → breaking, requires `workflows/v2`, downstream must migrate manually.

## Commit Message Convention

本仓使用 [Conventional Commits](https://www.conventionalcommits.org/) 配合 auto-version workflow 实现 semver 自动 bump。

**权威规范**：`dev-workflow/skills/commit/references/conventional-commits.md`（推荐通过 `/commit` skill 创建 commit，自动保证规范）。

**核心 type → bump 映射**：
- `feat` → minor | `fix` / `refactor` / `perf` / `chore` / `docs` / `test` → patch | 任意 type 加 `!`（如 `fix!`、`chore(api)!`）或 body 含 `BREAKING CHANGE` → major
- BREAKING `!` 必须在 scope 括号**后**：`feat(pkos)!:` 正确，`feat!(pkos):` 错误（后者静默 fallback 到 patch）

**Scope**：使用 plugin 名（如 `feat(dev-workflow):`），跨 plugin 用 `chore(release):` 或 `docs:`。


## 区域约束（revert 后提取）

- ⛔ 不动：为 xcodebuild / swift 跑测试另建 runner 脚本、锁、function hook 这类基础设施（2026-09-23 revert，解除需用户明确说可以改）。现有做法是 reference 加规则里的一行命令，以及已有的经典守卫 `xcodebuild-guard.py`。背景见 `docs/12-retired/xcb-runner.md`
- 来源：session_01LgDSGegJDwseq7ma1SM9pK 用户原话「全不要了，把这个skill也销了；skill里面有啥reference里面没有的内容，补足（如果double确认有用）。为了省那点token浪费这么多精力测试、开发、eval，我觉得不值。」
