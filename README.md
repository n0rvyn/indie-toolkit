# Indie Toolkit

Multi-plugin monorepo for Claude Code plugins, published to the `indie-toolkit` marketplace. Contains production plugins, development workflow tools, and macOS automation.

## Plugins

| Plugin | Category | Description |
|--------|----------|-------------|
| `dev-workflow` | development | Cross-stack planning, execution and review with GitHub issue triage, evidence-based repairs, phase orchestration, scoped commit and ignore decisions, local Git recovery, automatic KB lookup, authorized artifact cleanup, and session handoff |
| `apple-dev` | development | iOS/macOS/iPadOS development: review agents, design parity, visual audit, Swift edit checks, CI/CD, App Store review prep |
| `mactools` | productivity | macOS automation for Notes, Calendar, Mail, Safari, Spotlight, Reminders, OCR, Photos, Contacts, OmniFocus, disk reclaim |
| `skill-master` | development | Unified plugin lifecycle: create, eval, review, iterate, package Claude Code plugins. Entry: `/plugin-master` |
| [miniprogram](miniprogram/README.md) | development | WeChat mini program QA: headless UI verification against running devtools (screenshot + `page.data()` + geometry), and pre-submission config/compliance checks |
| [app-marketing](app-marketing/README.md) | productivity | Organic promotion, platform checklists, campaign assets, publishing and attribution |

## Repository Layout

```text
.
├── dev-workflow/
├── apple-dev/
├── app-marketing/
├── mactools/
├── skill-master/
├── docs/
└── .claude-plugin/   # marketplace manifest
```

## Claude Code

Add the marketplace:

```bash
/plugin marketplace add n0rvyn/indie-toolkit
```

Install plugins:

```bash
/plugin install dev-workflow@indie-toolkit
/plugin install apple-dev@indie-toolkit
/plugin install app-marketing@indie-toolkit
/plugin install mactools@indie-toolkit
/plugin install skill-master@indie-toolkit
```

For personal OS plugins — `/health`, `/reflect`, `/intel`, `/scout`, `/pkos`, `/portfolio-scan` and related — see the [personal-os marketplace](https://github.com/n0rvyn/personal-os).

Versions are not duplicated here — `.claude-plugin/marketplace.json` is the authority, and `auto-version` bumps it on every release.

## Other agents

Only Claude Code is supported. Other agents (Codex, OpenCode, …) can read this README and each plugin's `skills/` folder and install the skills themselves.

## Plugin Docs

Each plugin has its own `README.md`:

- `dev-workflow/README.md` — Cross-stack workflow system
- `app-marketing/README.md` — Organic app promotion
- `apple-dev/README.md` — iOS/macOS/iPadOS development
- `mactools/README.md` — macOS automation
- `skill-master/README.md` — Plugin lifecycle management
