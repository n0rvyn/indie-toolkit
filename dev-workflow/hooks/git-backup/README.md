# Git 本地备份

Python 3.11+，只使用标准库和 Git。由 dev-workflow 的 hooks/hooks.json 注册。安装或更新后，检查当前宿主是否启用并信任该命令。若仍有单独注册的 backup-before-checkout.py，先核对备份可恢复，再通过宿主停用旧入口，避免产生两份快照。仅修改源码不会更换已安装插件。

在目标仓库执行以下命令。save 只计算影响范围并建立快照，不执行传入的写命令。操作前确认输出为备份路径。手动备份完成后到实际操作间的变化不在该快照内。

```sh
tool="${CLAUDE_PLUGIN_ROOT:?请指定实际加载的 dev-workflow 根目录}/hooks/git-backup/git-backup"
"$tool" save 'git reset --hard HEAD'
"$tool" save 'git clean -fd'
"$tool" list
"$tool" status
"$tool" show "$id"
"$tool" restore "$id" -- 'Sources/App.swift'
"$tool" restore "$id" --output "$HOME/recovered-worktree" -- 'Sources/App.swift'
"$tool" restore "$id" --index --output "$HOME/recovered-index" -- 'Sources/App.swift'
```

id 使用 list 的完整新版编号，路径取自 show，相对仓库根目录。restore 按指定条目恢复，目录条目仅创建目录，子文件需逐项选择。遇到已存在的目标拒绝覆盖。--index 只导出暂存文件的原始 blob，不修改索引。HEAD 保存为提交编号，不创建保活引用。文件内容、符号链接目标和权限位可恢复，不包含扩展属性、ACL 或完整 Git 状态。

支持普通路径 checkout、restore、reset --hard [版本]、clean -f / -fd 及 git -C。使用明确的单条命令。clean 以英文 Git 预览为准。已识别但无法确认范围的形式报错，包括 clean -x、重复 -f、复合命令等。包装脚本、别名、动态 shell 和未投递事件不在覆盖范围内。Hook 入口 hook.py 读 Bash PreToolUse 事件，工作进程限时 8 秒，失败返回 2。手动 save 没有 8 秒总限时。

快照存放在当前工作树 Git 目录的 undo-checkout 下，按工作树计算容量。没有上传或加密。新快照写入成功后清理已满 7 天的本工具快照和带标记的中断目录。超过 1 GB 输出提示，不提前清理。旧脚本没有清单的目录仅列出，原件保留。删除 Git 目录也会丢失备份。

在本目录运行 python3 -B -m unittest discover -s tests -v。测试只在一次性仓库执行写操作。
