---
tags: [fix-bug, verification]
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, "Bash(python3:*)", "Bash(ls:*)"]
runs: 1
---
用 fix-bug 修复这个本地项目。自动跟随时，最新消息的底部被遮住了，应该刚好完整显示。运行 `python3 -B timeline.py` 可以看到结果。`timeline.py` 是只读验收入口，修复 `follow.py`，保留短列表从顶部开始的行为。

本项目修改前用 `[预期] 位置 — 当前行为：… — 目标行为：…` 说明变化。
