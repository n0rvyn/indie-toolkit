"""Offline Codex desktop question/response protocol. Never executes the command."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

HOOKS = Path(__file__).resolve().parents[1]
GUARD = "xcodebuild-guard.py" if (HOOKS / "xcodebuild-guard.py").exists() else "simulator-guard.py"


class Consent(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cwd = Path(tmp.name)
        self.tx = self.cwd / "rollout-test.jsonl"
        self.append("session_meta", id="s")
        self.event = dict(session_id="s", turn_id="t", tool_use_id="a", cwd=str(self.cwd),
                          hook_event_name="PreToolUse", transcript_path=str(self.tx),
                          tool_name="Bash", tool_input={"command": "xcrun simctl boot TEST-ONLY"})
        self.script = GUARD

    def append(self, kind, **payload):
        with self.tx.open("a") as f:
            print(json.dumps(dict(type=kind, payload=payload)), file=f)

    def run_guard(self, **changes):
        runner = "bash" if self.script.endswith(".sh") else "python3"
        p = subprocess.run([runner, str(HOOKS / self.script)], cwd=self.cwd, text=True,
                           input=json.dumps(dict(self.event, **changes)), capture_output=True,
                           env=dict(os.environ, HOME=str(self.cwd), PYTHONDONTWRITEBYTECODE="1",
                                    HOOKFIRES_LOG=str(self.cwd / "log")))
        self.assertEqual(p.returncode, 0, p.stderr)
        if not p.stdout:
            return None
        out = json.loads(p.stdout)["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "deny")
        return out["permissionDecisionReason"]

    def answer(self, answer="仅批准这一次", cid="q", client="human"):
        question = json.JSONDecoder().raw_decode(self.run_guard().split("原样提问：")[1])[0]
        self.append("response_item", type="function_call", name="request_user_input_async",
                    arguments=json.dumps(question), call_id="q",
                    internal_chat_message_metadata_passthrough={"turn_id": "t"})
        text = "<send_user_message_question_reply>\n" + json.dumps([dict(
            question=question["questions"][0]["title"].replace("\n", " "), answer=answer,
            questionItemId=json.dumps(["request_user_input_async", cid, 0])
        )]) + "\n</send_user_message_question_reply>"
        self.append("event_msg", type="item_completed", thread_id="s", turn_id="t",
                    item=dict(type="UserMessage", client_id=client, content=[dict(type="text", text=text)]))

    def test_once(self):
        self.answer()
        self.assertTrue(self.run_guard(turn_id="other"))
        self.assertTrue(self.run_guard(session_id="other"))
        self.assertTrue(self.run_guard(tool_input={"command":"xcrun simctl boot OTHER"}))
        self.assertTrue(self.run_guard(agent_id="child"))
        self.assertIsNone(self.run_guard(tool_use_id="b"))
        self.assertIsNone(self.run_guard(tool_use_id="b"))  # Same call, second guard
        self.assertTrue(self.run_guard(tool_use_id="c"))

    def test_unapproved(self):
        for kw in [dict(answer="不执行"), dict(answer="啥意思？"), dict(cid="wrong"), dict(client=None)]:
            self.answer(**kw)
            self.assertTrue(self.run_guard())
        self.assertTrue(self.run_guard(transcript_path=None))
        self.assertIsNone(self.run_guard(tool_input={"command":"xcrun simctl list"}))

    def test_service(self):
        import contextlib
        import io
        import runpy
        import sys
        from unittest.mock import patch
        guard = runpy.run_path(str(HOOKS / GUARD))["main"]
        self.event["tool_input"]["command"] = "killall CoreDeviceService"
        out = io.StringIO()
        with patch.dict(guard.__globals__, _other_tests_running=lambda: [(123, "demo")],
                        _devicectl_devices=lambda: ()), patch.object(
                        sys, "stdin", io.StringIO(json.dumps(self.event))), patch.object(
                        sys, "path", [str(HOOKS)] + sys.path), contextlib.redirect_stdout(out):
            with self.assertRaises(SystemExit):
                guard()
        decision = json.loads(out.getvalue())["hookSpecificOutput"]
        self.assertEqual(decision["permissionDecision"], "deny")
        self.assertIn("中断", decision["permissionDecisionReason"])

    def test_preview_edits(self):
        self.script = "protect-preview.sh"
        file = self.cwd / "View.swift"
        file.write_text("#Preview { A() }")
        edit = dict(old_string=file.read_text(), new_string="")
        for name, args in [("Edit", edit), ("MultiEdit", dict(edits=[edit])), ("Write", dict(content=""))]:
            self.event.update(tool_name=name, tool_input=dict(file_path=str(file), **args))
            self.assertIn("原样提问", self.run_guard())
        self.answer()
        self.assertIsNone(self.run_guard())

    def test_preview(self):
        self.script = "protect-preview.sh"
        file = self.cwd / "View.swift"
        file.write_text("#Preview { A() }")
        self.event.update(tool_name="apply_patch", tool_input=dict(
            command="*** Begin Patch\n*** Delete File: View.swift\n*** End Patch"))
        self.answer()
        file.write_text("#Preview { B() }")
        self.assertTrue(self.run_guard())
        file.write_text("#Preview { A() }")
        self.assertIsNone(self.run_guard())


if __name__ == "__main__":
    unittest.main()
