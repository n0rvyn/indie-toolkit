# App Store 素材制作与验收

动手前一起看目标语言的名称、副标题、现有截图及搜索回退素材。给每个位置写一句它要帮用户判断什么，再选能证明这件事的功能、内容或状态。保留同一套真实界面原图、演示数据和本地化文案，按位置重新取景和排版。

| 位置 | 用户在判断什么 | 怎么选画面 |
|---|---|---|
| 产品页截图 | App 怎么用，能做到什么 | 首图用真实界面证明核心用途。把前 1–3 张作为一个独立可读的组合，再按主要使用流程或价值排序。后续每张新增一种功能、结果或有意义的状态。覆盖够了就收尾，10 张是容量。 |
| Product Page Header | 点进来之后，这个 App 提供怎样的体验 | 用一张图讲一个品牌、场景或内容主题。放回产品页与图标、名称、副标题及首张截图一起看，把画面留给它们还没表达的信息。 |
| Search Results | 搜到的这个 App 能不能解决我的问题 | 让目标搜索意图和一处真实界面、内容或玩法一眼可辨。局部放大关键操作或结果，短文案只补图里读不出的收益。与实际会出现的回退素材并排比较，专用图补足信息或可读性时再选用。 |

Apple 会在缺少专用 Search Results 素材时使用可用的 In-App Events、App Preview 和截图。没有 App Preview 时，截图方向会影响搜索展示前 1–3 张的数量。用目标方向预览第一张和前几张，保证单张独立可读，核心信息也能在首张找到。[Apple 素材设计指南](https://developer.apple.com/app-store/asset-best-practices/) · [Apple 产品页指南](https://developer.apple.com/app-store/product-page/)

### 图片与视频规格

Header、Search Results 和 Universal 是 iOS 27 / iPadOS 27 起支持的可选 Creative Assets。截图尺寸见 [版本页面](asc-version-and-review.md#截图尺寸)。下表安全区以像素计，坐标从画布左上角起。

| 素材 | 比例与导出尺寸 | 图片格式 | 关键内容安全区 |
|---|---|---|---|
| Product Page Header | 21:9，3840×1646 | PNG | 1646×661，起点 (1097, 493) |
| Search Results | 3:2，1920×1280 至 3840×2560 | JPEG / PNG | 3840×2560 画布上为 2168×1030，起点 (836, 765)。其他大小按 Apple 模板核对。 |
| Universal | 16:9，5244×2950 | PNG | 1402×962，起点 (1921, 660) |

图片无透明通道。Header 和 Search Results 视频沿用对应槽位的尺寸，5–30 秒，30 或 60 fps，MOV、M4V 或 MP4。两处循环且默认静音，Search Results 无法取消静音。使用 Universal 共用一份图片时，两处都要分别检查裁切与信息是否足够。[Apple Creative Assets 规格与模板](https://developer.apple.com/help/app-store-connect/reference/app-information/creative-assets-specifications) · [Apple 素材管理](https://developer.apple.com/help/app-store-connect/manage-app-information/manage-your-app-store-assets)

### 制图和验收

制作 ASC 商店图时禁止启动模拟器，禁止为此询问、申请权限或委托其他工具、代理启动。不得要求用户购买、借用或提供对应设备。 这条约束也适用于找不到原图、尺寸不合、缺某种语言或设备尚未上市的情况。优先查现有素材、可验证的界面组件和演示记录，按目标画布重新构图。证据不足时改用其他有证据的功能，仅标明剩余缺口。不要虚构适配、功能或测试结果。

[Apple 2.3.3 说明](https://developer.apple.com/help/app-review/guideline-reference/2-3-3-screenshots/)要求每个设备类型和语言的截图中过半能看到使用中的 App。可组合真实功能局部、场景插画和宣传文案。缩小后只剩标题、看不清操作的 UI 不算证明。

**⚠️ AI 补充 · 上传前逐张验收**

- 页头缩到最窄安全区后，能否用一句话讲清图中的动作和产品用途？仅有通用风景、图标拼贴或无意义装饰就重做。搜索图与回退首图并排看，检查用户能否读出具体收益。
- 对照完整原文检查成图、缩略图和每种实际裁切。禁止机械断句、丢字、截尾、省略号代替正文、孤立标点或半截控件。允许在语义完整处自然换行。放不下就重排、重写整句或调整字号，保持可读。不得跨两张图才能读完一个卖点。
- 核对示例名称、时间、数量、路线、界面语言和隐私，排除测试后缀、占位数据与互相矛盾的状态。记录每幅图的卖点、佐证、裁切与缩略图结论。API 成功只证明上传状态。

### 取图与预览

1. 按下文检查产品页截图。App Preview 视频按 [审核指南 2.3.4](https://developer.apple.com/app-store/review/guidelines/#accurate-metadata) 核对实际 App 录屏和适用例外。使用演示数据，保护隐私。Creative Assets 围绕 App 的真实内容、功能或品牌，适合所有受众。
2. 用 Apple 模板把主体、必要文案放在安全区内，四周留给延展背景。按实际搜索展示尺寸检查最长语言的标题和关键界面内容，无需放大就能读。WorkoutGPX 的开发者实测三台完整手机并排后字太小，后续改用一个放大的真实界面。该案例提供可读性对照。[WorkoutGPX 开发者的搜索尺寸对照](https://objectgraph.com/blog/ios-27-app-store-header-and-search-results-art/#what-reads-at-a-tenth)
3. 逐张核对文件尺寸、格式、无透明通道、真实功能、语言和顺序。用 ASC Preview 检查 iPhone 和 iPad 上的成套画面、裁切及系统控件覆盖。需要验收已上架效果时，在目标语言和设备的 App Store 查看实际显示。获授权上传后，按 [写入与读回](asc-updates.md#header-and-search-results) 核对素材实际所在的版本、本地化及槽位。

为同一素材比较两个候选时，固定其他素材与文案。需要量化效果时可在主产品页用 Product Page Optimization 每次只改变一个位置。[Apple 测试设置](https://developer.apple.com/help/app-store-connect/create-product-page-optimization-tests/configure-test-treatments/)


### 产品页截图的本地化与复用

**Apple 的要求与建议**（2026-12-15 核对）

- [审核指南 2.3、2.3.3](https://developer.apple.com/app-store/review/guidelines/#accurate-metadata) 要求准确展示使用中的 App，允许叠加文字和图片。只有标题、登录页或启动图无法充分说明实际体验。[素材设计](https://developer.apple.com/app-store/asset-best-practices/)建议按核心功能排序并本地化说明文案。
- [产品页](https://developer.apple.com/app-store/product-page/)建议针对市场本地化截图。[ASC 本地化](https://developer.apple.com/help/app-store-connect/manage-app-information/localize-app-information/)说明新增语言时默认沿用主语言截图。[上传说明](https://developer.apple.com/help/app-store-connect/manage-app-information/upload-app-previews-and-screenshots/)涵盖多语言界面一致的情形。默认复用不能证明任意画面适用，也没有依据把系统窗口、示例文档或文件名逐字翻译设为统一门槛。

**⚠️ AI 补充 · 执行判断**

1. 先检查目标位置和其他语言的实图、清单、原始捕获、制作脚本及已发布成图。核对目标版本的功能、平台、控件、演示数据、来源和明确的语言约束。缺一张同名成图时，继续核实可用来源。
2. 分开检查真实使用场景和宣传排版。扩展在宿主中产生的可见结果要有证据关联到本产品。优先使用目标语言界面。若系统窗口或演示内容语言不同，但不影响理解、未暗示不存在的本地化且符合本次任务约束，可保留原画面，重新设计标题、注释、背景和版式。披露保留的语言和来源，不能把旧素材说成新版本实测。
3. 若卖点是本地化本身、明确指定全中文窗口、关键步骤依赖界面文字、版本行为变更或来源无法验证，先找符合条件的既有证据，找不到时换用可证明的场景或明确缺口。不得改画按钮、状态或操作结果来假装本地化。系统集成场景保留足以说明产品作用的上下文。
4. 在完整尺寸和缩略图检查合成结果、文案、遮挡、隐私和顺序。按授权范围完成制作或上传，并核对目标版本、语言、处理状态和实际图序。素材制作与上传权限分别判断。
