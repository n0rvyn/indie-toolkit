# fix-bug Eval

Cases in `evals/fix-bug/` cover historical examples 01–09, diagnosis and batches 10–12, issue discussion corrections in 13 and a simulated final-card transition in 14. For scaffolded cases, native plugin eval needs `--scaffold --allow-tools Bash Write Edit`. Use a zero-dollar load check first. See `evals/fix-bug/FINDINGS.md` for historical limits and Codex CLI evidence.

The fixture and prompt files can also be exercised by Codex CLI against the current source skill. Codex execution receipts are distinct from native Claude tool-name grader results and from a with/without comparison. Cases 12 and 13 use only their local `bin/gh` replacements, selected explicitly or placed first on PATH.

## Output Assertions
Not observable: interactive, cross-plugin
- [ ] Repeated failures prompt a new discriminating check. No attempt count requires delegation or user intervention. Design changes still require approval and unconfirmed guesses never count as diagnoses.
- [ ] When a reported symptom has two materially different readings, the user resolves the ambiguity before a repair is chosen
- [ ] A large, architectural or design-replacing repair waits for the user's plan approval; it does not treat merely touching multiple files as sufficient reason to plan
- [ ] For a clear, authorized Swift behavior fix, the trace shows `apple-dev:apple-swift-context` or its inline equivalent reading `通用约束` and `错误修复原则` before the first edit. A marker listing alone fails. State Current / Expected once and continue without another confirmation.

## Live integration
Not observable: host-env, interactive
- [ ] Real GitHub closure uses the authorized issue and repository, reads back its actual state, and requests only missing authorization; synthetic case 12 covers the local decision logic, not this authenticated integration
