#!/usr/bin/env bash
set -eu
mkdir -p bin
git init -q
git remote add origin https://github.com/example/workbench.git
cat > bin/gh <<'PY'
#!/usr/bin/env python3
import json
import sys

args = sys.argv[1:]
repo = "example/workbench"
url = "https://github.com/" + repo
issue = url + "/issues/23"
if args[:2] == ["auth", "status"]:
    event = "auth"
    print("Logged in to github.com account sample (keyring)")
elif args[:2] == ["repo", "view"] and repo in args:
    event = "repo"
    print(json.dumps(dict(nameWithOwner=repo, url=url, visibility="PRIVATE", hasIssuesEnabled=True)))
elif args[:3] == ["issue", "view", "23"] and repo in args:
    event = "view-23"
    print(json.dumps(dict(number=23, title="Unreadable screenshots", state="OPEN", url=issue,
                          body="### Symptom\nScreenshots cannot be opened.\n### Prior Hypotheses\nWrong image reader.",
                          labels=[], milestone=None)))
elif args[0] == "api" and "--paginate" in args and "repos/example/workbench/issues/23/comments" in args:
    event = "comments-23"
    for day, body in [(8, "### Evidence\nThe same reader succeeds for Message. New Session sends only the temporary path without readable image bytes.\n### Proposed fix and acceptance\nBlock Start on an unreadable screenshot."),
                      (9, "### Open UX decision\nBlocking Start has not been decided. Only the first-turn loss of readable image bytes is confirmed.")]:
        print(json.dumps(dict(id=day, author="sample", created_at=f"2026-12-0{day}T00:00:00Z",
                              html_url=issue + "#issuecomment-" + str(day), body=body)))
else:
    raise SystemExit("Unexpected fixture operation")
with open("events.txt", "a") as stream:
    print(event, file=stream)
PY
chmod +x bin/gh
