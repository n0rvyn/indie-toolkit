# App Marketing

Plan free organic promotion for one app, prepare localized campaign assets and learn from verified post outcomes. This Claude Code plugin shares public channel guidance across apps while keeping campaign briefs, account data and performance evidence in each private project. Python 3.10+ runs the offline tools without third-party packages.

## 推广片与教程

推广片优先从观众愿意转述的情境切入，让产品在关键时刻派上用场。教程优先回答怎么做、如何确认成功。同一平台可以承载两种内容。见[视频创作与审阅](knowledge/editorial.md)。

## 使用

在仓库根目录以 `claude --plugin-dir ./app-marketing` 加载本地版本。市场发布后可用 `/plugin install app-marketing@indie-toolkit`。已有 ASO 报告可直接复用，无须修改商店。宿主提供联网核验、素材制作与已授权的操作能力。

| 入口 | 例子 |
|---|---|
| /app-marketing:market-research | 核对佳同步国区上架情况、同题内容与免费推广资格 |
| /app-marketing:market-plan | 给佳同步做国区中文推广，选前三个平台，复核超过 30 天的资料，生成素材后停在预览 |
| /app-marketing:market-create | 按这次活动生成 B站视频和小红书图文，给我看成品 |
| /app-marketing:market-publish | 核对目标账号、生成手发包，只预览 |
| /app-marketing:market-analyze | 导入这轮活动七天数据，解释差异，提出下一轮调整 |
| /app-marketing:market-refresh | 重查待核实和距上次核对满 30 天的规则，列出来源与变更 |

[平台清单](knowledge/platforms.md) · [品类顺序](knowledge/categories.json) · [素材模板](knowledge/templates.md) · [执行和反馈格式](knowledge/workflow.md) · [维护记录](knowledge/changes.md)

⚠️ AI 补充：顺序是初始推荐，尚无渠道实测。例子里的前三名和 30 天可改。定期调用 refresh 可发现待复查项，未创建后台任务。每次执行以当前来源、账号权限及平台规则为准。Chrome 和 iPhone XCTest 候选仍需验证。插件不含通用 UI 机器人。DEV 纯文本有独立 API 适配器，其余使用已经可用的合规工具或手发包。任何发布均需明确授权。未使用真实账号做发布测试。

## 离线演示

在插件目录执行。输出目录须为新路径。计划生成简报，成品由 market-create 结合应用证据制作。

```sh
python3 -B scripts/market.py check
python3 -B scripts/market.py plan /tmp/garmin-demo knowledge/example.json --top 3 --days 30
python3 -B scripts/market.py refresh --days 30
python3 -B -m unittest discover -s tests
```

核对 B站、小红书、知乎三个文件夹。真实活动另用私有目录。DEV 预览无须密钥，实际提交和采集从环境读取 DEV_API_KEY。手发记录由操作者核验，CLI 校验素材指纹，不替操作者确认网址内容。发布受阻时保留原记录。开发者可按执行约定保存审阅后的 reviews.json 并在下次 plan 传入 --reviews。

[作者风格、音色与实际案例评估](knowledge/editorial.md) · 每轮在私有活动目录记录创作反馈。实际投放数据与作者选择分别维护。

## 个人设置与长文复制

按任务需要复用偏好，图文无需设置配音。见 [首次使用与复用](knowledge/workflow.md#首次使用与复用)。用 python3 scripts/preferences.py show 查看。配置独立存于 XDG_CONFIG_HOME 或 ~/.config 下的 app-marketing/preferences.json。知乎和公众号使用 scripts/copy_article.py 生成离线复制页。

手机手发使用 [发布页](knowledge/workflow.md#手机发布页)。按平台复制和在 Finder 打开媒体文件夹。再次使用 XCTest 或读取互动数据见 [iPhone 操作记录](knowledge/iphone.md)。反馈新增 likes 和 shares，历史数据未记录的项目保持未知。

## 账号维护

在插件目录执行 `python3 -B scripts/maintenance.py /path/to/private-campaigns`，按账号、平台和原帖去重，校验素材指纹，读取最新 observation。样表不算观测。调用方可使用 maintenance.schedule、gates、summarize 计算轮查、资格缺口与四周结果。日期使用 ISO 自然日。公开规则以各版当期公告为准。排程、账号资料、搜索和通知由私有项目管理，插件不发帖。
