import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

LIMIT = 1_000_000_000
WEEK = 7 * 86400
ID = re.compile(r"[0-9]{8}-[0-9]{6}-[a-f0-9]{16}")
LEGACY = re.compile(r"[0-9]{8}-[0-9]{6}")


def manifest(folder):
    f = folder / "manifest.json"
    if folder.is_symlink() or not ID.fullmatch(folder.name) or f.is_symlink():
        raise ValueError("无效备份目录")
    data = json.loads(f.read_bytes())
    if data.get("format") != "git-backup-v1" or data.get("id") != folder.name:
        raise ValueError("备份标识不一致")
    return data


def snapshots(base):
    if base.exists():
        for p in sorted(base.iterdir(), reverse=True):
            if (
                not p.is_symlink()
                and p.is_dir()
                and (ID.fullmatch(p.name) or LEGACY.fullmatch(p.name))
            ):
                yield p


def usage(base):
    total = 0
    if base.exists():
        for root, dirs, files in os.walk(base):
            for name in files:
                total += (Path(root) / name).lstat().st_size
    return total


def maintain(base, now=None):
    now = time.time() if now is None else now
    for p in base.glob(".partial-*"):
        token = p.name.removeprefix(".partial-")
        marker = p / ".incomplete"
        if not ID.fullmatch(token) or p.is_symlink() or marker.is_symlink():
            continue
        if (
            p.is_dir()
            and marker.is_file()
            and now - p.stat().st_mtime >= WEEK
            and marker.read_text() == token
            and shutil.rmtree.avoids_symlink_attacks
        ):
            shutil.rmtree(p)
    for p in snapshots(base):
        # No ownership metadata on the original hook's directories.
        if LEGACY.fullmatch(p.name):
            continue
        try:
            m = manifest(p)
            if now - m["time"] >= WEEK and now - p.stat().st_mtime >= WEEK:
                if not shutil.rmtree.avoids_symlink_attacks:
                    raise ValueError("当前 Python 不支持安全清理")
                shutil.rmtree(p)
        except (OSError, ValueError, KeyError, TypeError) as e:
            print("保留无法清理的备份", p, e, file=sys.stderr)
    size = usage(base)
    if size > LIMIT:
        print(f"备份已超过 1 GB ({size} bytes)，请检查 {base}", file=sys.stderr)
