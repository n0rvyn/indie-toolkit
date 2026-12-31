# Apple Dev Plugin

Complete iOS/macOS/iPadOS development workflow plugin.

For App Store and TestFlight builds, project-kickoff includes encryption declaration guidance in Apple project instructions. The asc-listing readiness checklist covers [the archived Info.plist and App Encryption Documentation](skills/asc-listing/references/asc-fields-guide.md) in section 8.

## Self-Contained

This plugin is fully self-contained and does not depend on `vabole/apple-skills`. All external vendor content has been absorbed into `references/external/`. If you previously installed the `apple-skills` plugin, you may uninstall it:

```bash
claude plugin uninstall apple-skills@apple-skills
```

## Install

```bash
/plugin install apple-dev@indie-toolkit
```

## Daily entry points

| Skill | Trigger | Description |
|-------|---------|-------------|
| project-kickoff | New Apple app requests or `/project-kickoff` | New project feasibility + requirements (any platform; iOS/macOS also gets full Apple-native init). Mechanism-dependent ideas also get a domain-literature check that can halt the flow |
| design-parity-audit | `/design-parity-audit` | Compare an external design with existing iOS code and report gaps for planning |
| asc-submit-preview | `/asc-submit-preview` | App Review Guidelines pre-check |
| asc-listing | `/asc-listing` | ASC guidance and full draft execution, scoped metadata, Mac and iOS screenshots, iOS Header and Search Results placement, authenticated readback and App Review correspondence |
| aso-research | `/aso-research` | App Store and Mac App Store buyer research, Apple Ads demand, platform-filtered competition, keyword allocation and conversion tests |

## Called by dev-workflow

These capabilities are usually called by dev-workflow after a plan, phase, or changed surface makes them relevant.

> **2026-09-04**: nine skills were retired (five reference-loader shells, `sync-design-md`, `validate-design-tokens`, plus `code-audit` and `audit-finishing-touches` whose unique checks moved into `/review-execution` and `design-reviewer`), and `fetch-swift-api-updates` moved to this repo's local `.claude/skills/`. Their reference content is unchanged and reachable through `apple-swift-context`'s Topic Router. Reasons, and what to do differently if you rebuild one, are in `docs/12-retired/`.

| Skill | Preferred caller | Description |
|-------|------------------|-------------|
| app-support-entries | New/feature/fix/release Apple app work | Shared checklist intake/closeout; kickoff-generated instruction reference |
| apple-swift-context | Swift/iOS/macOS work (invoked by another skill) | Reads common and task-specific rules before the first Swift edit |
| render-preview | run-phase visual step | 渲染 SwiftUI #Preview 成 PNG（RenderPreview 主 + axe/swiftui-render 无头 fallback） |

## Full Capability Inventory (14)

> **Cross-plugin handoff (2026-05-26)**: design prompt generation (formerly `generate-stitch-prompts`) was merged into `dev-workflow:generate-design-prompt` with platform routing (iOS/macOS → Stitch DSL, Web → Figma, generic → Figma). `project-kickoff` cross-calls it for the Stitch step.

| Skill | Route | Description |
|-------|---------|-------------|
| apple-swift-context | Called by fix-bug | Reads the applicable rule bodies before edits, including when the caller follows the skill inline |
| characterization-test | internal route | Behavior-locking tests before refactoring |
| asc-submit-preview | `/asc-submit-preview` | App Review Guidelines pre-check |
| asc-listing | `/asc-listing` | ASC guidance and full draft execution, scoped metadata, Mac and iOS screenshots, iOS Header and Search Results placement, authenticated readback and App Review correspondence |
| aso-research | `/aso-research` | App Store and Mac App Store buyer research, Apple Ads demand, platform-filtered competition, keyword allocation and conversion tests |
| generate-design-system | internal route | Generate SwiftUI design system from tokens |
| design-parity-audit | `/design-parity-audit` | Compare an external design with existing iOS code and report gaps for planning |
| project-kickoff | New Apple app requests or `/project-kickoff` | New project feasibility + requirements (any platform; iOS/macOS also gets full Apple-native init). Mechanism-dependent ideas also get a domain-literature check that can halt the flow |
| render-preview | run-phase (visual step) | 渲染 SwiftUI #Preview 成 PNG（RenderPreview 主 + axe/swiftui-render 无头 fallback） |
| swiftui-visual-audit | Visual review | Inspect requested screens or a whole SwiftUI app, report visual findings and coverage |
| mac-app-shot | run-phase (visual step) | 单窗截图 + 驱动（CoreGraphics 点击/键盘） + edit→rebuild→relaunch 循环，sandboxed view ImageRenderer fallback |

