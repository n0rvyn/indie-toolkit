# Reference audit and Codex pilot · 2026-12-30

## Sources and ownership

All 11 shared Markdown documents are listed by both global entrypoints. The following map describes the existing scope. Automatic loading in this pilot covers UI only.

| Shared file under `~/.agents/references` | Responsibility | Related source or gap |
|---|---|---|
| apple/development.md | Apple project conventions | Installed Swift rules and support entries. Read actual sections rather than a heading list. |
| apple/build.md | Native dependencies and clean builds | Swift build cycle covers local validation. Keep clean CI checks separate. |
| apple/testing.md | Targets and device execution | Physical XCTest cleanup is in xc-ui-test-guide.md §0. Prior review found two timely reads in seven runs. This pilot adds no test runner. |
| apple/asc.md | Store access and media constraints | ASC listing and ASO references describe individual operations. |
| ui.md | Existing screens, mockups and rendering | Resolve visual hierarchy, layout, typography, SwiftUI edits and checklist sections from installed guides. |
| engineering.md | Interfaces and cross-module work | Performance work also points to performance.md. |
| debugging.md | Causal evidence | Evidence collection and verification rules are complementary. |
| evidence.md | Measurement validity | Keep controls distinct from project-specific performance thresholds. |
| performance.md | Baselines and acceptance | Apple profiling guide covers instrumentation. |
| harness-and-gates.md | Tool delivery and permissions | Verify emitted context at the request boundary. |
| model-usage.md | Model sampling and budgets | Limits apply across providers. |

The seven plugin manifests contain 174 Markdown files under reference directories. Apple has 141 at plugin level including nested material and 14 under individual skills. Dev Workflow has 17 at plugin level and two under skills. The scanner checks relative reference links, literal filenames and 42 distinct targets in the Apple topic index. Static search misses directory lookups and generated paths. A filename absent from search does not establish an unused document.

## Consolidation

- The [Swift rules](../../apple-dev/references/apple-swift-rules.md#topic-router-local-references) own the combined topic table and the 13 SwiftUI correctness checks. The skill retains its two entry headings. Profiling, localization, testing and visual design routes are preserved. The UI checklist now has an explicit review route.
- [Glass effect](../../apple-dev/references/external/ios-liquid-glass/view-glasseffect.md) had identical API text under two names. The old path links to the canonical body and retains its extraction and license provenance. After ignoring import timestamps and source footers the scan found no other identical bodies. Similar names such as list.md and form.md cover both API definitions and usage patterns.
- [Design guidance](../../dev-workflow/references/refactoring-ui-distilled.md) owns design decisions. [Part B](../../dev-workflow/references/refactoring-ui.md#part-b--auditable-metrics-per-view-checklist) owns measurable checks. Part C links to the design sections. The visual audit agent keeps its standalone scoring subset with a rule-ID parity test. No installed plugin cache or Claude Code configuration was rewritten.

## Evidence

On Codex 0.180.0, replaying the first matching UI tool output from each of 12 selected Dec 28–29 Codex sessions yielded 10/12 matches initially. One was JSON escaped and one was partial. Handling both yielded 12/12, including a full shared-text refill for the partial read. These were known reads, not an estimate of recall over every UI task.

An isolated app-server used the installed handler code with local canned Responses events. Exact body comparisons passed for a heading-only negative control, a combined shell read, SwiftUI patch attempt, first continuation after automatic compaction, review, manual compaction, reset followed by compaction and a new redesign. The automatic trigger used synthetic usage. The test checks request contents, not patch success. On this machine ten fresh processes per condition took a median 78 ms for a quiet prompt and 97.5 ms for a redesign. The design request added 7,333 bytes, the combined-read supplement 4,119 and full review recovery 12,090. At roughly four bytes per token these correspond to about 1,830, 1,030 and 3,020 approximate tokens. Actual tokenizer counts vary.

A separate text-only Codex exercise compared two baseline answers with one answer given the emitted excerpts in the prompt. The question asked for three layouts for an existing iOS journal, using Coast, with an uneven star and count. Score one point each for a current screenshot or actual view, reuse of Coast components, and optical alignment at display size. Both baselines addressed the latter two. The supplemented answer addressed all three. No images were judged.

| Run | Decisions | Seconds | Input tokens | Cached input | Output tokens |
|---|---:|---:|---:|---:|---:|
| A1 | 2/3 | 22.88 | 23875 | 10240 | 126 |
| A2 | 2/3 | 23.40 | 25679 | 10240 | 133 |
| B | 3/3 | 22.19 | 25899 | 10240 | 139 |

The real exercise tested the content separately from transport. One task cannot establish a general improvement. Input variance prevents attributing the full request delta to the hook.
