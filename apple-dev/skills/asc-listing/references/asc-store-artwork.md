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

### 取图与预览

1. 截图和 App Preview 取自实际 App 的目标版本、设备形态与语言，使用虚构账号和演示数据。截图可加短标题或标注，保留真实界面作为主体。截图序列在各设备和语言保持同一功能叙事，按布局与文字长度调整取景。只有暗色、横屏、平板或折叠形态能展示额外价值时，才用它占据一个叙事位置。Creative Assets 围绕 App 的真实内容、功能或品牌，适合所有受众。[Apple 审核指南 2.3](https://developer.apple.com/app-store/review/guidelines/#accurate-metadata)
2. 用 Apple 模板把主体、必要文案放在安全区内，四周留给延展背景。按实际搜索展示尺寸检查最长语言的标题和关键界面内容，无需放大就能读。WorkoutGPX 的开发者实测三台完整手机并排后字太小，后续改用一个放大的真实界面。该案例提供可读性对照。[WorkoutGPX 开发者的搜索尺寸对照](https://objectgraph.com/blog/ios-27-app-store-header-and-search-results-art/#what-reads-at-a-tenth)
3. 逐张核对文件尺寸、格式、无透明通道、真实功能、语言和顺序。用 ASC Preview 检查 iPhone 和 iPad 上的成套画面、裁切及系统控件覆盖。需要验收已上架效果时，在目标语言和设备的 App Store 查看实际显示。获授权上传后，按 [写入与读回](asc-updates.md#header-and-search-results) 核对素材实际所在的版本、本地化及槽位。

为同一素材比较两个候选时，固定其他素材与文案。需要量化效果时可在主产品页用 Product Page Optimization 每次只改变一个位置。[Apple 测试设置](https://developer.apple.com/help/app-store-connect/create-product-page-optimization-tests/configure-test-treatments/)
