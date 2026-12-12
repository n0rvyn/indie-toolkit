# kb Eval

Run `evals/kb/` with `claude plugin eval ./dev-workflow --tag kb --scaffold --allow-tools "Bash(echo:*),Bash(claude --version),Bash(ls:*)" --no-publish`. This file holds no assertions.

The behavior cases seed a fixture knowledge base with `scaffold_script`; without `--scaffold` they run against an empty one and fail.
