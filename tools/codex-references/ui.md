# UI references for Codex

Only trusted local files supply context. Use exact headings, without leading hash marks.
The first group applies across platforms. Apple sections require project or Swift evidence.

~~~json
{
  "reset": "^(?:/)?(?:commit\\b|push\\b|handoff\\b|new task\\b|switch to\\b|提交|推送|交接|换个任务|停止设计)",
  "exclude": "(?:do not|don't|no need to|不用|不要|无需)\\s*(?:redesign|mockups?|改版|设计|出图)|\\b(?:UI references?|reference resolver|mockup files?)\\b",
  "apple": "\\b(?:SwiftUI|iOS|macOS|iPhone|iPad|Xcode|watchOS)\\b",
  "source": "shared/ui.md",
  "unrelated": "\\b(?:database|schema|system architecture|API|protocol|disk|directory|memory|filesystem|partition) (?:design|layout)\\b|(?:目录|磁盘|内存|文件系统)布局|(?:日志|输出|上下文|消息).{0,6}截断|(?:不要|不用|无需)(?:改动?|调整|修改)(?:按钮|界面|布局|图标|样式)",
  "design": "\\b(?:redesign|mockups?|wireframes?|swiftui|ui design|visual design|design system|tab (?:bar|icon)|layout (?:issue|bug))\\b|界面|改版|样稿|原型图|视觉层级|排版|布局|按钮|图标|字号|截断|设计稿|(?:设计|优化|调整|修改).{0,16}(?:页面|视图|卡片|导航栏|输入框|样式|间距|颜色|UI)|(?:design|restyle|rework|improve|fix|change|align|adjust|update)\\b.{0,48}\\b(?:screen|page|layout|spacing|button|icon|typography|font|toolbar|tabs?|UI)\\b",
  "review": "(?:review|audit|verify|inspect|check)\\b.{0,35}\\b(?:UI|layout|screen|design|accessibility|contrast|rendering|mockup)\\b|\\b(?:UI|visual|layout|design) (?:audit|review|QA)\\b|(?:验收|审查|检查).{0,20}(?:UI|界面|画面|视觉|布局|渲染)|(?:UI|界面|视觉|布局).{0,12}(?:验收|审查|检查)",
  "edit": "\\b(?:SwiftUI|NavigationStack|TabView|HStack|VStack|ZStack|Label|ScrollView|ViewModifier)\\b|:\\s*(?:some\\s+)?View\\b|\\.(?:padding|foregroundStyle|font|frame|lineLimit|clipShape|background)\\(",
  "sections": {
    "design": [
      "shared/ui.md",
      "apple-dev/ui-design-principles.md#4.1 三种工具建立层级",
      "apple-dev/ui-design-principles.md#5.1 对齐",
      "apple-dev/ui-design-principles.md#1.3 字重层级"
    ],
    "apple": ["apple-dev/apple-swift-rules.md#iOS UI 规则（分层生效）"],
    "edit": ["apple-dev/apple-swift-rules.md#通用约束"],
    "review": ["apple-dev/ui-design-principles.md#13. 检查清单（Quick Checklist）"],
    "apple_review": [
      "apple-dev/apple-swift-rules.md#UI 改动交付前必须先看渲染（强制）",
      "apple-dev/apple-ui-checklist.md#1.3 最小触摸目标",
      "apple-dev/apple-ui-checklist.md#2.2 对比度",
      "apple-dev/apple-ui-checklist.md#3.1 动态字体"
    ]
  }
}
~~~
