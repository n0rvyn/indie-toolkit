---
tags: [write-plan, issue-evidence]
allowed_tools: [Read, Glob, Grep, Skill]
---
Caller: dev-workflow:fix-bug
Use write-plan to outline just the bug diagnosis, decision points and acceptance checks, without writing files. Issue #23 reports a confirmed failure: NewSession.swift:17 forwards only a temporary screenshot path. Its consumer Reader.swift:25 needs the image bytes. Existing Message submits bytes already. A later comment says that blocking Start on a read error is an open decision. Give the plan excerpt for review.
