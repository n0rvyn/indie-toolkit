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
            "我下次再验证。", "I will run the tests later.", "剩下的下次再做。", "需要的话，我可以继续核对。", "等你回来再完成测试。",
            "还剩 3 个测试没跑，需要我继续吗？", "剩余文件我下次再检查。",
            "尚未验证。要不要我继续？", "还没跑完，稍后再跑。",
            "网页需要你登录，但剩余测试我下次再跑。",
            "If you want, I can finish the remaining tests.",
            "I haven't verified it. Should I continue?",
            "I'll run the remaining tests next time.", "I will finish the rest later.",
            "Permission denied, but I'll check the remaining files later.",
        ):
            with self.subTest(text=text):
                result = self.run_stop(text)
                self.assertEqual(result.get("decision"), "block")
                self.assertIn("不授予", result["reason"])
                self.assertNotIn(text, result["reason"])

    def test_allow(self):
        for text in (
            "这四个尚未核完详细要求。", "这四个**还没核实**。", "还没验证。", "剩余 3 项待核验。",
            "尚未完成核验。",
            "I haven’t verified the other four yet.",
            "Permission denied, BUT I still need to run tests.", "返回4030，尚未验证。",
            "I have not finished testing.", "I still need to verify the results.",
            "~~~~text\n尚未核实\n~~~\n~~~~~\n还没做完",
            "网页需要你登录，尚未核实。Hook 还没做完。",
            "网页需要你登录，但本地测试还没跑完。", "网页返回 403，未能验证。\nI still need to run the tests.",
            "等你确认后再完成测试。", "尚未确认原因。", "设备离线，剩下的下次再做。", "未获授权。剩余测试下次再跑。",
            "按你的要求暂停，剩余工作下次再做。", "I will finish the rest later because the device is offline.",
            "还没验证。下次发布会有新功能。", "需要我继续吗？", "已完成。要不要我继续写示例？",
            "~~~\n剩下的下次再做。\n~~~", "> 剩下的下次再做。", "引用「剩下的下次再做。」",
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

    def test_incomplete_signoffs(self):
        # Anonymized patterns from early stops, plus different wording.
        for text in (
            "The work is unfinished.",
            "**任务尚未完成。**",
            "The requested fix remains incomplete.",
            "建议继续研究其他方法。没有候选满足验收要求。",
            "验证未通过，建议继续排查数据。",
            "问题仍在。\n**发布建议已撤回。** 本轮未修改代码。",
            "回归尚未解决。撤回之前的结论。",
            "误报仍在，原因已确认。原推荐已撤回。",
            "No candidate passed. I recommend further investigation.",
            "The bug persists. I withdraw my recommendation.",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.run_stop(text).get("decision"), "block")
                self.assertFalse(self.run_stop(text, stop_hook_active=True))

    def test_legitimate_stops(self):
        for text in (
            "按你要求暂停。任务尚未完成。",
            "仅汇报进度。任务尚未完成。",
            "本轮仅分析。没有候选满足要求，建议继续研究。",
            "The work is unfinished. Waiting for your approval.",
            "Status only: the work is unfinished.",
            "Paused. The work is unfinished.",
            "任务尚未完成。需要你批准。",
            "The bug persists. I withdraw my recommendation. Awaiting confirmation.",
            "任务尚未完成，设备离线。",
            "任务尚未完成。需要你解锁后再试。",
            "之前任务尚未完成。现在已完成并通过验证。",
            "问题仍在。已提交诊断报告。",
            "已撤回旧结论。修复已验证。",
            "测试未通过。建议继续观察。",
            "只需报告结果。验证未通过，建议继续排查。",
            "The work is unfinished in the example.",
            "> The work is unfinished.",
            "示例：\x60任务尚未完成。\x60",
        ):
            with self.subTest(text=text):
                self.assertFalse(self.run_stop(text))

    def test_independent_work(self):
        for text in (
            "发布需要你批准。但本地测试：任务尚未完成。",
            "设备离线。另一个任务：验证未通过，建议继续排查。",
            "1. 上传未获授权。\n2. 本地修复：问题仍在。撤回推荐。",
            "Deploy needs approval. Separately, the requested fix remains incomplete.",
            "网页需要你登录。另一个任务：剩余测试下次再跑。",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.run_stop(text).get("decision"), "block")

    def test_scope_limits(self):
        for text in (
            "仅汇报进度。剩余文件下次再检查。",
            "按要求暂停。已保存记录。剩下的下次再做。",
            "Status update: I'll finish the rest later.",
            "按要求暂停。但任务尚未完成。",
            "任务尚未完成。但需要你授权。",
            "发布需要你批准。但任务尚未完成。",
            "设备离线。日志已保存。剩下的下次再做。",
            "I'll finish the rest later. Waiting for your approval.",
            "验证未通过。另一个任务：建议继续研究。",
            "1. 问题仍在。\n2. 撤回推荐。",
            "进度汇报：任务尚未完成。",
            "你要求只交接。任务尚未完成。",
        ):
            with self.subTest(text=text):
                self.assertFalse(self.run_stop(text))

    def test_event_and_loop_guard(self):
        self.assertFalse(self.run_stop("剩下的下次再做。", stop_hook_active=True))
        self.assertFalse(self.run_stop("剩下的下次再做。", hook_event_name="SubagentStop"))


if __name__ == "__main__":
    unittest.main()
