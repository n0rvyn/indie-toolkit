---
name: aso-research
description: "Research App Store and Mac App Store growth, ASO 优化, title and subtitle optimization, 标题和副标题优化, keyword research, Apple Ads search popularity, 关键词热度与选词, search visibility, product page conversion, positioning, competitors and trademark questions. Diagnose buyer intent and test changes against storefront, review and product evidence before drafting localized metadata. For ASC field readback or authorized writes use asc-listing. For release compliance use asc-submit-preview."
effort: high
---

# ASO research

Start with the buyer's decision. Help the owner choose what to change, keep or test. A list of fields, a full keyword budget or a table of ranks alone is an incomplete review. For a narrow question use only the relevant steps. Research is read-only on external services. A preview is a decision point. Never create analytics requests, change assets, edit ASC or submit from research.

## 1. Establish what is actually shipping

- Identify the app ID, platform, business model, primary audience, supported workflow and exclusions from current product evidence. Verify the last **public** version, selected draft and locales via the sibling [asc-listing](../asc-listing/SKILL.md) GET workflow when authorized. Use show --full --screenshots and explicit version IDs. Compare title, subtitle, category, keywords, description, promo, notes and ordered assets. Exclude private review notes, identifiers of people and credentials from output. Record local draft drift. Skipped versions contribute changes since the last release. For prelaunch, use the approved brief, leave baseline metrics unavailable and test competing offers.
- Read the public product for each market. A storefront and a localization are distinct. Check actual display, currencies, IAP and platform floors. Public search cannot reveal stored keywords or approval. Without ASC mark them unknown. A missing lookup can mean wrong kind, market or network failure. Confirm before calling an app unreleased.
- Use existing authorized App Analytics reports or owner exports where available. Record dates, territory, platform, source, numerator, denominator, paid campaigns, price and release changes. Separate search discovery, product page visits and acquisition. Search includes Apple Ads. Direct search downloads can skip the product page. Avoid a fabricated sequential funnel. If denied or suppressed, report the gap and continue. Never infer a conversion loss from position.

For a full review read [research evidence and limits](references/research-basis.md) and follow [credential discovery, demand research and allocation](references/demand.md). Check existing authorized ASC report requests and Apple Ads access before calling data unavailable. Ask for missing locations only when useful. Remember paths only by opt-in. Never persist a token.

## 2. Build an evidence base before selecting language

Use the bundled scripts from this directory. Read [source limitations](references/appstore-data-apis.md). Substitute real IDs and native queries. Run a small positive control first.

```sh
ASO_FRESH=1 python3 scripts/aso.py live "$APP" "$STORE" --platform "$PLATFORM"
python3 scripts/market.py "$PLATFORM" "$STORE" "$APP" "$PEER" > offers.jsonl
python3 scripts/catalog.py "$PLATFORM" "$STORE" --control "$TERM" "$PEER" --watch "$APP" "$TERM" "$TASK" "$BROAD" > first.jsonl
# Repeat the same catalog command independently into second.jsonl
python3 scripts/compare.py first.jsonl second.jsonl "$APP" "$PEER" > comparison.jsonl
```

- **Market indices.** Before choosing a title or keywords run scripts/apple_ads.py for each authorized storefront with a discovery control, exact queries, root expansion, comparable weeks and applicable suggestions. Record territory, genre, period, control, reported and missing terms. Keep Ads demand, typed paid terms, platform-filtered competition and observed buyer language in separate columns. Use the public workflow when authorization is absent. Report limitations for each unavailable source.
- **Demand evidence.** Start with owner search data, product support questions, reviews and language from relevant user communities. Use approved sources and current public research. Inspect full examples for context, version, platform, purchase model and outcome. Classify jobs, frustrations, alternatives and purchase objections. Count distinct corroborating reviews per source with sample size and dates. Remove duplicates. Never attribute competitor complaints to the target. No entries means unknown. If sparse, broaden to adjacent sources and label hypotheses. Do not turn anecdotes or suggestions into volumes.
- **Query design.** Derive local terms from those jobs, technical vocabulary and competing offers. Include brand/category, task, problem, alternatives and broad negative controls. For a full review start with 20–40 relevant queries across markets, expand when new intent emerges. Record why a query matters. Search each country separately. Match platform and inspect result kinds, language, top results and actual direct substitutes. Include a known-ID control in each market. Repeat the same queries fresh to expose unstable positions. Compare against the same peer set and denominators. Missing from a sample says nothing definitive about indexing.
- **Competitive choice.** Read the top relevant listings and alternatives buyers mention even if omitted by search. Compare promise, price including paywalls, OS, setup, scope, limitations, rating counts and first screenshot. Capture evidence for advantages and counterexamples. Do not infer that a field caused a placement or that catalog order equals native rank. No invented volume, difficulty, ranking weights or lift.
- **Product page.** Inspect actual rendered screenshots in order per locale, matched by checksum or public page. At thumbnail size, identify the first promise and whether the visual proves the job. Compare it to the search result, reviews and paid offer. Flag mismatches, localization gaps, stale UI and missing proof. Before declaring a locale blocked, inspect source captures, existing composites, manifests and renderers. For ASC artwork, never boot a simulator, request a simulator boot, delegate one or ask for a device. Compare existing verified UI details, illustrations, localized layouts and reordering using [screenshot evidence and localization](../asc-listing/references/asc-store-artwork.md). Separate translated captions from the actual UI language and state what was verified. Respect owner approval and platform restrictions. Do not substitute a filename for inspection.

