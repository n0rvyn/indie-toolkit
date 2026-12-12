#!/usr/bin/env python3
"""Verify one GitHub issue or comment using read-only gh requests. Never retry a write."""

import argparse
import json
from pathlib import Path
import re
import subprocess


def verify(repo, url, draft, *, title=None, labels=(), number=None):
    if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repo) or repo.split("/")[1] in (".", ".."):
        raise ValueError("invalid OWNER/REPO")
    match = re.fullmatch(r"https://github\.com/" + re.escape(repo) +
                         r"/issues/([1-9][0-9]*)(?:#issuecomment-([1-9][0-9]*))?", url)
    if not match:
        raise ValueError("unexpected destination or URL")
    issue, comment = match.groups()
    if number is not None:
        if str(number) != issue or not comment or title is not None or labels:
            raise ValueError("expected a comment on the specified issue")
        endpoint = f"repos/{repo}/issues/comments/{comment}"
    else:
        if comment or not title:
            raise ValueError("expected a newly created issue and title")
        endpoint = f"repos/{repo}/issues/{issue}"

    result = subprocess.run(["gh", "api", "--hostname", "github.com", endpoint],
                            check=True, capture_output=True, encoding="utf-8")
    record = json.loads(result.stdout)
    if not isinstance(record, dict) or record.get("html_url") != url:
        raise ValueError("readback URL mismatch")
    if comment:
        if (str(record.get("id")) != comment or
                record.get("issue_url") != f"https://api.github.com/repos/{repo}/issues/{issue}"):
            raise ValueError("comment ID or parent mismatch")
    else:
        if "pull_request" in record or str(record.get("number")) != issue:
            raise ValueError("issue identity mismatch")
        if record.get("state") != "open" or record.get("title") != title:
            raise ValueError("issue state or title mismatch")
        actual = {label["name"] for label in record.get("labels", [])}
        missing = set(labels) - actual
        if missing:
            raise ValueError("missing requested labels: " + ", ".join(sorted(missing)))
    body = record.get("body")
    if not draft.strip() or not isinstance(body, str) or body.replace("\r\n", "\n").rstrip("\n") != draft.rstrip("\n"):
        raise ValueError("empty draft or body mismatch")
    return url


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--url", required=True)
    parser.add_argument("--body-file", type=Path, required=True)
    kind = parser.add_mutually_exclusive_group(required=True)
    kind.add_argument("--issue", type=int, help="expected parent number for a comment")
    kind.add_argument("--title", help="expected title for a new issue")
    parser.add_argument("--label", action="append", default=[])
    args = parser.parse_args()
    try:
        url = verify(args.repo, args.url, args.body_file.read_text(encoding="utf-8"),
                     title=args.title, labels=args.label, number=args.issue)
    except subprocess.CalledProcessError as exc:
        parser.exit(1, f"Unverified: gh read failed (exit {exc.returncode}). Check access before reconciling.\n")
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(1, f"Unverified: {exc}. Reconcile before any further write.\n")
    print("Verified", url)


if __name__ == "__main__":
    main()
