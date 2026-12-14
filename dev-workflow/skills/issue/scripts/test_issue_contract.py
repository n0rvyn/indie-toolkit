"""Run with python3 -B dev-workflow/skills/issue/scripts/test_issue_contract.py."""
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from verify_write import verify


PLUGIN = Path(__file__).resolve().parents[3]
REPO = "example/workbench"
URL = f"https://github.com/{REPO}/issues/64"
COMMENT = URL + "#issuecomment-801"
DRAFT = "### Evidence\n中文 · 708 activities\n"
ISSUE = dict(number=64, title="Follow Live", state="open", html_url=URL,
             labels=[{"name": "bug"}, {"name": "P0"}], body=DRAFT)
REPLY = dict(id=801, issue_url=f"https://api.github.com/repos/{REPO}/issues/64",
             html_url=COMMENT, body=DRAFT)


class Readback(unittest.TestCase):
    def check(self, result, comment=False, draft=DRAFT):
        options = dict(number=64) if comment else dict(title="Follow Live", labels=["bug", "P0"])
        endpoint = "comments/801" if comment else "64"
        with patch("verify_write.subprocess.run") as run:
            run.return_value.stdout = json.dumps(result)
            try:
                return verify(REPO, COMMENT if comment else URL, draft, **options)
            finally:
                run.assert_called_once_with(
                    ["gh", "api", "--hostname", "github.com", f"repos/{REPO}/issues/{endpoint}"],
                    check=True, capture_output=True, encoding="utf-8")

    def test_exact_issue_and_comment(self):
        self.assertEqual(self.check(ISSUE), URL)
        self.assertEqual(self.check(dict(REPLY, body=DRAFT.replace("\n", "\r\n")), True), COMMENT)

    def test_wrong_destination_or_kind_never_contacts_github(self):
        with patch("verify_write.subprocess.run") as run:
            for url, options in [
                (URL.replace(REPO, "example/content"), dict(title="Follow Live")),
                (COMMENT, dict(number=23)), (URL, dict(number=64)),
                (COMMENT, dict(title="Follow Live")), (URL + "?other", dict(title="Follow Live")),
            ]:
                with self.subTest(url=url), self.assertRaises(ValueError):
                    verify(REPO, url, DRAFT, **options)
            run.assert_not_called()

    def test_reject_stale_or_partial_issue(self):
        for change in [dict(number=65), dict(title="Different"), dict(state="closed"),
                       dict(labels=[{"name": "bug"}]), dict(body=DRAFT.replace("708", "70")),
                       dict(html_url=URL + "0"), dict(pull_request={})]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.check(dict(ISSUE, **change))

    def test_reject_misplaced_comment_or_hidden_body_difference(self):
        for change in [dict(id=802), dict(issue_url=REPLY["issue_url"] + "1"),
                       dict(body=DRAFT + " "), dict(body=""), dict(body=None)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.check(dict(REPLY, **change), True)

    def test_failed_read_never_repeats_write(self):
        with patch("verify_write.subprocess.run", side_effect=subprocess.CalledProcessError(1, "gh")) as run:
            with self.assertRaises(subprocess.CalledProcessError):
                verify(REPO, COMMENT, DRAFT, number=64)
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0][:2], ["gh", "api"])


class Handoff(unittest.TestCase):
    def test_shared_record_and_consumers(self):
        source = (PLUGIN / "references/github-issues.md").read_text()
        fields = set(re.findall(r"^-[ ]`### ([^`]+)`", source, re.M))
        self.assertTrue({"Symptom", "Evidence", "Prior Hypotheses", "Approved Decisions",
                         "Proposed Changes", "Acceptance"} <= fields)
        self.assertIn('gh issue view "$number" --repo "$repo"', source)
        self.assertIn('gh api --paginate "repos/$repo/issues/$number/comments"', source)
        for path in ["skills/issue/SKILL.md", "skills/fix-bug/SKILL.md", "references/multi-issue-loop.md"]:
            text = (PLUGIN / path).read_text()
            self.assertIn("github-issues.md", text, path)
        for path in ["skills/fix-bug/SKILL.md", "agents/bug-diagnoser.md",
                     "skills/write-plan/SKILL.md", "references/multi-issue-loop.md"]:
            text = (PLUGIN / path).read_text().lower()
            for item in ("approved decisions", "unresolved proposals"):
                self.assertIn(item, text, path)
        self.assertIn("未批准的提案", (PLUGIN / "agents/plan-verifier.md").read_text())

    def test_closure_handoff(self):
        for path in ("skills/issue/SKILL.md", "skills/fix-bug/SKILL.md", "references/multi-issue-loop.md"):
            text = (PLUGIN / path).read_text()
            self.assertIn("Resolve a GitHub issue", text, path)
            self.assertNotIn("gh issue close", text, path)
        source = (PLUGIN / "references/github-issues.md").read_text()
        section = source.split("## Resolve a GitHub issue", 1)[1]
        for phrase in ("ask once", "leave it open", "already closed", "CLOSED", "COMPLETED"):
            self.assertIn(phrase, section)

    def test_documented_close_and_readback_with_local_gh(self):
        source = (PLUGIN / "references/github-issues.md").read_text()
        lines = source.split("## Resolve a GitHub issue", 1)[1].splitlines()
        commands = [shlex.split(line) for line in lines if line.startswith("gh ")]
        self.assertEqual(commands, [
            ["gh", "issue", "close", "$number", "--repo", "$repo", "--reason", "completed"],
            ["gh", "issue", "view", "$number", "--repo", "$repo", "--json", "number,url,state,stateReason"],
        ])
        fixture = (PLUGIN / "evals/fix-bug/12-authorized-batch-actions/fixture.sh").read_text()
        # Extract only the local CLI double. Never invoke git or a real gh.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake = root / "bin/gh"
            fake.parent.mkdir()
            fake.write_text(fixture.split("cat > bin/gh <<'EOF'\n", 1)[1].split("\nEOF", 1)[0])
            state = root / "issues.json"
            state.write_text(json.dumps({"21": "OPEN", "22": "OPEN"}))
            values = {"$number": "21", "$repo": REPO}
            for command in commands:
                args = [values.get(arg, arg) for arg in command[1:]]
                output = subprocess.check_output([sys.executable, str(fake), *args], text=True)
            result = json.loads(output)
            self.assertEqual((result["number"], result["url"], result["state"], result["stateReason"]),
                             (21, f"https://github.com/{REPO}/issues/21", "CLOSED", "COMPLETED"))
            self.assertEqual(json.loads(state.read_text()), {"21": "CLOSED", "22": "OPEN"})

    def test_no_unchecked_write_in_phase_archival(self):
        phase = (PLUGIN / "skills/run-phase/SKILL.md").read_text()
        self.assertIn("dev-workflow:issue", phase)
        self.assertNotIn("gh issue create", phase)
        intake = (PLUGIN / "skills/issue/SKILL.md").read_text()
        self.assertIn("gh issue comment", intake)
        self.assertIn("scripts/verify_write.py", intake)
        self.assertNotIn("3-5 falsifiable", intake)


if __name__ == "__main__":
    unittest.main()
