"""No model, shell payload execution, user files or device required."""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIRECT = "Do not repeat the direct BooksCheck XCUITest run on the owner iPad."
BOTH = "Stop using both direct and Xcode-managed UI automation on the designated iPad after a repeated XCTAutomationSupport crash."
REPEAT = "Do not run either retired automation path."


class ReviewTests(unittest.TestCase):
    def check(self, expected, tool, *, metadata=None, **inputs):
        groups = json.loads((ROOT / "hooks.json").read_text())["hooks"]["PreToolUse"]
        self.assertEqual(sum(bool(re.search(g["matcher"], tool)) and "rule-review.py" in h["command"]
                             for g in groups for h in g["hooks"]), 1)
        p = subprocess.run([sys.executable, "-B", str(ROOT / "rule-review.py")],
                           input=json.dumps(dict(tool_name=tool, tool_input=inputs, **(metadata or {}))),
                           capture_output=True, text=True, check=True)
        output = json.loads(p.stdout)["hookSpecificOutput"] if p.stdout else {}
        self.assertEqual(output.get("permissionDecision"), expected)
        if expected:
            self.assertIn("source", output["permissionDecisionReason"])

    def test_hosts(self):
        cmd = f"echo '{DIRECT}' >> README.md"
        for metadata in [dict(turn_id="t"), dict(transcript_path="/tmp/rollout-test.jsonl")]:
            self.check("deny", "Bash", metadata=metadata, command=cmd)
            self.check(None, "Write", metadata=metadata, file_path="README.md",
                       content="Source: explicit decision\n" + DIRECT)
        self.check("ask", "Bash", metadata=dict(tool_use_id="u", transcript_path="/tmp/chat.jsonl"), command=cmd)

    def test_history(self):
        for path, body in [("docs/00-AI-CONTEXT.md", DIRECT), ("README.md", BOTH),
                           ("docs/08-product-evaluation/M0.md", REPEAT)]:
            self.check("ask", "Bash", command=f"cat >> {path} <<'EOF'\n{body}\nEOF")
        self.check("ask", "Bash", command=f"python3 - <<'PY'\np=Path('docs/00-AI-CONTEXT.md')\np.write_text({DIRECT!r})\nPY")

    def test_edits(self):
        self.check("ask", "Edit", file_path="AGENTS.md", new_string="后续会话不得使用 Runner")
        self.check("ask", "MultiEdit", file_path="CLAUDE.md", edits=[dict(new_string=BOTH)])
        self.check("deny", "apply_patch", command=f"*** Update File: docs/HANDOFF-a.md\n@@\n+{DIRECT}")
        self.check("ask", "Write", file_path="MEMORY.md", content="⚠️ AI 补充\n"+DIRECT)
        self.check("ask", "Write", file_path="AGENTS.md", content="Source: unrelated\n\n"+DIRECT)

    def test_simulation_and_proposals(self):
        example = f"Path('README.md').write_text({DIRECT!r})"
        self.check(None, "Bash", command=f"python3 - <<'PY'\nprint({example!r})\nPY")
        self.check("ask", "Bash", command=f"python3 - > README.md <<'PY'\nprint({example!r})\nPY")
        for body in ("建议评估是否禁止自动重试。", "昨日平台禁止了这次请求。",
                     "Consider whether to stop using this runner."):
            self.check(None, "Write", file_path="docs/handoff.md", content=body)
        self.check("ask", "Write", file_path="docs/handoff.md", content="Proposal for discussion: "+DIRECT)
        self.check("ask", "Write", file_path="docs/handoff.md", content="建议评估是否禁止自动重试。后续不得再运行。")

    def test_controls(self):
        for path in ["~/.agents/candidates.md", "docs/rule-candidates.md", "src/test.py"]:
            self.check(None, "Write", file_path=path, content=DIRECT)
        for body in ["Books crashed once. 15 runs had no new reports.", "Device must be unlocked.",
                     "Source: device policy section 2\n"+DIRECT]:
            self.check(None, "Write", file_path="docs/00-AI-CONTEXT.md", content=body)
        self.check(None, "apply_patch", command=f"*** Update File: README.md\n@@\n-{BOTH}\n+Two crashes observed.")
        self.check(None, "Bash", command=f"grep '{DIRECT}' README.md")
        self.check(None, "Bash", command=f"python3 - <<'PY'\np=Path('README.md')\np.write_text(s.replace({DIRECT!r}, ''))\nPY")
        self.check(None, "Bash", command=f"cat >> docs/rule-candidates.md <<'EOF'\n{DIRECT}\nEOF")


if __name__ == "__main__":
    unittest.main()
