"""Codex-only reference delivery. Event data selects documents, never their contents."""
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import time
from contextlib import closing

HERE = Path(__file__).resolve().parent
LIMIT = 14500  # UTF-8 bytes. Registration sets a 5000 approximate-token spill limit.


def routes(path=HERE / "ui.md"):
    block, = re.findall(r"^~~~json\n(.*?)^~~~$", path.read_text(), re.M | re.S)
    return json.loads(block)


def section(text, title):
    if not title:
        return text.strip()
    markers = []
    fence = None
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if fence:
            if re.fullmatch(fence[0] + "{%d,}" % len(fence), line.strip()):
                fence = None
            continue
        code = re.match(r"^ {0,3}(\x60{3,}|~{3,})", line)
        if code:
            fence = code[1]
            continue
        h = re.fullmatch(r"(#{1,6})\s+(.+)", line)
        if h:
            markers.append((i, len(h[1]), h[2].strip()))
    found = [m for m in markers if m[2] == title]
    if len(found) != 1:
        raise ValueError("missing or duplicate heading")
    start, level, _ = found[0]
    end = next((i for i, depth, _ in markers if i > start and depth <= level), len(lines))
    body = "\n".join(lines[start:end])
    body = re.sub(r"(?m)^<!-- section:.*?-->\s*$", "", body).rstrip().removesuffix("\n---").strip()
    if "\n" not in body:
        raise ValueError("empty heading")
    return body


class Library:
    def __init__(self, home, codex):
        self.shared = home / ".agents/references"
        self.cache = codex / "plugins/cache/indie-toolkit/apple-dev"
        self.docs = {}

    def get(self, ref):
        name, _, title = ref.partition("#")
        if name not in self.docs:
            kind, filename = name.split("/", 1)
            if not re.fullmatch(r"[\w.-]+\.md", filename):
                raise ValueError("invalid path")
            if kind == "shared":
                root = self.shared
            elif kind == "apple-dev":
                versions = [p for p in self.cache.glob("*") if (p / ".claude-plugin/plugin.json").is_file()]
                if len(versions) != 1:
                    raise ValueError("apple-dev cache missing or ambiguous")
                root = versions[0] / "references"
                if not root.resolve().is_relative_to(self.cache.resolve()):
                    raise ValueError("plugin path")
            else:
                raise ValueError("unknown library")
            path = root / filename
            if path.is_symlink() or not path.is_file():
                raise ValueError("missing source")
            self.docs[name] = path.read_text()
        return section(self.docs[name], title)


def swift_changes(tool, args):
    if tool == "apply_patch":
        for part in re.split(r"(?m)^\*\*\* (?:Add|Update|Delete) File: ", args.get("command", ""))[1:]:
            name, _, diff = part.partition("\n")
            if name.endswith(".swift"):
                yield "\n".join(s[1:] for s in diff.splitlines() if s.startswith("+"))
    elif args.get("file_path", "").endswith(".swift"):
        for edit in args.get("edits", [args]):
            yield edit.get("new_string", edit.get("content", ""))


