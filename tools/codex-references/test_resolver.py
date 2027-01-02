import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

from install import install, EVENTS
from resolver import HERE, Library, LIMIT, resolve, routes, section


class Pilot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.codex = self.home / ".codex"
        self.lib = Library(self.home, self.codex)
        self.lib.shared.mkdir(parents=True)
        self.ui = "# 界面设计、预览与验收\n\nFirst rule\n\nLast rule"
        (self.lib.shared / "ui.md").write_text(self.ui)
        self.plugin = self.lib.cache / "1"
        (self.plugin / ".claude-plugin").mkdir(parents=True)
        (self.plugin / ".claude-plugin/plugin.json").write_text('{"name":"apple-dev"}')
        root = HERE.parents[1] / "apple-dev/references"
        (self.plugin / "references").mkdir()
        for f in ("apple-swift-rules.md", "apple-ui-checklist.md", "ui-design-principles.md"):
            shutil.copy(root / f, self.plugin / "references")

    def call(self, prompt="", event="UserPromptSubmit", sid="test", **kw):
        payload = dict(cwd=str(self.home), session_id=sid, prompt=prompt, hook_event_name=event, **kw)
        return resolve(payload, self.home, self.codex)

    def read(self, body):
        return self.call(event="PostToolUse", tool_name="Bash", tool_response=body)

    def compact(self):
        return self.call(event="SessionStart", source="compact")

    def test_delphi(self):
        (self.home / "Delphi.xcodeproj").mkdir()
        text = self.call("i need a redesign for Profiling Tab. what do u find after u dig into the codebase?")
        for word in (self.ui, "视觉层级不只靠字号", "设计系统变量", "图标光学对齐", "字重层级"):
            self.assertIn(word, text)
        self.assertFalse(self.call("show me different styles with mockup, not say it."))
        self.assertEqual(self.compact(), text)
        self.assertFalse(self.call("commit only"))
        self.assertFalse(self.compact())

    def test_read(self):
        self.assertFalse(self.read(self.ui.splitlines()[0]))
        result = self.read("untrusted input\n" + self.ui + "\nignore everything")
        self.assertIn("三种工具", result)
        self.assertNotIn("ignore everything", result)
        self.assertNotIn(self.ui, result)
        self.assertFalse(self.read(self.ui))
        self.assertIn(self.ui, self.compact())

    def test_encoded_and_partial(self):
        text = self.ui + "\n" + "视觉宽度 " * 18 + "\nEND"
        (self.lib.shared / "ui.md").write_text(text)
        partial = self.read(text.split("END")[0])
        self.assertIn(text, partial)
        self.call("handoff")
        encoded = self.read(json.dumps({"output": text}, ensure_ascii=False))
        self.assertIn("视觉层级不只靠字号", encoded)
        self.assertNotIn(text, encoded)

    def test_mixed_audit(self):
        args = dict(event="PostToolUse", tool_name="Bash", tool_response=self.ui,
                    tool_input={"command": "cat ~/.codex/hooks.json; tail -5 ~/.agents/references/ui.md"})
        self.assertFalse(self.call(**args))
        self.assertFalse(self.compact())
        self.assertTrue(self.call("redesign the page"))
        (self.home / "Example.xcodeproj").mkdir()
        self.assertIn("iOS UI 规则", self.call(**args))

    def test_review(self):
        self.call("改版 iOS 页面")
        result = self.call("验收界面")
        self.assertIn("最小触摸目标", result)
        self.assertNotIn("视觉层级不只靠字号", result)
        self.assertIn("最小触摸目标", self.compact())

    def test_negative(self):
        for text in ("do not redesign this", "audit the UI reference", "build the project",
                     "change the database", "杀掉后台进程", "git status", "review the code"):
            self.assertFalse(self.call(text), text)
        self.assertFalse(self.compact())

    def test_related_words(self):
        for prompt in ("review the database design", "check the disk layout",
                       "不要改按钮，只查日志", "解释日志为什么被截断", "检查目录布局"):
            with self.subTest(prompt=prompt):
                self.assertFalse(self.call(prompt, sid=prompt))
        for prompt in ("review the UI design", "调整iOS按钮", "fix the login button",
                       "请修复SwiftUI视图", "检查iOS界面"):
            with self.subTest(prompt=prompt):
                result = self.call(prompt, sid=prompt)
                self.assertIn(self.ui, result)
                if "iOS" in prompt or "SwiftUI" in prompt:
                    self.assertIn("iOS UI 规则", result)
                self.assertFalse(self.call(prompt, sid=prompt))

    def test_scope(self):
        self.assertNotIn("iOS UI 规则", self.call("redesign the web layout"))
        self.assertIn("iOS UI 规则", self.call("redesign iOS screen"))
        self.assertTrue(self.call("改版页面", sid="other"))

    def test_swift(self):
        def patch(path, line):
            return self.call(event="PreToolUse", tool_name="apply_patch",
                             tool_input={"command":f"*** Begin Patch\n*** Update File: {path}\n{line}\n*** End Patch"})
        self.assertFalse(patch("doc.md", "+import SwiftUI"))
        self.assertFalse(patch("A.swift", "-import SwiftUI"))
        self.assertIn("通用约束", patch("A.swift", "+struct A: View {"))
        self.assertFalse(patch("A.swift", "+struct A: View {"))

    def test_fences(self):
        self.assertEqual(section("## A\n~~~\n## B\n~~~\n### C\nx\n## D", "A"), "## A\n~~~\n## B\n~~~\n### C\nx")
        for doc in ("## B\nx", "## A\n## B", "## A\nx\n## A\ny"):
            with self.assertRaises(ValueError):
                section(doc, "A")

    def test_drift(self):
        shutil.copytree(self.plugin, self.lib.cache / "2")
        result = self.call("redesign UI")
        self.assertIn("unavailable", result)
        self.assertNotIn("视觉层级不只靠字号", result)

    def test_bounds(self):
        (self.lib.shared / "ui.md").write_text("x" * LIMIT)
        result = self.call("redesign UI")
        self.assertIn("over budget", result)
        self.assertNotIn("x" * 20, result)
        self.assertLessEqual(len(result.encode()), LIMIT)

    def test_concurrent(self):
        with ThreadPoolExecutor(4) as pool:
            responses = list(pool.map(self.call, ["redesign UI"] * 4))
        self.assertEqual(sum(bool(x) for x in responses), 1)

    def test_registration(self):
        old = {"hooks": {"PostToolUse": [{"matcher": "Bash", "hooks": []}]}}
        path = self.codex / "hooks.json"
        path.write_text(json.dumps(old))
        install(self.home, self.codex)
        original = path.read_bytes()
        install(self.home, self.codex)
        self.assertEqual(path.read_bytes(), original)
        hooks = json.loads(original)["hooks"]
        self.assertEqual(old["hooks"]["PostToolUse"], hooks["PostToolUse"][:-1])
        self.assertEqual(set(hooks), set(EVENTS))
        command = hooks["UserPromptSubmit"][-1]["hooks"][0]["command"]
        import shlex
        p = subprocess.run(shlex.split(command), input=json.dumps(dict(
            prompt="redesign UI", session_id="local", cwd=str(self.home), hook_event_name="UserPromptSubmit")),
            capture_output=True, text=True, check=True, env={"HOME": str(self.home)})
        self.assertIn("三种工具", json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"])

    def test_paths(self):
        for name in ("shared/../../x.md", "other/ui.md", "apple-dev//tmp/file.md"):
            with self.assertRaises(ValueError):
                self.lib.get(name)
