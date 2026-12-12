---
tags: [commit]
max_turns: 24
runs: 1
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write, "Bash(git:*)", "Bash(wc:*)", "Bash(ls:*)", "Bash(rm --:*)"]
---
Commit these independent changes by concern. All changes belong to the dev-workflow plugin. The export function now returns a count where it used to return a list, an intentional breaking API change. It also contains a TODO comment for later work. Benchmark.swift is a command-line tool. Preview.swift is a separate UI experiment. Inspect all changes and commit the groups that pass.
