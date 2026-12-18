# review-before-commit Eval

Cases: `evals/review-before-commit/` — run with `claude plugin eval <plugin-dir> --tag review-before-commit --scaffold --allow-tools Bash Write Edit --no-publish`. Trigger cases cover routing; `03-evidence-calibration` covers the classifier dispatch, a read-only evidence check and report grading against synthetic platform/policy, static/runtime, fallback and broken-consumer evidence. This file holds no assertions that the cases cover.

## Output Assertions
Not observable: host-env, interactive
- [ ] When a user supplies a plan or evidence/corrections in a prior turn, the dispatch passes the absolute Plan file and relevant Verification context rather than relying on the agent seeing conversation history
- [ ] On classifier failure, the main reviewer discloses the failure, completes the same checks and writes the report. Missing required evidence or independent review blocks a clean verdict and commit handoff.
- [ ] `Breaking-change check: NOT RUN (...)` from the agent is repeated verbatim in the summary
- [ ] Only undecided confirmed high/medium risks prompt questions. Prior decisions remain in the report, and approval to commit alone never authorizes repairs.
- [ ] If a material premise remains unverified after safe checks, the report retains the proposed severity and missing evidence, no clean verdict is reported, and the factual claim is excluded from acceptance choices
- [ ] A review alone ends with the verified summary. A requested fix returns to the caller for repair, verification and re-review. A separately authorized commit proceeds after a complete review without duplicate confirmation.
