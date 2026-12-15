# Choosing a name, subtitle and keyword set

The goal is qualified discovery. A customer who sees the name alone should recognize the product or its job. The visible pair should answer the next purchase question. Hidden keywords can cover useful, accurate vocabulary that does not belong in the customer-facing sentence.

## Make the decision before writing the pitch

1. Identify the purchasing situation and the cost of a wrong download. Extract the words buyers actually used, who said them, when and in which market. Keep search terms from first-party data, verbatim buyer language, peer language and researcher guesses in separate columns. Check the claimed task against the shipping product. Record the critical limitation, strongest credible alternative and a counterexample to your initial idea.
2. Choose a primary intent, secondary intent and an attractive but unsuitable adjacent intent. Do this before comparing names. For each, record the source, query, required concepts, direct alternatives observed, and whether to serve or exclude it. A negative control is a success when the copy **avoids** that audience. No query-volume assumption from a result count. A query with few direct substitutes can mean unusual wording. When the relevant term is absent from the sample, inspect the top results before treating it as an opportunity.
3. Compare what people see today with what they need to decide. Examine the real search result where available, then the product page and first screenshot. Read the name alone, then add the subtitle, then the first visual. Record what each adds. If the visual contradicts the offer, a name change alone cannot fix that. Report display widths or truncation only from the actual rendered surface.

## Build the comparison

Use one brief per market, platform and locale. Include an unchanged control plus these distinct challengers for a full review, adapting them to the evidence.

| Direction | What it tests | Failure to look for |
|---|---|---|
| Brand plus recognizable category or task | Can a stranger recognize the product among direct substitutes? | Generic title that resembles a peer or broadens scope |
| Brand plus purchase benefit | Does the name answer a real objection or show the outcome? | A claim the product cannot deliver, or a promise every peer makes |
| Short name with a stronger subtitle | Can the subtitle carry the job while preserving recognition? | Missing context when only the name appears |

For a locked brand or name, respect the exact constraint and compare distinct subtitle strategies. For prelaunch use the approved working name as the control and mark performance unknown. Include the editable draft separately if it differs from the public release. For an owner requesting a narrower scope, explain which comparison is omitted. Do not manufacture variants by changing punctuation or word order. Include a natural longer challenger when useful space remains. Discard a challenger if it only adds redundant words. The owner chooses any rename.

**Two passes.** First hold the keyword field and assets constant to isolate what moving terms does to the visible promise. Then reallocate keywords for each surviving pair. Track each addition, removal, buyer source, technical proof and lost intent. Check repeats against both visible fields, category and company. A term moved from keywords to the title changes prominence. It does not create new vocabulary. Keep short forms, plurals and script variants separate unless there is a reason to group them. Do not assume English segmentation in other markets.

## Use the tool

Start with [the synthetic brief](positioning-example.json). Replace all synthetic data. Supply literal variants in concepts and list required concepts in queries.needs. Mark queries.intent as primary, secondary or exclude. The tool compares visible words alone, the same pair with baseline keywords held fixed, and each proposed full set in one run. The aliases are your editorial judgment, so disclose ambiguous mappings. Use null for unknown baseline keywords. Preserve the exact ASC text for an observed baseline. Use exclude for unsupported claims or misleading terms, reserved for existing category/company vocabulary. Provide peer IDs as strings, exact localized names and a reason for each keyword. Keep sensitive sources private.

```sh
python3 scripts/positioning.py brief.json --samples first.jsonl second.jsonl > comparison.md
```

Use the two original catalog files from this market. Without --samples, the offline pass makes no catalog claims. For a new app use a target identifier absent from the samples and label prelaunch explicitly. The tool reports visible vs hidden coverage, length, field moves, literal keyword changes, repeated concepts and observed name conflicts. It cannot validate the truth of the brief, simulate indexing, establish name availability, judge grammar or predict rankings. Output is diagnostic so rejected variants remain visible. Fix every flagged error before proposing a candidate. Resolve warnings individually. Name collision checking also needs fresh exact and distinctive-fragment searches in the intended markets, with target ID excluded. Inspect visually similar spellings and translations manually.

### Worked interpretation of the synthetic brief

The existing Pinepath pair mentions planning but leaves offline access hidden and says nothing about maps. Both long candidates put one intent in the name and the other in the subtitle. The category candidate contains a direct peer's entire name. The short candidate answers the primary need in the subtitle but hides planning. If the supplied hiking-without-signal question is representative and saved maps work offline, test the benefit candidate against the short candidate. If only downloaded areas work, explain that prerequisite and narrow the promise. If real evidence favors existing brand navigation, prefer the short control. Exclude cycling even though it would add a query match. This is an example of reasoning, not a prescription to choose the benefit version.

## Owner-facing decision

Show the exact baseline and challengers together, including characters used and remaining for each visible field, comma-inclusive keyword bytes, field moves, gains, losses, supporting observation and serious downside. Show the strongest rejected option. Read every pair as natural local language, not a list of nouns. Call out a peer it risks resembling and where the buyer could misunderstand it. Reject unsupported promises, irrelevant traffic and unresolved rights issues before weighing clarity. Use actual audience evidence to break ties. Keep the lower-risk control when evidence cannot distinguish two equally clear options, and state what new evidence would change that call.

For the preferred option show the complete first impression, not just the name. Include subtitle, first visual, price or paywall facts outside the metadata, and the opening sentence. Explain each unused stretch of title space by naming the strongest omitted phrase and why it belongs elsewhere. Keep the hypothesis, measurement window and guardrail separate from the creative judgment. A release changing several fields only measures the combined observation. Never represent the tool as a ranking experiment.
