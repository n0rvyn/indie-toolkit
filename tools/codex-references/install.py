"""Register the pilot in Codex only. Never change trust or replace a local edit."""
import json
import os
from pathlib import Path
import shlex
import sys
import tempfile
from resolver import HERE, Library, routes

EVENTS = {"UserPromptSubmit": "", "PostToolUse": "^Bash$",
          "PreToolUse": "^(apply_patch|Edit|Write|MultiEdit)$",
          "SessionStart": "^(compact|resume)$"}


def install(home, codex):
    lib = Library(home, codex)
    for refs in routes()["sections"].values():
        for ref in refs:
            lib.get(ref)
    path = codex / "hooks.json"
    if path.is_symlink():
        raise ValueError("refusing linked configuration")
    original = path.read_bytes() if path.exists() else b""
    if path.exists() and not original:
        raise ValueError("empty existing configuration")
    doc = json.loads(original) if original else {"hooks": {}}
    dest = codex / "hooks/reference-loader"
    if dest.resolve() != codex.resolve() / "hooks/reference-loader":
        raise ValueError("refusing linked hook directory")
    command = shlex.join([sys.executable, "-I", "-B", str(dest / "resolver.py")])
    for event, matcher in EVENTS.items():
        groups = doc["hooks"].setdefault(event, [])
        group = {"hooks": [{"type": "command", "command": command,
                            "timeout": 3, "additionalContextLimit": 5000}]}
        if matcher:
            group["matcher"] = matcher
        matches = [g for g in groups if "reference-loader/resolver.py" in json.dumps(g)]
        if matches and matches != [group]:
            raise ValueError("registration conflict: " + event)
        if not matches:
            groups.append(group)
    dest.mkdir(mode=0o700, parents=True, exist_ok=True)
    for name in ("resolver.py", "ui.md"):
        src = (HERE / name).read_bytes()
        target = dest / name
        if target.is_symlink() or (target.exists() and target.read_bytes() != src):
            raise ValueError("local file differs: " + name)
        if not target.exists():
            with target.open("xb") as f:
                f.write(src)
    if original and doc == json.loads(original):
        return
    temp = tempfile.NamedTemporaryFile(dir=codex, delete=False)
    try:
        with temp:
            temp.write((json.dumps(doc, ensure_ascii=False, indent=2) + "\n").encode())
        if (path.read_bytes() if path.exists() else b"") != original:
            raise ValueError("configuration changed during setup")
        if original:
            os.chmod(temp.name, path.stat().st_mode & 0o777)
        os.replace(temp.name, path)
    finally:
        Path(temp.name).unlink(missing_ok=True)


if __name__ == "__main__":
    home = Path.home()
    install(home, Path(os.environ.get("CODEX_HOME") or home / ".codex"))
    print("Check the four new entries in Codex /hooks. Trust settings unchanged.")
