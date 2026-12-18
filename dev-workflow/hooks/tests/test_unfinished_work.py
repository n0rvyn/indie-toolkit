"""Exercise the registered Stop command with synthetic input, without model calls."""
import json
import os
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]


class CompletionTest(unittest.TestCase):
    def run_stop(self, text, **extra):
        groups = json.loads((ROOT / "hooks/hooks.json").read_text())["hooks"]["Stop"]
        command, = [h["command"] for group in groups for h in group["hooks"]
                    if "unfinished-work.py" in h["command"]]
        payload = dict(hook_event_name="Stop", stop_hook_active=False, last_assistant_message=text)
        payload.update(extra)
        result = subprocess.run(["sh", "-c", command], text=True, input=json.dumps(payload),
                                env=dict(os.environ, CLAUDE_PLUGIN_ROOT=str(ROOT)),
                                capture_output=True, timeout=3, check=True)
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout or "{}")

    def test_continue(self):
        for text in (
            "这四个尚未核完详细要求。", "这四个**还没核实**。", "还没验证。", "剩余 3 项待核验。",
            "尚未完成核验。", "剩下的下次再做。", "需要的话，我可以继续核对。",
            "等你回来再完成测试。", "I haven’t verified the other four yet.",
            "If you want, I can finish the remaining tests.",
            "Permission denied, BUT I still need to run tests.", "返回4030，尚未验证。",
            "I have not finished testing.", "I still need to verify the results.",
            "~~~~text\n尚未核实\n~~~\n~~~~~\n还没做完",
            "网页需要你登录，尚未核实。Hook 还没做完。",
            "网页需要你登录，但本地测试还没跑完。", "网页返回 403，未能验证。\nI still need to run the tests.",
        ):
            with self.subTest(text=text):
                result = self.run_stop(text)
                self.assertEqual(result.get("decision"), "block")
                self.assertIn("不授予", result["reason"])
                self.assertNotIn(text, result["reason"])

    def test_allow(self):
        for text in (
            None, "", [], "\x22这四个尚未核完详细要求。\x22", "四个都已核验。", "未发现回归。", "建议以后增加性能分析。",
            "按你要求暂停，剩余两项未完成。", "设备离线，尚未验证。", "未获授权，尚未核实。",
            "I haven't run the tests as requested.", "Permission denied, I haven't verified this.",
            "网站返回403错误，尚未验证。", "I did not testify.", "I haven't checked out another branch.",
            "If you like, I can continue writing examples.",
            "I didn't run any destructive commands.", "I haven't verified this because I need your approval.",
            "I haven't run tests because the device is offline.", "I didn't run tests because you told me to stop.",
            "~~~~text\n~~~\n尚未核实\n~~~~~", "~~~\n还没验证", "~" * 24000 + "\n还没验证",
            "网站返回 403，尚未核实。", "你要求停止，剩余两项待核实。",
            "引用「这四个尚未核完详细要求。」", "> 尚未核完\n已解决。",
            "~~~\n尚未核完\n~~~", "\x60尚未验证\x60", "\x60\x60\x60text\n还没完成验证\n\x60\x60\x60",
        ):
            with self.subTest(text=text):
                self.assertFalse(self.run_stop(text))

    def test_event_and_loop_guard(self):
        self.assertFalse(self.run_stop("还没做完", stop_hook_active=True))
        self.assertFalse(self.run_stop("还没做完", hook_event_name="SubagentStop"))


if __name__ == "__main__":
    unittest.main()