## Agents (7)

| Agent | Description |
|-------|-------------|
| apple-reviewer | Code review for iOS/macOS Swift projects |
| ui-reviewer | UI + UX compliance review (fresh context) |
| design-reviewer | Visual quality review (fresh context) |
| feature-reviewer | Product completeness review (fresh context) |
| app-review-auditor | App Store rejection-risk audit: `mode=guidelines` (1–5 + 5.1.x privacy table) for asc-submit-preview / asc-listing Mode B, `mode=claims` (store copy ↔ code anchors) for asc-listing Step 3.5 |
| design-parity-auditor | Runs design detectors and audits a saved Claude Design handoff vs the iOS code; returns matrices, gap list, proposed waivers for the user (design-parity-audit) |
| render-auditor | Scores batches of captured PNGs against refactoring-ui Part B; returns severity-tagged gaps per View × appearance (optional batch review for swiftui-visual-audit) |

## Hooks

| Hook | Event | Purpose |
|------|-------|---------|
| protect-pbxproj | PreToolUse | Protects `.pbxproj` files and `.xcworkspace` directories and their contents. Documentation such as `project.pbxproj.md` remains editable. |
| xcodebuild-guard | PreToolUse (Bash) | Gates `xcodebuild` invocations against the destination / concurrency SOP; denies via `exit 0` + `permissionDecision: deny` JSON, not a non-zero exit. Also asks before killing device/simulator services under a running test. It also asks before restarting CoreDeviceService / remotepairingd / remoted while an iPhone is reachable only over Wi-Fi: the tunnel would be rebuilt on Wi-Fi, and on China-region iPhones UI tests then fail with code 74 |
| swift-rule-detectors | PreToolUse (apply_patch\|Edit\|Write\|MultiEdit) | Delivers the matching section of `references/apple-swift-rules.md` at write time, keyed on what is being written (container-width intent, test framework & placement, control-shape consistency, orientation locking). Checks defaulted let properties, file-level test filters, UI test imports and LazyVStack accessibility. Non-blocking hints once per session per check. Partial edits can lack surrounding scope |
| cache-device-udid | PreToolUse (Bash) | xcodebuild-guard refreshes hardware UDIDs on devicectl list devices or direct shell cache reads. Reuses results for 60 seconds. Check connectivity before testing. |
| protect-preview | PreToolUse | Asks for confirmation when an Edit/Write/MultiEdit would reduce a Swift file's `#Preview`/`PreviewProvider` count (fail-open; never hard-blocks) |
| check-xcode-docs | SessionStart | Detects Xcode AI documentation changes and notifies in session header (silent if Xcode not installed) |
| cache-booted-sim | SessionStart | Caches the booted iOS Simulator's runtime version to `~/.claude/.booted-sim-cache`, keeping the slow `simctl` call off the per-WebSearch hot path (silent if no sim booted) |
| nudge-apple-version | PostToolUse (WebSearch/WebFetch) | When researching Apple-platform topics on the web in an Apple project, injects the project's iOS deployment target + booted-sim version (as `additionalContext`, right as results land) and nudges toward on-device reproduction over citing version-stale web sources. Soft non-blocking nudge; gated on Apple project + Apple-keyword query, with a 10-min cooldown. PostToolUse because non-blocking context injection is unavailable on PreToolUse |

## References (18)

> Three were previously absent from this index and are load-bearing: `design-contract-schema.md`
> (the authority for spacing scale / token drift thresholds / same-suffix layout, cited by both reviewers),
> `design-parity-templates.md`, and `xcode-mcp-setup.md`.

Platform-specific sections are tagged with `platform: iOS` or `platform: macOS`. Sections without a tag apply to both platforms.

