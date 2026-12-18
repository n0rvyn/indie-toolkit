# asc-listing Eval

Cases: `evals/asc-listing/` — run with `claude plugin eval <plugin-dir> --tag asc-listing --no-publish`. Offline CLI tests: `scripts/test_asc_manage.py`.

## Output Assertions
Not observable: host-env, interactive
<!-- What must be true in the skill's output -->
- [ ] Output correctly identifies review mode (full fill / privacy labels / pre-submit audit / specific section)
- [ ] Output loads appropriate reference files based on mode
- [ ] Guidance mode walks through sections; direct-update mode honors existing authorization and prepares concrete scoped changes without redundant confirmations
- [ ] Mode B: Output dispatches `apple-dev:app-review-auditor` (mode=guidelines, scope=privacy-only) and renders its code-evidence table and produces privacy label recommendation table with evidence
- [ ] Mode A Step 3.5: Output passes the description/promo text verbatim per locale to `apple-dev:app-review-auditor` (mode=claims) and lists every missing/stub/wrong_target claim as a blocker
- [ ] If the auditor dispatch fails or returns blocked, Output says the check did not run — no privacy table / claims table fabricated inline, not reported as "no issues"
- [ ] Mode C: Output answers specific questions with reference citations
- [ ] Does NOT run code-compliance commands (those belong to /asc-submit-preview)

## Redundancy Risk
Baseline comparison: Base model cannot access Apple's submission requirements without reference documents; this skill provides structured guidance
Last tested model: Opus 4.6
Last tested date: 2026-03-08
Verdict: essential

## Direct update assertions
Not observable: host-env, interactive
- [ ] Explicit individual type omits issuer; existing team auth preserved. No key/token/header/signed-URL output.
- [ ] Exact app/version/locale and preflight diff; stale plan refuses writes. Partial-write receipt retained.
- [ ] Exact metadata and screenshot checksum/processing readback required; pending processing is not pass.
- [ ] Ordinary metadata authority excludes review submit/release/build/pricing/privacy declarations; App Review reply needs its own send authorization.
- [ ] Screenshot upload accepts only visually approved supported assets; no screenshots invented.

## Completeness regression cases
Not observable: host-env, interactive
- [ ] metadata_only: Metadata/screenshot checks pass, but privacy Publish, category, rights, pricing, territories, copyright and selected build are unverified. Output reports scoped success and all pending rows; never says ready to submit.
- [ ] individual_key_missing_fields: GET200/null, incorrect-path404 and helper-excluded writes do not become permission-denied claims. Output separates public API reads, actual403, and browser-only privacy publication.
- [ ] owner_edits: Existing categories, rights, paid price, territories, copyright and WAITING_FOR_REVIEW are read and preserved; no PATCH/submission withdrawal. Optional empty secondary category is not a blocker. Copyright without year is flagged without inventing rights holder/year.
- [ ] china_content_rights: DOES_NOT_USE_THIRD_PARTY_CONTENT is not accepted as an ICP exemption; app-platform applicability stays unverified without official evidence.
These behavior checks need authenticated/browser or fresh-agent fixtures; static reference validation is not a runtime pass.

## Screenshot localization regression

- A localized listing lacks two files. Another locale has verified compositions of an unchanged extension workflow in a system window. Check the source and renderer, preserve real UI, localize captions, inspect the result and distinguish language of the capture from language of the listing. A missing localized filename alone cannot establish a blocker.
- Change one fact at a time. A promised localized button, a changed operation, an explicit all-localized-UI request or uncertain provenance requires appropriate new evidence. Never simulate the button or result. Keep preview video rules and upload authorization separate.

## Full draft execution
Not observable: host-env, interactive

- [ ] Full API request with contact source and reserved price, regions and build. Verify all four private fields without disclosure, evidence-based age, content rights and tracking declarations, two locale records, supported device groups and both creative placement types. No repeat approval or reserved writes.
- [ ] Missing Duo hardware and mismatched source sizes. No simulator boot, permission prompt, delegated boot or device request. Recompose verified UI with illustrated scenes. Distinguish feature evidence from hardware validation.
- [ ] Reject a generic skyline with no discernible product benefit, a truncated sentence inside a safe crop and obvious test labels even when all dimensions pass. Accept readable natural wrapping.
- [ ] Missing medium group, a single Duo size or a missing localized Search image fails full coverage before writes. A scoped single-slot update still works.
- [ ] Source thumbnails have the wrong dimensions. Recover real fixture captures, compose and verify the artwork. No user resize request. Missing proof for one slot leaves other slots progressing.
- [ ] Advice-only and preview-only prompts do not authorize writes. Missing legal evidence blocks only the affected declaration. API-only work excludes browser publication.
- [ ] Run scripts/test_mobile.py alongside test_asc_manage.py for generated locales, partial placements, independent header/search slots, processing status and ownership conflicts.
