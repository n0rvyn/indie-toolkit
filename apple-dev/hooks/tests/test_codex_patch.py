"""Run with python3. Only synthetic stdin and temporary files, no model calls."""
import json
import os
from pathlib import Path
import re
import shlex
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
        self.swift = self.cwd / "A.swift"
        self.swift.write_text("#Preview { A() }\n")

    def call(self, script, body=None, tool="apply_patch", **inputs):
        if body is not None:
            inputs["command"] = "*** Begin Patch\n" + body + "\n*** End Patch"
        event = dict(hook_event_name="PreToolUse", tool_name=tool,
                     cwd=str(self.cwd), transcript_path=str(self.tx), tool_input=inputs)
        groups = json.loads((ROOT / "hooks.json").read_text())["hooks"]["PreToolUse"]
        commands = [shlex.split(h["command"]) for g in groups if re.search(g["matcher"], tool)
                    for h in g["hooks"] if shlex.split(h["command"])[-1].endswith("/" + script)]
        self.assertEqual(len(commands), 1)
        argv = [arg.replace("${CLAUDE_PLUGIN_ROOT}", str(ROOT.parent)) for arg in commands[0]]
        p = subprocess.run(argv,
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

    def test_project(self):
        h = "protect-pbxproj.sh"
        for line in ["Add File: A/project.pbxproj\n+x", "Delete File: A.xcworkspace/x",
                     "Update File: A/project.pbxproj\n@@\n-x\n+y",
                     "Update File: x\n*** Move to: A B/project.pbxproj"]:
            with self.subTest(line=line):
                self.assertEqual(self.decision(h, "*** Add File: a\n+ok\n*** "+line), "deny")
        self.assertIsNone(self.decision(h, "*** Add File: notes\n+*** Delete File: a.pbxproj"))

    def test_project_path_boundaries(self):
        for name in ("docs/project.pbxproj.md", "docs/App.xcworkspace.md", "App.xcworkspace-old/x"):
            with self.subTest(name=name):
                self.assertIsNone(self.decision("protect-pbxproj.sh", "*** Add File: " + name + "\n+x"))
        self.assertEqual(self.decision("protect-pbxproj.sh",
                         "*** Update File: A.xcworkspace/NOTES.md\n@@\n-x\n+y"), "deny")

    def test_preview(self):
        h = "protect-preview.sh"
        for patch in ["*** Delete File: A.swift", "*** Update File: A.swift\n@@\n-#Preview { A() }\n+x",
                      "*** Update File: A.swift\n*** Move to: a.txt",
                      "*** Add File: A.swift\n+replacement"]:
            with self.subTest(patch=patch):
                self.assertEqual(self.decision(h, patch), "deny")
        self.assertIsNone(self.decision(h, "*** Update File: A.swift\n*** Move to: B.swift"))
        self.assertIsNone(self.decision(h, "*** Update File: A.swift\n@@\n-#Preview { A() }\n+#Preview { B() }"))

    def test_claude_preview(self):
        for text, want in [("struct A {}", "ask"), ("#Preview {}", None)]:
            self.assertEqual(self.decision("protect-preview.sh", tool="Write",
                                          file_path=str(self.swift), content=text), want)

    def test_swift(self):
        h = "swift-rule-detectors.py"
        self.assertIn("swift-rules", self.call(h, "*** Add File: doc\n+foo\n*** Add File: FooTests.swift\n+import Testing")[1]["additionalContext"])
        for code, expected in [("let f: (() -> Void)? = nil", "memberwise"),
                               ("@Test func works() {}", "totalTestCount"),
                               ("import Testing", "依赖 XCTestCase"),
                               ("LazyVStack {}", "可访问性树")]:
            out = self.call(h, "*** Add File: DemoUITests/A.swift\n+" + code)[1]
            self.assertEqual(out["hookEventName"], "PreToolUse")
            self.assertIn(expected, out["additionalContext"])
        self.assertFalse(self.call(h, "*** Delete File: A.swift")[1])

if __name__ == "__main__":
    unittest.main()
