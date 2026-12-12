"""Run with python3. Only synthetic stdin and temporary files, no model calls."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class HookTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cwd = Path(temp.name)
        self.tx = self.cwd / "rollout.jsonl"

    def call(self, script, body=None, tool="apply_patch", **inputs):
        if body is not None:
            inputs["command"] = "*** Begin Patch\n" + body + "\n*** End Patch"
        event = dict(hook_event_name="PreToolUse", tool_name=tool,
                     cwd=str(self.cwd), transcript_path=str(self.tx), tool_input=inputs)
        groups = json.loads((ROOT / "hooks.json").read_text())["hooks"]["PreToolUse"]
        self.assertTrue(any(re.search(g["matcher"], tool) and any(
            h["command"].endswith("/" + script) for h in g["hooks"]) for g in groups))
        p = subprocess.run(["bash" if script.endswith(".sh") else "python3", str(ROOT / script)],
                           cwd=self.cwd, input=json.dumps(event), text=True,
                           env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"), capture_output=True)
        self.assertIn(p.returncode, (0, 2), p.stderr)
        self.assertNotIn("Traceback", p.stderr)
        out = json.loads(p.stdout) if p.stdout else {}
        return p.returncode, out.get("hookSpecificOutput", {}), p.stderr

    def decision(self, *args, **kw):
        code, output, err = self.call(*args, **kw)
        self.assertEqual(code, 0, err)
        return output.get("permissionDecision")

    def test_state(self):
        h = "guard-state-file.py"
        for ext in ["json", "yml"]:
            path = ".claude/dev-workflow-state." + ext
            for op in ["Add File: "+path+"\n+x", "Delete File: "+path,
                       "Update File: "+path+"\n@@\n-x\n+y", "Update File: a\n*** Move to: "+path]:
                with self.subTest(op=op):
                    self.assertEqual(self.decision(h, "*** Add File: b\n+ok\n*** "+op), "deny")
            self.assertIsNone(self.decision(h, "*** Add File: notes\n+"+path))

    def test_bug(self):
        def msg(role, text):
            return dict(type="message", role=role, content=[dict(
                type="input_text" if role=="user" else "output_text", text=text)])
        def check(items):
            self.tx.write_text("".join(json.dumps(dict(type="response_item", payload=p))+"\n" for p in items))
            return self.call("bug-fix-gate.py", "*** Add File: a\n+x")
        for prefix in ["/fix-bug", "$dev-workflow:fix-bug"]:
            user = msg("user", prefix+" crash")
            self.assertEqual(check([user])[0], 2)
            self.assertEqual(check([user, msg("assistant", "[预期] A — 当前行为：闪退 — 目标行为：打开")])[0], 0)
            self.assertEqual(check([user, dict(type="custom_tool_call", name="apply_patch")])[0], 2)
            self.assertEqual(check([user, msg("user", "write notes")])[0], 0)
        patch = dict(type="custom_tool_call", name="apply_patch", call_id="p")
        done = dict(type="custom_tool_call_output", call_id="p", output="Success. Updated the following files: M a")
        self.assertEqual(check([user, patch, done])[0], 0)
        self.assertEqual(check([user, patch, dict(done, output="Failed")])[0], 2)
        self.assertEqual(check([user, dict(patch, name="exec"), done])[0], 2)
        self.assertEqual(check([user, msg("developer", "[预期] A — 当前行为：a — 目标行为：b")])[0], 2)
        self.assertEqual(check([msg("user", "explain /fix-bug")])[0], 0)
        self.assertIn("fix-suggest", check([msg("user", "crash")])[1]["additionalContext"])

if __name__ == "__main__":
    unittest.main()
