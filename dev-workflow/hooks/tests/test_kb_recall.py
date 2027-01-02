"""Exercise the registered command and the /kb CLI in isolated stores."""
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import unittest

PLUGIN = Path(__file__).resolve().parents[2]
HOOKS = json.loads((PLUGIN / "hooks/hooks.json").read_text())["hooks"]


class Recall(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = dict(os.environ, HOME=tmp.name, TMPDIR=tmp.name)
        self.shared = self.root / ".agents/knowledge/api-usage"
        self.project = self.root / "repo/docs/09-lessons-learned"
        self.cwd = self.root / "repo/src"
        for path in [self.shared, self.project, self.cwd]:
            path.mkdir(parents=True)
        (self.cwd.parent / ".git").mkdir()

    def run_json(self, args, stdin=None):
        p = subprocess.run(args, cwd=self.cwd, env=self.env, text=True,
                           input=stdin, capture_output=True, check=True)
        self.assertEqual(p.stderr, "")
        return json.loads(p.stdout) if p.stdout else {}

    def lookup(self, query, *options):
        return self.run_json(["python3", "-I", "-B", PLUGIN / "scripts/kb_search.py",
                              *options, "--", query])

    def hook(self, prompt="", event="UserPromptSubmit", tool="Bash", **extra):
        commands = [h["command"] for g in HOOKS[event] if re.search(g.get("matcher", ""), tool)
                    for h in g["hooks"] if "kb-recall.py" in h["command"]]
        self.assertEqual(len(commands), 1)
        args = shlex.split(commands[0].replace("${CLAUDE_PLUGIN_ROOT}", str(PLUGIN)))
        data = dict(prompt=prompt, hook_event_name=event, tool_name=tool,
                    cwd=str(self.cwd), session_id="example")
        response = self.run_json(args, json.dumps({**data, **extra}))
        if not response:
            return ""
        out = response["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], event)
        self.assertNotIn("decision", response)
        return out["additionalContext"]

    def test_new_entries_both_stores_ignored_notes_and_dedup(self):
        self.assertFalse(self.hook("ZebrafishLoader"))
        (self.cwd.parent / ".gitignore").write_text("docs/\n")
        (self.project / "local.md").write_text("# ZebrafishLoader\nprivate body")
        (self.shared / "shared.md").write_text("---\nkeywords: [ZebrafishLoader]\n---\n# 中文标题")
        msg = self.hook("检查 ZebrafishLoader")
        self.assertIn("local.md", msg)
        self.assertIn("shared.md", msg)
        self.assertNotIn("private body", msg)
        self.assertFalse(self.hook(event="PostToolUse", tool_response="error: ZebrafishLoader"))
        self.assertTrue(self.hook("ZebrafishLoader", session_id="new"))
        self.assertEqual(len(self.lookup("ZebrafishLoader", "--category", "api-usage")), 1)

    def test_tool_signals_and_noise(self):
        (self.shared / "api.md").write_text("# SampleWidget\nSwiftUI test")
        self.assertFalse(self.hook("SwiftUI test failed"))
        self.assertFalse(self.hook(event="PostToolUse", tool_response="ls SampleWidget"))
        self.assertTrue(self.hook(event="PostToolUse", tool="Read",
                                  tool_response={"file": {"content": "SampleWidget()"}}))
        self.assertTrue(self.hook(event="PostToolUseFailure", error="Exit code 1\nSampleWidget",
                                  session_id="cc"))
        self.assertFalse(self.hook(event="PostToolUse", tool_input={"command": "kb_search.py"},
                                   tool_response="error: SampleWidget", session_id="search"))

    def test_inspection_and_diagnostics(self):
        (self.shared / "widget.md").write_text("# SampleWidget")
        for i, line in enumerate((
            '{"type":"response_item","payload":{"content":"error: SampleWidget"}}',
            'if failed: print("error: SampleWidget")',
            'A historical failure: SampleWidget failed in a previous release',
            'example = "error: SampleWidget"',
        )):
            with self.subTest(line=line):
                self.assertFalse(self.hook(event="PostToolUse", tool_response=line, session_id=str(i)))
        self.assertIn("widget.md", self.hook(event="PostToolUse", tool_response="a.swift:42: error: SampleWidget"))
        self.assertFalse(self.hook(event="PostToolUse", tool_response="error: SampleWidget"))
        self.assertIn("widget.md", self.hook(event="PostToolUse", session_id="new",
                      tool_response="SampleWidget: connection refused"))
        for line in ("SampleWidget failed", "Failed to load SampleWidget", "SampleWidget 失败",
                     "SampleWidget crashed with SIGSEGV"):
            self.assertIn("widget.md", self.hook(event="PostToolUse", session_id=line,
                          tool_response=line))

    def test_http_status_and_chinese(self):
        (self.shared / "rate.md").write_text("# HTTP 429 请求频率超限")
        self.assertIn("rate.md", self.hook(event="PostToolUse", tool_response="HTTP 429"))
        self.assertFalse(self.hook("HTTP 4290", session_id="different"))
        self.assertIn("rate.md", self.hook("请求频率超限", session_id="zh"))

    def test_diagnostic_only_in_body(self):
        (self.project / "old.md").write_text("# Init\nerror: extra argument 'onTap' in call")
        self.assertIn("old.md", self.hook(event="PostToolUse",
                      tool_response={"stderr": "error: extra argument 'onTap' in call"}))

    def test_replacements_are_scoped_and_cycles_silent(self):
        def replace(name, target):
            (self.shared / name).write_text(
                f"---\nstatus: superseded\nsuperseded_by: {target}\n---\n# RegressionTrigger")
        replace("a.md", "b.md")
        replace("b.md", "c.md")
        (self.project / "c.md").write_text("# unrelated")
        self.assertFalse(self.hook("RegressionTrigger"))
        self.assertTrue(self.lookup("RegressionTrigger")[0]["broken"])
        replace("c.md", "a.md")
        self.assertFalse(self.hook("RegressionTrigger"))
        (self.shared / "c.md").write_text("---\nverified_on: v1\n---\n# successor")
        results = self.lookup("RegressionTrigger")
        self.assertEqual(len(results), 1)
        self.assertEqual(len(results[0]["replaced"]), 2)
        self.assertEqual(results[0]["verified_on"], "v1")
        self.assertIn("successor", self.hook("RegressionTrigger"))

    def test_exclude_sources_and_external_links(self):
        src = self.shared / "_sources"
        src.mkdir()
        (src / "a.md").write_text("# ForbiddenSignal")
        (self.project / "link.md").symlink_to(src / "a.md")
        self.assertFalse(self.lookup("ForbiddenSignal"))
        self.assertFalse(self.hook("ForbiddenSignal"))

    def test_existing_eval_queries(self):
        for case, query, expected in [
            ("keyword-bag-finds-launch-arg-match", "XCUITest launch argument isolated SwiftData store seed fixture screenshot xcresulttool", "forcing-appearance"),
            ("keyword-bag-finds-semantic-match", "vision 多图 image_count 原分辨率 裁块 prompt_tokens 图片token", "fixed-budget"),
            ("question-follows-successor", "pathToClaudeCodeExecutable", "no-longer-bundles"),
        ]:
            fixture = PLUGIN / "evals/kb" / case / "fixture.sh"
            subprocess.run(["bash", fixture], cwd=self.cwd, env=self.env, check=True)
            results = self.lookup(query)
            self.assertTrue(any(expected in r["path"] for r in results[:10]), case)


if __name__ == "__main__":
    unittest.main()