| File | Content |
|------|---------|
| apple-swift-rules.md | Swift rules, [SwiftUI checklist](references/apple-swift-rules.md#swiftui-correctness-checklist-vendored-from-vaboleapple-skillsios-dev) and [topic index](references/apple-swift-rules.md#topic-router-local-references) for design, review, testing and framework guides |
| apple-ui-checklist.md | UI code compliance checklist (iOS + macOS sections) |
| ui-design-principles.md | Professional UI design principles |
| apple-hig-design-tokens.md | Parameterizable design token system |
| swift-coding-standards.md | Swift naming, code organization and concurrency checks by target configuration |
| swiftdata-guide.md | SwiftData best practices |
| testing-guide.md | Unit test, UI test, TDD |
| profiling-guide.md | OSSignposter, MetricKit, XCTMetric, anti-patterns, Instruments |
| xc-ui-test-guide.md | Advanced XCUITest (flow tests, network stub, snapshot, a11y, CI) |
| localization-guide.md | String Catalogs, pluralization |
| app-review-guidelines.md | Apple App Review Guidelines |
| macos-distribution-guide.md | Notarization, sandboxing, Sparkle |
| swift-api-changes-ios18.md | iOS 18 / WWDC 2024 APIs |
| swift-api-changes-ios26.md | iOS 26 / WWDC 2025 APIs |

## External Vendored References

The following references are vendored from [vabole/apple-skills](https://github.com/vabole/apple-skills) v1.0.10 (MIT License, Copyright 2026 Ilia Abolhasani, vendored 2026-05-14). Full attribution manifest: `references/external/ATTRIBUTION.md`

| Path | Source skill | Content |
|------|-------------|---------|
| `references/external/ios-liquid-glass/` | `skills/ios-liquid-glass/` | 17 files: Liquid Glass API reference, design principles, token patterns |
| `references/external/hig/` | `skills/hig/` | 5 files: HIG layout, typography, color, materials, accessibility |
| `references/external/swiftui-ui-patterns/` | `skills/guide-swiftui-ui-patterns/` | 38 files: SwiftUI UI patterns with Page Object, wait strategy, state holder patterns |
| `references/external/swiftui-view-refactor.md` | `skills/guide-swiftui-view-refactor/` | SwiftUI view refactoring patterns |
| `references/external/swiftui-performance-audit.md` | `skills/guide-swiftui-performance-audit/` | SwiftUI runtime performance audit guide |
| `references/external/swiftui-api/` | `skills/swiftui/` | 13 files: SwiftUI API reference (state, binding, observation, environment, navigation, sheet, list, scroll, chart, form, textfield, picker) |
| `references/external/swift-concurrency-api/` | `skills/swift-concurrency/` | 7 files: Swift Concurrency API reference |
| `references/external/swift-concurrency-patterns.md` | `skills/guide-swift-concurrency/` | Swift Concurrency patterns and best practices |
| `references/external/swift-testing-api/` | `skills/swift-testing/` | 7 files: Swift Testing API reference |
| `references/external/swift-testing-patterns.md` | `skills/guide-swift-testing/` | Swift Testing patterns and agent guidance |
| `references/external/swiftdata-api/` | `skills/swiftdata/` | 4 files: SwiftData API reference |
| `references/external/tipkit/` | `skills/tipkit/` | TipKit API reference |
| `references/external/widgetkit/` | `skills/widgetkit/` | WidgetKit API reference |
| `references/external/usernotifications/` | `skills/usernotifications/` | UserNotifications API reference |
| `references/external/photosui/` | `skills/photosui/` | PhotosUI API reference |
| `references/external/macos-spm-packaging.md` | `skills/guide-macos-spm-packaging/` | macOS SPM packaging guide |
| `references/external/simulator-cheatsheet.md` | `skills/simulator-utils/` | Simulator command cheatsheet |
| `references/external/ios-design-consultant.md` | `skills/ios-design-consultant/` | iOS Design Consultant — Liquid Glass UX |
| `references/external/swiftui-animations.md` | `skills/guide-swiftui-animations/` | SwiftUI animations guide |
| `references/external/swiftui-charts.md` | `skills/guide-swiftui-charts/` | SwiftUI Charts guide |
| `references/aso-guide.md` | `skills/apple-aso/` | ASO (App Store Optimization) guide |