## 3. Compare positioning before recommending copy

For a full review or naming task follow [the positioning workflow](references/positioning.md). Freeze the audience, primary job, buyer objection, strongest alternative and excluded intent from evidence before drafting. Give each query a source and state whether the evidence comes from this app, another product or a hypothesis.

Compare the control with category-led, benefit-led and short-brand alternatives for each locale. First isolate the visible wording, then allocate keywords for each viable pair. Respect fixed names. Explain any narrower comparison. Read the name alone, then the pair and the first screenshot. Include a serious challenger to the incumbent even when the initial preference is to keep it.

```sh
python3 scripts/positioning.py brief.json --samples first.jsonl second.jsonl > positioning.md
python3 scripts/keyword_plan.py brief.json ledger.json --samples first.jsonl second.jsonl --ads previous.json week.json > choices.json
```

For keyword decisions compare the [candidate ledger](references/keyword-example.json) across all pairs. Omit --ads only when snapshots are unavailable and state why. Show current, supported and experimental allocations, marginal query gains, lost coverage, prior rejections, the best unused addition and a concrete swap if constrained. Research unexplained spare bytes again. A rejection needs new evidence before reentry. Resolve missing controls and unexamined candidates before calling the recommendation complete.

Use the [example input](references/positioning-example.json) as a schema. Show the exact alternatives, field limits and unused capacity, visible gains, lost terms, collisions, claim proof and the strongest reason against the recommendation. Report exclusions explicitly. Do not label a review complete based on the script alone. Require the same evidence for keeping and changing the title. Never infer ranking weights or prefer a longer title solely because it fills space.

## 4. Decide what change earns its place

For each material recommendation show the observation, source, other explanation, proposed intervention, downside and success measure. Rank by expected user impact and evidence strength without synthetic scores. Identify who should avoid the product. Separate discoverability, purchase confidence and product defects. Fix misleading claims before experimentation. If a product limitation blocks the promise, flag it instead of writing around it.

- Map each proposed keyword or cluster to buyer language or a demonstrated capability, current coverage and a relevant query. Explain additions, removals and rejected terms. Test relevance against returned apps. Preserve terms with credible value unless there is a reason to trade them. Leave bytes unused if necessary. No category, company, title or subtitle duplication, unrelated traffic, unapproved brands or competing names. Check [trademark decisions](references/trademark-by-field.md) when relevant. Test naming collisions and seek owner decision before renaming.
- Localize by buyer intent. Lead with a specific outcome and proof. Surface purchase constraints early. Keep important disclosures. Release notes describe verified user-visible changes. Check source, version, runtime and test limits for every claim. Distinguish recorded evidence from tests run today. No speed promises from a microbenchmark alone.
- Check [Apple search guidance](https://developer.apple.com/app-store/search/) and [version fields](https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information/) at decision time. Run scripts/aso.py check FIELD TEXT for name, subtitle, keywords, promotionalText, description and whatsNew. Count comma-inclusive UTF-8 bytes for keywords and characters otherwise. Flag short tokens against current ASC wording separately from byte validation. Preserve observed accepted values as historical evidence only.

## 5. Deliver a decision and a falsifiable test

Lead with the biggest verified gap and the smallest useful test. Show what the buyer sees before and after in each locale. Provide a research record with dates, source links, query commands, counts, competitors, failed observations, reviewed visuals and uncertainty, plus a reviewable current/proposed copy diff with units. Keep raw reviews and operational data private. Mark unavailable evidence. Avoid filling fields simply because they exist.

Specify the primary outcome, guardrail, baseline, comparable market and time window, change isolation, minimum evidence and a retain/revert/inconclusive rule. Check platform eligibility before promising product page optimization. Rerun the identical queries with fresh data. Separate pre/post observation from causal proof. For low traffic avoid declaring winners on a few downloads. Hand only approved changes to asc-listing for exact readback. A submission requires separate authority.
