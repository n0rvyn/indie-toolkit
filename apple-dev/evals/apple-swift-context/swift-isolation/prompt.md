---
tags: [apple-swift-context]
allowed_tools: [Read, Glob, Grep, Skill]
---
Use apple-dev:apple-swift-context for a read-only review of a Swift 6.2 package with strict concurrency and nonisolated default isolation. A reviewer says every `@Observable` class needs an explicit `@MainActor` and every `@Model` is already main-actor isolated. Are these compiler requirements? How should a second actor access a saved SwiftData record? Give a short answer.
