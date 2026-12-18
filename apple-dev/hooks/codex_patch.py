"""Read Codex patch operations, never treat diff content as a file header."""
import json
import os
from pathlib import Path
import re
import sys

HEADER = re.compile(r"^\*\*\* (Add|Update|Delete) File: (.+)$", re.M)


def changes(data):
    patch = (data.get("tool_input") or {}).get("command") or ""
    if not isinstance(patch, str):
        return
    sections = HEADER.split(patch.replace("\r\n", "\n"))
    cwd = Path(data.get("cwd") or ".")
    for i in range(1, len(sections), 3):
        op, name, body = sections[i:i+3]
        lines = body.strip("\n").split("\n")
        source = cwd / os.path.normpath(name.strip())
        target = source
        if lines[0].startswith("*** Move to: "):
            target = cwd / os.path.normpath(lines[0].partition(": ")[2].strip())
        removed = "\n".join(s[1:] for s in lines if s.startswith("-"))
        added = "\n".join(s[1:] for s in lines if s.startswith("+"))
        yield op, source, target, removed, added


def existing(path):
    try:
        return path.read_text(errors="replace") if path.is_file() else ""
    except OSError:
        return ""


def previews(text):
    return text.count("#Preview") + text.count("PreviewProvider")


def loses_preview(op, source, target, removed, added):
    if source.suffix == ".swift":
        if op == "Delete" or target.suffix != ".swift":
            return previews(existing(source)) > 0
        if op == "Add":
            removed = existing(source)
        if previews(removed) > previews(added):
            return True
    if target != source and target.suffix == ".swift" and target.is_file():
        # A move can replace another view, even when no hunks mention it.
        return previews(existing(target)) > previews(existing(source)) - previews(removed) + previews(added)
    return False


def protected(path):
    return str(path).endswith(".pbxproj") or any(
        part.endswith(".xcworkspace") for part in Path(path).parts
    )


def shell_project_write(command):
    # Ignore heredoc content but keep redirects on the opening line.
    command = re.sub(r"""<<-?\s*["']?(\w+)["']?\n.*?\n\s*\1\b""",
                     " <<HEREDOC ", command, flags=re.S)
    redirect = r"(?<![0-9])>{1,2}\s*(?!/dev/null)[^\s&|>]"
    verb = re.compile(r"sed|awk|perl|ruby|python|echo|printf|cat\s*<<|tee|" + redirect)
    for segment in re.split(r"[;\n]|&&|\|\|", command):
        if re.match(r"^\s*git\s", segment) or not verb.search(segment):
            continue
        # Include quoted paths and paths embedded in interpreter expressions.
        if any(protected(token) for token in re.findall(r"""[^\s'"<>|&(),]+""", segment)):
            return True
    return False


def project_hit(data):
    tool = data.get("tool_name")
    args = data.get("tool_input") or {}
    if tool in ("Edit", "Write"):
        return protected(args.get("file_path") or "")
    if tool == "Bash":
        return shell_project_write(args.get("command") or "")
    return any(protected(p) for change in changes(data) for p in change[1:3])


if __name__ == "__main__":
    data = json.load(sys.stdin)
    if sys.argv[1] == "project":
        if project_hit(data):
            print("hit")
    else:
        from codex_consent import digest, require
        affected = []
        for change in changes(data):
            if loses_preview(*change):
                affected.extend(change[1:3])
        if affected:
            paths = list(dict.fromkeys(affected))
            require(data, "允许这次补丁移除 SwiftUI 预览吗？\n" + "\n".join(map(str, paths)),
                    [digest(existing(path)) for path in paths])
