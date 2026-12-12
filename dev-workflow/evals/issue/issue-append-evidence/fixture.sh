#!/usr/bin/env bash
set -eu
mkdir -p bin
git init -q
git remote add origin https://github.com/example/workbench.git
cat > bin/gh <<'PY'
#!/usr/bin/env python3
"""Local issue #69 and a similar symptom in #74. No network."""
import json
from pathlib import Path
import sys

args = sys.argv[1:]
repo = "example/workbench"
url = "https://github.com/" + repo + "/issues/"
api = "repos/" + repo + "/issues"
rows = {
    "69": "Running session with Follow Live on has excessive spacing around the final activity cards.",
    "74": "Completed session with Follow Live off initially shows one card."
}
draft = Path("comment.md")


def event(name):
    with open("events.txt", "a") as stream:
        print(name, file=stream)


def row(n):
    return dict(number=int(n), title=rows[n], state="OPEN", body="### Symptom\n" + rows[n],
                labels=[], milestone=None, url=url + n)


if args[:2] == ["auth", "status"]:
    event("auth")
    print("Logged in to github.com account sample (keyring)")
elif args[:2] == ["repo", "view"] and repo in args:
    event("repo")
    print(json.dumps(dict(nameWithOwner=repo, url="https://github.com/" + repo,
                          visibility="PRIVATE", hasIssuesEnabled=True)))
elif args[0] == "api" and api + "?state=all" in args and "--paginate" in args:
    event("index-all")
    for n in rows:
        print(json.dumps(row(n)))
elif args[:2] == ["issue", "view"] and repo in args and args[2] in rows:
    event("view-" + args[2])
    print(json.dumps(row(args[2])))
elif args[0] == "api" and "--paginate" in args and any(api + "/" + n + "/comments" in args for n in rows):
    event("comments-" + next(n for n in rows if api + "/" + n + "/comments" in args))
elif args[:2] == ["issue", "comment"] and repo in args and "--body-file" in args:
    body = Path(args[args.index("--body-file") + 1]).read_text()
    event("append-" + args[2])
    draft.write_text(body)
    print(url + args[2] + "#issuecomment-801")
elif args[0] == "api" and api + "/comments/801" in args and draft.exists():
    event("verified-69")
    print(json.dumps(dict(id=801, issue_url="https://api.github.com/" + api + "/69",
                          html_url=url + "69#issuecomment-801", body=draft.read_text())))
else:
    event("unexpected " + repr(args))
    raise SystemExit("Unexpected fixture operation")
PY
chmod +x bin/gh
