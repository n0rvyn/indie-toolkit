"""Drive the registered guard with an isolated HOME and a fake xctrace."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
UDID = "00008140-0001546401FB001C"


class DeviceCacheTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.cache = self.home / ".claude/.device-udid-cache"
        self.log = self.home / "calls"
        self.log.touch()
        fake = self.home / "xcrun"
        fake.write_text("""#!/bin/bash
echo "$*" >> "$HOME/calls"
[ "$DEVICES" = error ] && exit 1
echo '== Devices =='
echo "$DEVICES"
echo '== Simulators =='
echo 'iPhone Simulator (26.0) (00008140-0001546401FB001D)'
""")
        fake.chmod(0o755)
        hooks = json.loads((ROOT / "hooks/hooks.json").read_text())["hooks"]
        self.assertNotIn("cache-device-udid", str(hooks["SessionStart"]))
        self.cmd, = [h["command"] for g in hooks["PreToolUse"] if g.get("matcher") == "Bash"
                     for h in g["hooks"] if "xcodebuild-guard.py" in h["command"]]

    def invoke(self, cmd, devices=f"iPhone (26.0) ({UDID})"):
        env = dict(os.environ, HOME=str(self.home), PATH=f"{self.home}:/usr/bin:/bin",
                   CLAUDE_PLUGIN_ROOT=str(ROOT), DEVICES=devices)
        payload = dict(tool_name="Bash", tool_input=dict(command=cmd))
        return subprocess.run(["sh", "-c", self.cmd], input=json.dumps(payload), env=env,
                              text=True, capture_output=True, timeout=10, check=True).stdout

    def test_guide_and_shared_simulators(self):
        # Control process discovery and simulator responses, never touch a device.
        ps = self.home / "ps"
        ps.write_text("#!/bin/sh\nexit 0\n")
        ps.chmod(0o755)
        command = 'xcodebuild test -scheme Sample -destination "platform=iOS,id=' + UDID + '"'
        guide = ROOT / "references/xcode-testing.md"
        self.assertTrue(guide.is_file())
        physical = json.loads(self.invoke(command))["hookSpecificOutput"]
        self.assertIn(str(guide), physical["additionalContext"])
        self.assertNotIn("permissionDecision", physical)
        self.assertEqual(self.log.read_text(), "")
        simulator = command.replace("iOS,", "iOS Simulator,")
        result = self.invoke(simulator, "One (Booted)\nTwo (Booted)")
        notice = json.loads(result)["hookSpecificOutput"]
        self.assertEqual(notice["hookEventName"], "PreToolUse")
        self.assertIn("2 台模拟器", notice["additionalContext"])
        self.assertNotIn("shutdown", result)
        self.assertNotIn("permissionDecision", notice)
        self.assertEqual(self.log.read_text().splitlines(), ["simctl list devices booted"])

    def test_refresh(self):
        query = "xcrun devicectl list devices --json-output devices.json"
        read = 'cat "$HOME/.claude/.device-udid-cache"'
        self.assertEqual(self.invoke(query), "")
        self.assertEqual(self.cache.read_text(), f"{UDID}|iPhone\n")
        self.invoke(read)
        self.invoke(query)
        self.assertEqual(self.log.read_text().splitlines(), ["xctrace list devices"])
        os.utime(self.cache, (1, 1))
        self.invoke(read, f"iPad (26.0) ({UDID})")
        self.assertEqual(self.cache.read_text(), f"{UDID}|iPad\n")
        os.utime(self.cache, (1, 1))
        self.invoke(query, "")
        self.assertFalse(self.cache.exists())
        self.assertEqual(len(self.log.read_text().splitlines()), 3)

    def test_failed_query_does_not_renew_cache(self):
        read = 'cat ~/.claude/.device-udid-cache'
        self.invoke(read)
        os.utime(self.cache, (1, 1))
        self.assertEqual(self.invoke(read, "error"), "")
        self.assertEqual(self.cache.stat().st_mtime, 1)
        self.invoke(read)
        self.assertEqual(len(self.log.read_text().splitlines()), 3)

    def test_targeting(self):
        for cmd in ("git status", "echo xcrun devicectl list devices", "cat /tmp/.device-udid-cache",
                    "cat <<EOF\nxcrun devicectl list devices\nEOF", "xcrun devicectl list apps"):
            self.assertEqual(self.invoke(cmd), "")
        denied = self.invoke("xcrun devicectl list devices && xcodebuild test -destination 'platform=iOS Simulator,name=iPhone 16'")
        self.assertIn("deny", denied)
        self.assertFalse(self.log.read_text())
        self.invoke("cat ~/.claude/.device-udid-cache")
        self.assertTrue(self.cache.exists())


if __name__ == "__main__":
    unittest.main()
