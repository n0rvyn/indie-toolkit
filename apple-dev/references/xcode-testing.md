# Xcode 测试目标与故障诊断

先明确要验证的行为、授权设备和验收条件。项目与用户指定的运行环境优先。以下命令用于核实状态，不授予启动、部署、卸载或重置权限。

## 选择验证方式

| 目标 | 操作 | 证据 |
|---|---|---|
| 单个 SwiftUI 视图 | 核实当前可用的 [Preview 工具](xcode-mcp-setup.md)，检查当前工程和 scheme | 渲染图只能验证对应状态 |
| 运行中的交互与界面 | 在指定设备上走实际操作，按授权采集画面、可访问性树和日志 | 核实应用、构建号、设备和状态 |
| 编译 iOS 应用 | 一般可选 `generic/platform=iOS Simulator`，架构相关问题使用对应平台 | 编译成功不证明测试目标可编译 |
| 编译测试目标 | 对包含测试的 scheme 运行 `build-for-testing` | 报告编译结果及「测试未运行」 |
| 执行测试 | 选择具体目标，传入 `-destination` 和全新的 `-resultBundlePath` | 核实实际用例、失败和跳过项 |

工具支持情况以当前工具清单和调用结果为准。Xcode 已安装、MCP 可执行文件存在和服务可用需要分别核实。启动失败时检查当前工具链和动态库错误。

## 锁定目标

- 真机优先。用 `xcrun devicectl list devices` 检查连接，另查配对、锁态和隧道。用 `xcrun xctrace list devices` 的硬件 UDID 和 `xcodebuild -showdestinations -scheme "$SCHEME"` 交叉确认。区分 CoreDevice 标识和硬件 UDID。iOS 真机目标写作 `platform=iOS,id=<UDID>`。
- 只有选定模拟器时才查 `xcrun simctl list devices booted`。核实归属及可用性，使用获准且已启动的 `platform=iOS Simulator,id=<UDID>`。多台在运行时保留其他设备，不能按名称或列表顺序猜测。启动需要明确授权。没有合适设备时保留测试缺口，不自行替换指定环境。
- 同一项目、同一设备或两边都使用模拟器时串行。检查其他任务是否持有设备或构建目录。限制单次运行的 worker 或 destination 数量无法协调其他进程。遇到 `database is locked`，先定位冲突的 build.db 和持有任务。等待释放或对独立构建使用独立产物目录。
- 测试前确认应用和数据影响。重试保持原目标、scheme 和筛选条件。保留每次日志和结果包。已有路径会导致结果包创建失败。用 `test-without-building` 前核实产物身份、签名和目标一致性。

## 读结果

```bash
xcrun xcresulttool get build-results --path "$RESULT_BUNDLE"
xcrun xcresulttool get test-results summary --path "$RESULT_BUNDLE"
xcrun xcresulttool get test-results tests --path "$RESULT_BUNDLE"
```

- 先区分编译失败、测试宿主启动失败和断言失败。构建状态成功仍能伴随宿主错误。遇到 `Could not find test host` 或 `Tool-hosted testing is unavailable`，检查目标依赖、TEST_HOST 和 BUNDLE_LOADER。多平台工程分别核对 iOS 可执行文件和 macOS 的 Contents/MacOS 路径。
- 核对结果包、总数、实际用例名、失败及跳过原因。XCTest 的 `Executed 0 tests` 不足以判定 Swift Testing 的执行情况，也不能只数日志图标。文件级 `@Test` 用套件名过滤时会漏选。SwiftPM 先用 `swift test list` 查实际标识，再确认过滤后运行的用例。
- 验证依赖环境变量的测试确实进入预期分支。通过 xcodebuild 传值时检查 `TEST_RUNNER_` 前缀与测试进程读到的键。保留原始输出，核对 XCTest 和 Swift Testing 各自产生的报告，避免只读某一个 XML 文件。

## 启动失败

| 现象 | 先查什么 |
|---|---|
| 真机 code 74、XCTestManager 断开或超时 | 关联同一时间段的 runner 日志、设备崩溃报告、连接切换、网络权限和系统授权弹窗。历史案例中，设备上的自动化确认和 Wi-Fi 下的 runner 数据访问限制都曾阻断 UI 测试。分别验证，单凭错误码、接口名或设备地区无法定因。 |
| 设备已解锁但一直等待 | 锁态不能排除新的授权弹窗。卸载 runner 后再部署曾触发重新授权。保留安装和用户数据，找出正在等待的步骤。 |
| 模拟器启动卡住、FRONTBOARD、0x8BADF00D | 查看具体进程、watchdog 记录、主机负载、并发任务和目标状态。区分临时测试副本与原目标。重新查询原 UDID，确认可用后再决定是否重试。 |

不要把全局关停、清空设备、终止系统服务或卸载应用当作恢复步骤。若原目标无法继续，报告失败阶段、日志路径及尚未验证的行为。
