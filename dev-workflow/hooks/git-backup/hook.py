#!/usr/bin/env python3
"""Shared Bash PreToolUse adapter. Exit 2 before the host's 10 s deadline."""

import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    data = json.load(sys.stdin)
    if data.get("tool_name") != "Bash":
        return
    command = data["tool_input"]["command"]
    if "git" not in command:
        return
    from commands import parse

    plan = parse(command, data.get("cwd") or os.getcwd())
    if not plan:
        return
    from backup import snapshot

    folder = snapshot(plan, command)
    if folder:
        print(f"Git 备份 {folder}", file=sys.stderr)
        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "additionalContext": f"Git 备份 {folder}",
                    }
                }
            )
        )


if __name__ == "__main__":
    try:
        if "--worker" in sys.argv:
            sys.path.insert(0, str(HERE))
            os.umask(0o077)
            main()
        else:
            payload = sys.stdin.buffer.read()
            if b"\\u" not in payload and (
                b"git" not in payload
                or not any(
                    w in payload for w in (b"restore", b"reset", b"checkout", b"clean")
                )
            ):
                sys.exit(0)
            p = subprocess.run(
                [sys.executable, "-I", "-B", str(HERE / "hook.py"), "--worker"],
                input=payload,
                timeout=8,
                check=False,
                capture_output=True,
            )
            sys.stderr.buffer.write(p.stderr)
            if p.returncode:
                sys.exit(2)
            sys.stdout.buffer.write(p.stdout)
    except Exception as e:  # noqa: BLE001 - normalize all hook failures to exit 2
        print(f"Git 备份未完成，已阻止操作。{e}", file=sys.stderr)
        sys.exit(2)
