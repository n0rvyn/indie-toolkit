---
name: apple-swift-context
description: "Internal lookup for Apple development rules. Called explicitly by dev-workflow:fix-bug for Swift and Apple repairs. Read the common and task-specific rules before editing. File patterns alone do not trigger this skill."
compatibility: Requires macOS and Xcode
user-invocable: false
model: sonnet
context: fork
agent: Explore
paths: ["**/*.swift", "**/Package.swift", "**/*.xcodeproj/**", "**/*.xcworkspace/**"]
effort: low
---

## Purpose

Read the rules for the current task from [apple-swift-rules.md](../../references/apple-swift-rules.md) in the same plugin as this skill. Resolve all reference paths from that plugin.

## App 常规入口维护

每次本人 iOS / macOS App 开发或 issue 修复，从实际加载的插件包读取 [App 反馈与关于入口](../../references/app-support-entries.md)，先检查本项目已有记录并登记缺项，随发版处理。此检查不自动授权 UI/行为改动。

For an Apple app task, return the support-entry check status/reference to the main caller, including unresolved implementation items. The discoverable main-context entry is `apple-dev:app-support-entries`; the forked loader is not a guaranteed auto-trigger or executable gate. Do not claim a checklist check happened merely because its reference exists.

## Section-Targeted Reading Process

### Step 1: Identify relevant sections

Find the `<!-- section:` markers in `apple-swift-rules.md`. They locate sections. Only the text under each heading supplies the rules.

### Step 2: Match sections to current task

From the current task description, identify which keyword sets are relevant:

| Task involves | Read section(s) |
|---|---|
| Running builds, checking errors | Build-Check-Fix Cycle |
| Physical iOS/iPadOS XCTest, orientation or test cleanup | `xc-ui-test-guide.md` section 0 (always before device launch/state change and at closeout) |
| Any Swift code (always apply) | 通用约束 |
| async/await, actors, isolation, @MainActor, @Observable, @Model, Sendable | Swift 6 并发原则 |
| Existing foregroundColor calls | .foregroundColor 迁移策略 |
| Creating new UI, layout changes | iOS UI 规则（分层生效） |
| New triggers, data paths, schedulers | 计划阶段架构审查（条件触发） |
| Plan with ≥3 file changes | 计划自检（M&M 测试） |
| Writing a plan | 计划编写原则 |
| Starting execution of a plan | 计划执行原则 |
| Interruption during execution | 计划执行中断处理（必须遵守） |
| User reported a behavior bug | 错误修复原则 |
| Deleting code or variables | 删除代码原则, 死代码/未接入代码处置原则 |
| Working with iOS 18 APIs (@Entry, Tab, MeshGradient, @Previewable) | swift-api-changes-ios18 |
| Working with iOS 26 APIs (glassEffect, FoundationModels) | swift-api-changes-ios26 |
| Seeing deprecation warnings in Xcode | swift-api-changes-ios18 (migration) |
| Using TabView | swift-api-changes-ios18 → TabView Architecture |
| Adding LLM/AI features | swift-api-changes-ios26 → Foundation Models |
| Working with iOS 27 APIs (PKStrokeRecognizer, MetricManager, StateReporting, ContentBuilder) | swift-api-changes-ios27 |
| App fails to launch on iOS 27 / scene life cycle migration | swift-api-changes-ios27 → UIKit |
| Reading any device sensor (光照/气压/磁场/运动/深度/UWB/NFC), or asking "能不能拿到某个物理量" | device-sensor-apis |
| Which Info.plist usage key or entitlement a capability needs | device-sensor-apis → SensorPermissionKeys / SensorGateLadder |
| Enumerating what an API surface offers from local SDK headers | device-sensor-apis → SDKVersionBoundsWhatYouSee |
| Deciding whether an API is available on a platform (any `API_AVAILABLE` / `API_UNAVAILABLE` question) | device-sensor-apis → AvailabilityByCompiler |
| Anything on Apple Watch / watchOS (sensor, HealthKit, complication, workout) | watchos-sensor-apis |
| "这个功能能在表上后台跑多久", WKExtendedRuntimeSession, HKWorkoutSession, 连续采样 | watchos-sensor-apis → WatchSessionBudget |
| High-rate motion on Watch, CMBatchedSensorManager, 800 Hz | watchos-sensor-apis → WatchBatchedSensor |
| Water depth / dive / CMWaterSubmersionManager / Shallow Depth and Pressure | watchos-sensor-apis → WatchSubmersion |
| Digital Crown, double tap, WKHapticType, wrist location, always-on | watchos-sensor-apis → WatchInputOutput |
| "表上有没有 X"（camera, Vision, Speech, NFC, BLE peripheral, BGTaskScheduler） | watchos-sensor-apis → WatchAbsentFrameworks |
| Which Apple Watch model has which sensor | watchos-sensor-apis → WatchModelMatrix |
| Working with watchOS 27 APIs (Vision on Watch, FoundationModels on Watch, HKWorkoutZoneGroup) | watchos-sensor-apis → WatchOS27Delta |
| macOS window, WindowGroup, MenuBarExtra, Settings scene | macOS Window Management |
| macOS menu, commands, CommandMenu, toolbar customization | macOS Menu & Toolbar |
| Keyboard shortcut on macOS, keyboardShortcut | macOS Keyboard Shortcuts |
| NSViewRepresentable, macOS SwiftUI, pasteboard, onHover | macOS SwiftUI Patterns |
| macOS distribution, notarization, Developer ID | macos-distribution-guide |
| macOS sandbox, entitlements, file access permissions | macos-distribution-guide → Sandboxing & Entitlements |
| macOS auto-update, Sparkle | macos-distribution-guide → Auto-Update |