def signal(p, cfg, library):
    event = p["hook_event_name"]
    tool = p.get("tool_name")
    if event == "SessionStart":
        return {"restore"} if p.get("source") in ("compact", "resume") else set()
    if event == "PreToolUse":
        if any(re.search(cfg["edit"], s) for s in swift_changes(tool, p["tool_input"])):
            return {"design", "apple", "edit", "apple_review"}
        return set()
    tags = {"design"}
    if event == "PostToolUse" and tool == "Bash":
        output = p.get("tool_response")
        if not isinstance(output, str):
            return set()
        source = library.get(cfg["source"])
        # Code mode sometimes retains the JSON envelope in a tool result.
        if source in output or json.dumps(source, ensure_ascii=False)[1:-1] in output:
            tags.add("read")
        elif not any(line in output for line in source.splitlines() if len(line) >= 64):
            return set()
        command = (p.get("tool_input") or {}).get("command", "")
        if re.search(r"(?:hooks\.json|/hooks/|AGENTS\.md|CLAUDE\.md|harness-and-gates\.md)\b", command):
            tags.add("audit")
        text = ""
    elif event == "UserPromptSubmit":
        text = re.sub(r"(?s)<(pasted_content|agent-message)>.*?</\1>|\x60{3}.*?\x60{3}", "", p["prompt"]).strip()
        # Python word boundaries treat adjacent Han and Latin letters as one word.
        text = re.sub(r"(?<=[\u4e00-\u9fff])(?=[a-zA-Z])|(?<=[a-zA-Z])(?=[\u4e00-\u9fff])", " ", text)
        text = re.sub(cfg["unrelated"], "", text, flags=re.I)
        if re.search(cfg["exclude"], text, re.I):
            return {"reset"}
        if re.search(cfg["review"], text, re.I):
            tags.add("review")
        elif not re.search(cfg["design"], text, re.I):
            return {"reset"} if re.search(cfg["reset"], text, re.I) else set()
    else:
        return set()
    cwd = Path(p["cwd"])
    if re.search(cfg["apple"], text, re.I) or (cwd / "Package.swift").exists() or any(
            any(cwd.glob(pattern)) for pattern in ("*.xcodeproj", "*.xcworkspace")):
        tags.add("apple")
    return tags


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def resolve(p, home, codex, cfg=None):
    cfg = cfg or routes()
    lib = Library(home, codex)
    tags = signal(p, cfg, lib)
    if not tags:
        return ""
    key = digest(p["session_id"])
    folder = codex / "cache/reference-loader"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(folder / "state.sqlite", timeout=1)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, updated INTEGER, data TEXT)")
        db.execute("DELETE FROM sessions WHERE updated < ?", (int(time.time()) - 30*86400,))
        row = db.execute("SELECT data FROM sessions WHERE id=?", (key,)).fetchone()
        if "reset" in tags:
            db.execute("DELETE FROM sessions WHERE id=?", (key,))
            return ""
        state = json.loads(row[0]) if row else {"topics": [], "sent": {}}
        if "audit" in tags:
            if "design" not in state["topics"]:
                return ""
            tags.remove("audit")
        if "restore" in tags:
            if not row:
                return ""
            state["sent"].clear()
            tags.clear()
        if "read" in tags:
            tags.remove("read")
            state["sent"][cfg["source"]] = digest(lib.get(cfg["source"]))
        topics = set(state["topics"]) | tags
        if {"apple", "review"} <= topics:
            topics.add("apple_review")
        state["topics"] = sorted(topics)
        text = ""
        missing = []
        for topic, refs in cfg["sections"].items():
            if topic not in topics:
                continue
            for ref in refs:
                try:
                    body = lib.get(ref)
                except (OSError, ValueError):
                    missing.append(ref)
                    continue
                fingerprint = digest(body)
                if state["sent"].get(ref) == fingerprint:
                    continue
                addition = f"\n\n[{ref}]\n{body}"
                if len((text + addition).encode()) > LIMIT - 800:
                    missing.append(ref)
                    continue
                text += addition
                state["sent"][ref] = fingerprint
        if missing:
            text += "\n[Reference unavailable or over budget] " + ", ".join(missing)[:210]
        db.execute("INSERT OR REPLACE INTO sessions VALUES (?,?,?)",
                   (key, int(time.time()), json.dumps(state)))
        return text.strip()


def main():
    try:
        p = json.load(sys.stdin)
        home = Path.home()
        text = resolve(p, home, Path(os.environ.get("CODEX_HOME") or home / ".codex"))
        if text:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": p["hook_event_name"],
                                                     "additionalContext": text}}, ensure_ascii=False))
    except (OSError, sqlite3.Error, KeyError, ValueError, TypeError, AttributeError, re.error) as e:
        print(json.dumps({"systemMessage": "Reference loader unavailable: " + type(e).__name__}))


if __name__ == "__main__":
    main()
