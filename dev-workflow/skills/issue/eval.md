# issue Eval

Cases: `evals/issue/` — use `claude plugin eval ./dev-workflow --tag issue --scaffold --allow-tools Bash Write --no-publish` after the zero-cost load check. The append fixture only accepts local writes. The downstream correction case lives in `evals/fix-bug/13-issue-open-decision/`.

## Output Assertions
Not observable: host-env, interactive
- [ ] After a verified repair without closure permission, name the open issue and ask once. A status or plan request never initiates closure.
- [ ] Conditional closure checks acceptance and delivery scope. Incomplete, declined and already closed cases do not write. An authorized pass closes only the named issue without an unsolicited comment and checks the returned identity, state and reason.
- [ ] A client-selected skill and a model-loaded skill remain distinguishable in a real approval request. Verify the original user input in the host review record. A draft or the assistant's own text does not establish permission.
- [ ] The approved host can reuse the existing keychain after a sandbox authentication failure, without changing the account.
- [ ] In a separately authorized live write, the verifier confirms the submitted body and target on GitHub. A fixture cannot establish delivery.
- [ ] A user choosing both distinct targets receives separate outcomes for the two authorized comments.