### Step 2.5: Platform-aware section filtering

Section markers may include a `platform:` attribute (e.g., `platform: iOS`, `platform: macOS`). Sections without a `platform:` tag apply to all platforms (shared).

Use the project target and the matched topics in Step 2. Keep shared sections plus matching sections for the relevant platforms (for example, iOS and watchOS for a Watch app with an iPhone companion). For shared tasks alone, read only the matching shared sections.

⚠️ **watchOS is not a subset of iOS.** Never answer a watchOS question from `platform: iOS` sections: the same
framework has different availability, different permission keys, and different background rules on the two
platforms. `device-sensor-apis.md` is iOS-scoped by its own first line; `watchos-sensor-apis.md` is the
watchOS counterpart. The one section that applies to **both** is `AvailabilityByCompiler` (untagged) —
platform availability is decided by `swiftc -typecheck`, never by reading `API_AVAILABLE` annotations.

### Step 3: Read only the matched sections

For Swift work, read the body of `通用约束` and each applicable section before returning guidance or making the first edit. Include `错误修复原则` for behavior fixes. For broad Swift work start with `通用约束` and `Swift 6 并发原则`.

Read up to the next section marker or `##` heading. For linked guides, read the matching subsection. Reuse bodies already read for this task.

### Step 4: Return the applicable rules

Give the caller the selected section names and the constraints that affect this task. When running inline, apply them directly. If a section is missing, check the plugin path and headings before reporting the gap. A marker search alone never completes the lookup.

## SwiftUI Correctness Checklist

When reviewing SwiftUI code, run the checklist below. Violations are always bugs.

- [ ] `@State` properties are `private`
- [ ] `@Binding` only where a child needs to mutate parent state
- [ ] Values passed in are never declared as `@State` — they silently ignore updates
- [ ] Use `@State` with `@Observable` classes — not `@StateObject` or `ObservableObject`
- [ ] Use `@Bindable` for injected observables that need bindings
- [ ] `ForEach` uses stable identity — never `.indices` on dynamic content
- [ ] Each `ForEach` element produces a constant number of views
- [ ] `.animation(_:value:)` always includes the `value:` parameter
- [ ] `@FocusState` properties are `private`
- [ ] Check UI state access against the target’s effective isolation. A missing explicit `@MainActor` alone is not a defect.
- [ ] Property wrappers (`@AppStorage`, `@SceneStorage`, `@Query`) inside `@Observable` classes are marked `@ObservationIgnored`
- [ ] No business logic in `body` — use `.task`, `.onChange`, or methods
- [ ] No `AnyView` unless truly unavoidable — fix with better composition

Source: `references/apple-swift-rules.md` → SwiftUI Correctness Checklist

## Topic Router (Local References)

For Apple framework details beyond the rules file, search the matching guide below, relative to [this plugin’s references](../../references/). If unsure, check the SwiftUI Correctness Checklist and Topic Router in `apple-swift-rules.md`.

| Topic | Guide | API Reference |
|---|---|---|
| State management | `external/swiftui-ui-patterns/` | `external/swiftui-api/state.md`, `binding.md`, `observation.md`, `environment.md` |
| View composition | `external/swiftui-view-refactor.md` | — |
| Performance | `external/swiftui-performance-audit.md`, `profiling-guide.md` (os_signpost / MetricKit / Instruments / XCTMetric) | — |
| Navigation | `external/swiftui-ui-patterns/` | `external/swiftui-api/navigationstack.md`, `navigationsplitview.md` |
| Sheets & modals | `external/swiftui-ui-patterns/` | `external/swiftui-api/sheet.md` |
| Lists & ForEach | `external/swiftui-ui-patterns/` | `external/swiftui-api/list.md` |
| ScrollView | `external/swiftui-ui-patterns/` | `external/swiftui-api/scrollview.md` |
| Forms & input | — | `external/swiftui-api/form.md`, `textfield.md`, `picker.md` |
| Charts | `external/swiftui-charts.md` | `external/swiftui-api/chart.md` |
| Animations | `external/swiftui-animations.md` | — |
| Liquid Glass | `external/ios-design-consultant.md` | `external/ios-liquid-glass/` |
| Visual design | `external/ios-design-consultant.md`, `ui-design-principles.md` (§17 深度层级 / §18 图片 / §19 收尾打磨 / §20 层级战术) | `external/hig/` |
| Accessibility | — | `external/hig/accessibility.md` |
| macOS apps | `external/macos-spm-packaging.md` | — |
| Data persistence | `swiftdata-guide.md` (含 Community Patterns 节) | `external/swiftdata-api/` |
| Testing | `external/swift-testing-patterns.md`, `testing-guide.md` (运行时功能验证、UT/UI 模式、Page Object、等待策略、mock、覆盖率) | `external/swift-testing-api/`, `xc-ui-test-guide.md` (E2E / 打桩 / 快照回归 / a11y 审计 / CI) |
| Localization | `localization-guide.md` (String Catalogs / 复数规则 / 变量处理) | — |
| Concurrency | `external/swift-concurrency-patterns.md` | `external/swift-concurrency-api/` |
| Widgets | — | `external/widgetkit/` |
| Tips | — | `external/tipkit/` |
| Notifications | — | `external/usernotifications/` |
| Photos | — | `external/photosui/` |
| App Store metadata | `aso-guide.md` | — |
| Simulator commands | `external/simulator-cheatsheet.md` | — |

For dropped topics (UIKit, Combine, MapKit, HealthKit, StoreKit, etc.): grep Apple online documentation at https://developer.apple.com/documentation or use WebSearch.
