# Swift/iOS 通用编码规范
<!-- SECTION MARKERS: Each "section" comment line immediately precedes the ##
     heading it labels. Use Grep("<!-- section:", file) to find sections, then
     Read(file, offset, limit) to fetch only the relevant lines. -->

> **适用**: Swift 6+ / iOS 18+ / SwiftUI / SwiftData
> **引用方式**: 项目级 coding-standards 引用本文件，只保留项目特定规则

---

<!-- section: 1. Swift 命名规范 keywords: naming, types, variables, functions, enums, protocols, lowerCamelCase, UpperCamelCase -->
## 1. Swift 命名规范

基于 [Swift API Design Guidelines](https://www.swift.org/documentation/api-design-guidelines/)

### 1.1 类型命名

| 类型 | 命名规则 | 示例 |
|------|---------|------|
| Class/Struct/Enum | UpperCamelCase | `TrainingLogViewModel` |
| Protocol | UpperCamelCase + Protocol 后缀 | `HealthKitServiceProtocol` |
| SwiftData Model | UpperCamelCase（项目可定前缀） | `CachedTrainingLog` |
| DTO | UpperCamelCase + DTO 后缀 | `TrainingLogDTO` |
| Mapper | UpperCamelCase + Mapper 后缀 | `TrainingLogMapper` |
| Mock | Mock 前缀 | `MockHealthKitService` |

### 1.2 变量/常量命名

```swift
// lowerCamelCase
let userName = "John"
var currentWeek = 1

// 布尔值：is/has/should/can 前缀
var isLoading = false
var hasCompletedOnboarding = true

// 集合：复数形式
var trainingLogs: [TrainingLog] = []

// 可选值：类型已说明可选性，名称不加 optional
var targetDate: Date?  // ✅
var optionalTargetDate: Date?  // ❌
```

### 1.3 函数命名

```swift
// lowerCamelCase + 动词开头
func fetchTrainingLogs() async throws -> [TrainingLog]
func calculateCTL(for logs: [TrainingLog]) -> Double

// 布尔返回值：is/has/can 前缀
func isValid() -> Bool
func hasCompletedOnboarding() -> Bool
```

### 1.4 枚举

```swift
enum GoalType {
    case race      // lowerCamelCase
    case habit
    case health
}

// 关联值带标签
enum NetworkError: Error {
    case timeout(duration: TimeInterval)
    case serverError(code: Int, details: String)
}
```

---

<!-- section: 2. 代码组织 keywords: file structure, MARK, organization, code layout -->
## 2. 代码组织

### 2.1 文件结构

```swift
import SwiftUI
import SwiftData

// MARK: - ViewModel
@MainActor
@Observable
final class TrainingLogViewModel {

    // MARK: - Properties
    private let service: HealthKitServiceProtocol
    var trainingLogs: [TrainingLog] = []
    var isLoading = false

    // MARK: - Initialization
    init(service: HealthKitServiceProtocol) {
        self.service = service
    }

    // MARK: - Public Methods
    func fetchLogs() async { ... }

    // MARK: - Private Methods
    private func processLogs() { ... }
}

// MARK: - Helpers
private extension TrainingLogViewModel { ... }
```

### 2.2 MARK 分组顺序

```swift
// MARK: - Properties
// MARK: - Computed Properties
// MARK: - Initialization
// MARK: - Lifecycle
// MARK: - Public Methods
// MARK: - Private Methods
// MARK: - Protocol Conformance
```

---

<!-- section: 3. 并发编程 (Swift 6+) keywords: concurrency, async, await, MainActor, actor, Swift 6, sendable -->
## 3. 并发编程 (Swift 6+)

### 3.1 核心原则

- **语言规则**　检查具体声明和访问点的隔离关系，包括显式标注、继承和协议推断。`@Observable` 提供观察能力，`@Model` 提供持久化能力。单凭这两个宏无法判定 `@MainActor` 或 `Sendable`。
- **模块配置**　Swift 6.2 起，检查目标的 `SWIFT_DEFAULT_ACTOR_ISOLATION`、SwiftPM 的 `.defaultIsolation(...)` 或编译参数 `-default-isolation`。严格并发检查和默认隔离是独立设置。按实际工具链和配置复现诊断，注意 `nonisolated` 和推断例外。见 [SE-0466](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0466-control-default-actor-isolation.md)。
- **设计建议**　根据谁拥有可变状态选择隔离方式。UI 状态通常由主 actor 管理，独立共享状态可交给专用 actor。审查时指出具体的不安全读写，单独标明项目风格建议。

### 3.2 @MainActor 使用

```swift
import Observation

// 示例：明确由主 actor 管理界面状态
@MainActor
@Observable
final class TrainingLogViewModel {
    var titles: [String] = []
}
```

目标已推断出相同隔离时，无需重复标注。跨域更新界面时调用主 actor 隔离的方法，或在异步上下文中使用 `await MainActor.run { ... }`。`await` 本身不保证切换到后台。纯计算可用 `nonisolated`，前提是无需访问隔离状态。

### 3.3 SwiftData 并发

在所属 `ModelContext` 的隔离域内操作模型。`ModelContainer.mainContext` 在主 actor 上使用，独立处理可通过 `@ModelActor` 使用自己的上下文。不要把可变模型或上下文交给另一隔离域共享。跨域传 `Sendable` 快照，或传已保存对象的 `PersistentIdentifier`，在目标上下文重新获取并处理记录已删除的情况。见 [SwiftData 并发支持](https://developer.apple.com/documentation/swiftdata/concurrencysupport)。

### 3.4 Protocol 隔离

按调用者和实现需要的隔离约定声明协议或成员。只服务主界面的协议可以标注 `@MainActor`。由独立 actor 管理的服务可通过异步方法返回 `Sendable` 值。

---

<!-- section: 4. SwiftUI 最佳实践 keywords: SwiftUI, view, state, binding, observable, environment -->
## 4. SwiftUI 最佳实践

### 4.1 View 命名

```swift
// ✅ View 后缀
struct TrainingLogView: View { }
struct TrainingLogCard: View { }

// ❌ 缺少后缀
struct TrainingLog: View { }
```

### 4.2 状态管理

```swift
// ViewModel：@Observable + @State
@MainActor
@Observable
final class TrainingLogViewModel { ... }

struct TrainingLogView: View {
    @State private var viewModel = TrainingLogViewModel()
}

// 简单局部状态：@State
@State private var email = ""
@State private var isShowingAlert = false

// 环境值
@Environment(\.modelContext) private var modelContext
```

### 4.3 View 分解

```swift
struct TrainingLogView: View {
    var body: some View {
        NavigationStack {
            contentView
                .navigationTitle("训练日志")
                .toolbar { toolbarContent }
        }
    }

    // 私有 computed property 分解
    private var contentView: some View { ... }

    @ToolbarContentBuilder
    private var toolbarContent: some ToolbarContent { ... }
}
```

---

<!-- section: 5. iOS 版本适配 keywords: version, compatibility, availability, iOS version, deprecation -->
## 5. iOS 版本适配

### 5.1 #available 检查

```swift
// iOS 26+ 特性（有降级方案）
if #available(iOS 26, *) {
    // iOS 26 特性
} else {
    // iOS 18 降级方案
}

// 标准组件自动适配新特性，无需额外代码
```

### 5.2 版本注释

```swift
// ⚠️ iOS 26+: Apple Intelligence Foundation Models
// ✅ iOS 18+: WorkoutKit 稳定版本
// ❌ iOS 17: 不支持（Observable 宏不稳定）
```

---

<!-- section: 6. Git 工作流 keywords: git, commit, branch, workflow, version control -->
## 6. Git 工作流

### 6.1 分支策略

```
main (production)
├── develop (主开发)
│   ├── feature/xxx (功能分支)
│   ├── fix/xxx (修复分支)
│   └── refactor/xxx (重构分支)
└── release/x.x.x (发布分支)
```

### 6.2 Commit 规范

```
<type>(<scope>): <subject>

<body>

<footer>
```

**Type**:
- `feat`: 新功能
- `fix`: Bug 修复
- `refactor`: 重构（无功能变化）
- `docs`: 文档
- `style`: 格式（不影响代码）
- `test`: 测试
- `chore`: 构建/工具

**示例**:
```
feat(training): 添加训练日志导出功能

- 支持 CSV 和 JSON 格式导出
- 添加日期范围选择器
- 支持后台导出大量数据

Closes #123
```

---

<!-- section: 7. 代码审查清单 keywords: code review, checklist, review -->
## 7. 代码审查清单

### 7.1 必查项

- [ ] 命名符合规范（驼峰、清晰、无缩写）
- [ ] 按目标的实际隔离检查 UI 状态读写
- [ ] SwiftData 跨域传快照或持久化标识，模型留在所属上下文
- [ ] UI 文本使用本地化
- [ ] 错误有 catch 处理
- [ ] 无硬编码（颜色、尺寸、API Key）

### 7.2 性能项

- [ ] List 使用 LazyVStack/LazyHStack
- [ ] 大量数据使用分页
- [ ] 图片使用异步加载
- [ ] 避免 body 中执行耗时操作

---

<!-- section: 8. 性能优化 keywords: performance, optimization, memory, lazy, profiling -->
## 8. 性能优化

### 8.1 SwiftUI 性能

```swift
// ✅ 使用 Lazy 容器
LazyVStack { ... }
LazyHStack { ... }

// ✅ 使用 id 优化 ForEach
ForEach(items, id: \.id) { item in ... }

// ✅ 避免 body 中计算
// 使用 computed property 或缓存

// ❌ 避免频繁创建新对象
var body: some View {
    let formatter = DateFormatter()  // ❌ 每次渲染都创建
}
```

### 8.2 SwiftData 性能

```swift
// ✅ 使用 @Query 的 filter 和 sort
@Query(filter: #Predicate { $0.date > threshold },
       sort: \.date, order: .reverse)
var recentLogs: [TrainingLog]

// ✅ 批量操作使用 transaction
try modelContext.transaction {
    for item in items {
        modelContext.insert(item)
    }
}

// ❌ 避免循环中单独 save
for item in items {
    modelContext.insert(item)
    try modelContext.save()  // ❌ 性能差
}
```

---

<!-- section: 9. 避坑指南 keywords: pitfalls, gotchas, common mistakes, warnings -->
## 9. 避坑指南

### 9.1 SwiftData 常见坑

先检查任务的隔离域。`Task { ... }` 可以继承调用处的 actor 隔离。在同一隔离域读取模型无需额外复制。向其他 actor 发送数据时，先在所属上下文读取所需值。

```swift
let name = entry.name  // String
await processor.process(name: name)
```

### 9.2 并发常见坑

默认参数访问 `@MainActor` 属性时，检查初始化器的隔离。若初始化器需在主 actor 上执行，明确该约定。否则从允许访问该属性的调用处传入可安全传递的依赖。仅换成 `convenience init` 不改变隔离。

### 9.3 SwiftUI 常见坑

```swift
// ❌ 坑：在 body 中修改 @State
var body: some View {
    isLoading = true  // ❌ 禁止
}

// ✅ 解决：使用 .task 或 .onAppear
.task {
    isLoading = true
}
```

---

<!-- section: 10. 本地化规范 keywords: localization, strings, localized, l10n -->
## 10. 本地化规范

### 10.1 String Catalog

```swift
// ✅ 使用 String(localized:)
Text(String(localized: "保存", table: "Common"))

// ✅ 带参数
String(localized: "共 \(count) 条记录", table: "Transaction")

// ❌ 硬编码
Text("保存")
```

### 10.2 Table 命名

按功能模块命名：`Account`、`Transaction`、`Settings`、`Common` 等。

---

## 项目特定规则

以下内容放在项目级 `docs/08-guidelines/coding-standards.md` 或项目 `CLAUDE.md`：

1. **版本支持策略** - 具体支持的 iOS 版本（26/18/17）
2. **@Model 类型列表** - 项目的 SwiftData Model 类型
3. **Service 单例列表** - 项目的 Service 单例
4. **命名约定** - 项目特定前缀（如 Cached、App）
5. **本地化 Table** - 项目的模块名列表
6. **Design System** - 项目的颜色、间距、字体 Token
