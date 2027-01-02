"""PreToolUse review of proposed restrictions in durable instructions.

A lexical backstop for common edits, not an authorization system. Never run
shell input or read candidate files. Limit the check to the new text.
"""
import ast
import json
import re
import sys
from pathlib import PurePath

POLICY = re.compile(r"(?i)^(?:agents|claude(?:\.local)?|rules?|memory|readme|00-ai-context(?:-.*)?|handoff.*)\.md$")
TARGET = re.compile(r"(?i)(?:^|/)(?:docs/|\.agents/references/|\.claude/rules/|memories/|memory/|knowledge/)")
BAN = re.compile(
    r"(?i)\b(?:do not (?:repeat|run|use|retry|launch|attempt|deploy|re-?enable|rerun|start|invoke)|"
    r"stop (?:using|running|launching)|must (?:not|never)|never (?:again|use|run|retry|launch|attempt|allow|call|deploy|start|invoke)|"
    r"(?:is|are|remain) (?:forbidden|prohibited|banned)|(?:all |every |future |subsequent )sessions? must)\b"
    r"|禁止|严禁|一律不|永远不|不得再|不许再|不要再|不再(?:允许|运行|使用|启动)|(?:以后|后续|今后|所有会话).{0,16}(?:不得|不许|不要|停用|禁用|必须)"
)
SOURCE = re.compile(r"(?im)^\s*(?:[-*>]\s*)?(?:source|来源|依据)[:：]\s*\S.{2,}")
WRITE = re.compile(r"(?i)(?:>>?\s*['\"]?[^\s;]*\.md\b|\btee\s|\bsed\s+-\w*i|\.write_text\s*\(|\bopen\([^\n]*?,\s*['\"][wax]|\.writeFile(?:Sync)?\()")
PATH = re.compile(r"""(?i)(?:[\w.~@+-]+/)*[\w.@+-]+\.md\b""")


def watched(path):
    path = str(path).replace("\\", "/")
    name = PurePath(path).name.lower()
    if name in ("rule-candidates.md", "candidates.md"):
        return False
    return name.endswith(".md") and (POLICY.fullmatch(name) or TARGET.search(path))


def shell_parts(command):
    # A heredoc's own destination scopes its contents. Ignore literal reads,
    # and old values in Python str.replace when removing a restriction.
    chunks = re.split(r"(?m)^(?=(?:cat|tee|python3?|node|sed|printf|echo)\s)", command)
    for chunk in chunks:
        if not WRITE.search(chunk):
            continue
        header = chunk.splitlines()[0]
        if (("write_text" in chunk or "open(" in chunk)
                and re.match(r"^python3?\s+.*<<", header) and not re.search(r"[>|]", header)):
            program = re.sub(r"^python3?\s+[^\n]*<<[^\n]*\n", "", chunk)
            try:
                tree = ast.parse(program)
            except SyntaxError:
                pass
            else:
                calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
                if calls and all(isinstance(c.func, ast.Name) and c.func.id == "print"
                                 and not c.keywords for c in calls):
                    continue
                for node in ast.walk(tree):
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "replace" and len(node.args) >= 2:
                        node.args[0] = ast.Constant("")
                chunk = "\n".join(n.value for n in ast.walk(tree)
                                  if isinstance(n, ast.Constant) and isinstance(n.value, str))
        for path in PATH.findall(chunk):
            if watched(path):
                yield path, chunk
                break


def edits(tool, args):
    cmd = args.get("command", "")
    if tool == "apply_patch":
        pieces = re.split(r"(?m)^\*\*\* (?:Add|Update|Delete) File: (.+)$", cmd)
        for path, body in zip(pieces[1::2], pieces[2::2]):
            move = re.search(r"(?m)^\*\*\* Move to: (.+)$", body)
            for hunk in re.split(r"(?m)^@@.*$", body):
                yield move[1] if move else path, "\n".join(
                    line[1:] for line in hunk.splitlines() if line.startswith("+"))
    elif tool == "Bash":
        yield from shell_parts(cmd)
    else:
        path = args.get("file_path") or args.get("notebook_path") or ""
        for edit in args.get("edits") or [args]:
            yield path, edit.get("new_string") or edit.get("content") or edit.get("new_source") or ""


def restriction(block):
    if SOURCE.search(block):
        return False
    for sentence in re.split(r"[。！？；;\n]|(?<=\.)\s+", block):
        if not BAN.search(sentence):
            continue
        if (re.match(r"(?i)^\s*(?:建议(?:评估|讨论)是否|consider whether to stop using\b)", sentence)
                and len(BAN.findall(sentence)) == 1):
            continue
        if (re.match(r"^\s*(?:昨日|昨天|当时|上次).{0,12}禁止了", sentence)
                and len(BAN.findall(sentence)) == 1):
            continue
        return True
    return False


def review(event):
    # Codex rejects "ask" and continues the write. Claude also sends tool_use_id.
    codex = (event.get("tool_name") == "apply_patch" or "turn_id" in event
             or PurePath(event.get("transcript_path") or "").name.startswith("rollout-"))
    for path, text in edits(event.get("tool_name"), event.get("tool_input") or {}):
        if not watched(path):
            continue
        for block in re.split(r"\n\s*\n", text):
            if restriction(block):
                return {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "permissionDecision": "deny" if codex else "ask",
                        "permissionDecisionReason": (
                            f"{path}: check the proposed restriction against the original decision or current technical requirement. "
                            "For an incident, record conditions and outcome. Put unapproved policy in rule candidates. "
                            "For an existing rule, cite its actual source in this paragraph."
                        ),
                    }
                }


if __name__ == "__main__":
    try:
        result = review(json.load(sys.stdin))
    except (ValueError, AttributeError, TypeError):
        result = None
    if result:
        print(json.dumps(result, ensure_ascii=False))
