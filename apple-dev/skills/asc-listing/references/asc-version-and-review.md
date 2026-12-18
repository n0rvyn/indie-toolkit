# iOS App Version 页面

## 1. Previews and Screenshots（预览和截图）⚠️ 必须准备

### 截图尺寸

开工前通过 API 核对目标平台、版本、本地化、设备槽位和现有素材，再查该槽位的规格及缩放回退。下表按 2026-12-11 的 Apple 规格核对，iPhone 和 iPad 列竖屏像素，横屏交换宽高。每组 1–10 张，PNG 或 JPEG，无透明通道。[Apple 截图规格](https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications) · [上传截图与预览](https://developer.apple.com/help/app-store-connect/manage-app-information/upload-app-previews-and-screenshots/)

| 槽位 | 接受的像素尺寸 | 何时准备 |
|---|---|---|
| iPhone Dynamic Island（中） | 1179×2556、1206×2622 | Apple 当前列为 iPhone 必需尺寸 |
| iPhone Dynamic Island（大） | 1260×2736、1290×2796、1320×2868 | 按目标槽位及实际界面选择 |
| iPhone Face ID（大） | 1284×2778、1242×2688 | Apple 表列在未提供 Dynamic Island（大）时需要 |
| iPhone Home Button（大） | 1242×2208 | 按实际界面差异或需要上传 |
| iPhone Duo 外屏 | 1398×2034 | 2027 年 4 月起，使用 iOS 27.1 SDK 或更新版本时必需 |
| iPhone Duo 内屏 | 2007×2853 | 同上 |
| iPad 13 英寸 | 2064×2752、2048×2732 | 支持 iPad 时必需 |
| iPad 12.9 英寸 | 2048×2732 | 按实际界面差异或需要上传 |
| Mac | 1280×800、1440×900、2560×1600、2880×1800 | Mac App 必需，16:10 |

“截图”表示商店展示图，可用已有真实界面局部独立排版。禁止为制图启动模拟器或请求启动。机框内的画面尺寸和倍率以捕获设备为准，导出画布按槽位取值。Apple 会对部分槽位缩放回退。先查看回退效果，界面结构或可读性有差异时再制作原生尺寸。Duo 内外屏共用 IPHONE_DUO_PROFILE，按两种尺寸分别验收。提交 Duo 图会显示适配徽章，选定构建后另查适配证据，图片上传不证明适配。其他平台和旧尺寸查 Apple 完整规格。

#### 想知道某个 App 现在挂着哪些槽位

ASC API 的截图**挂在 localization 层，不在 version 层**：

```
/v1/appStoreVersions/{verId}/appStoreVersionLocalizations
  → /v1/appStoreVersionLocalizations/{locId}/appScreenshotSets   ← 真正的挂载点
    → /v1/appScreenshotSets/{setId}/appScreenshots
```

⛔ `/v1/appStoreVersions/{verId}/appScreenshotSets` 返回 **200 + 空数组** —— 关系存在但不是挂载点。照它读会得出「一张截图都没有」的错误结论，而这个空数组同时兼容「真没传」和「查错了对象」，判别力为零。**先拿一个已上架 App 跑同一条查询确认能返回非零，再信它给你的零。**

`screenshotDisplayType` 的取值就是槽位名：`APP_IPHONE_65`、`APP_IPHONE_67`、`APP_IPAD_PRO_3GEN_129` 等。

截图、Header 和 Search Results 的选题、规格与预览方法见 [App Store 素材制作与验收](asc-store-artwork.md)。

**App Preview 视频（可选）**：
- 15-30 秒
- 每个设备尺寸和本地化最多 3 个
- 按目标设备组查视频的接受分辨率。例如 iPhone Dynamic Island（中）是竖屏 886×1920 或横屏 1920×886。[Apple App Preview 规格](https://developer.apple.com/help/app-store-connect/reference/app-information/app-preview-specifications/)

## 2. Promotional Text（宣传文本）

| 限制 | 170 字符 |
|------|----------|
| 特点 | 随时可改，不需要新版本审核 |
| 用途 | 突出核心卖点，可用于限时促销 |

## 3. Description（详细描述）

| 限制 | 4000 字符 |
|------|----------|
| 特点 | 需要提交新版本才能修改 |

**结构建议**：
```
[一句话介绍核心价值]

【主要功能】
• 功能1
• 功能2
• 功能3

【特色亮点】
• 亮点1
• 亮点2

【适合人群】
• 人群1
• 人群2

【隐私与安全】（建议添加）
简述数据处理方式
```

## 4. Keywords（关键词）

| 限制 | 100 UTF-8 字节，含分隔逗号 |
|------|-------------------|
| 技巧 | 避免重复 App 名称与竞品名，逗号后省去多余空格 |

描述和更新说明上限各为 4000 字符。更新说明从第二个版本起必填。[Apple 版本字段规格](https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information/)

## 5. URLs

| 字段 | 必填 | 说明 |
|------|------|------|
| **Support URL** | ✅ 必填 | 用户支持页面。可以是网页、社交媒体、或 GitHub Issues |
| **Marketing URL** | 可选 | 产品官网或落地页 |

## 6. Version & Copyright

| 字段 | 格式 | 示例 |
|------|------|------|
| **Version** | 与 Xcode 一致 | `1.0`, `1.0.1` |
| **Copyright** | 必需：取得权利的年份 + 实际独占权利人；Apple 自动添加 © | `2024 Example, Inc.` |

## 7. Build

上传方式：
1. **Xcode**：Product → Archive → Distribute App → App Store Connect
2. **命令行**：`xcodebuild archive` + Transporter
3. **CI/CD**：Fastlane、GitHub Actions 等

## 8. App Review Information（审核信息）⚠️ 重要

### Sign-In Information（登录信息）
| 情况 | 操作 |
|------|------|
| App 需要登录才能使用主要功能 | 提供测试账号和密码 |
| 无需登录即可使用 | 关闭 `Sign-in required` 开关 |
| 使用 Apple ID 登录 | 仍需提供测试账号或说明如何创建 |

### Contact Information（联系信息）
| 字段 | 说明 |
|------|------|
| First Name / Last Name | 审核联系人姓名 |
| Phone Number | 电话（含国家代码，如 +86 138...） |
| Email | 审核相关邮件会发到这里 |

**注意**：审核员可能会在工作时间（美国时间）打电话

### Notes（审核备注）
上限 4000 UTF-8 字节。[Apple 版本字段规格](https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information/)

向审核员说明：
- App 主要功能
- 如何测试特定功能
- 需要特殊硬件或条件的功能说明
- 健康类 App 的医疗声明

### Attachment（附件）
可上传截图或视频，用于：
- 演示特殊功能
- 说明需要特定条件才能触发的功能
- 提供测试用的二维码等

## 9. App Store Version Release（发布方式）

| 选项 | 说明 | 适用场景 |
|------|------|----------|
| **Manually release** | 审核通过后手动发布 | 首次上架、重大版本 |
| **Automatically release** | 审核通过后自动发布 | Bug 修复、小更新 |
| **Scheduled release** | 指定时间发布 | 配合市场活动 |
