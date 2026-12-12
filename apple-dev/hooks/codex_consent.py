"""One-shot consent for Codex desktop. No effect on sandbox or other hooks.

The user-level simulator guard distributes the same module so either package
can run alone. Both guards see the same tool_use_id for a single invocation.
"""
import hashlib
import json
import os
from pathlib import Path
import fcntl

OPTIONS = ["不执行", "仅批准这一次"]
ASK = "request_user_input_async"
OPEN = "<send_user_message_question_reply>"
CLOSE = "</send_user_message_question_reply>"


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny",
        "permissionDecisionReason": reason}}, ensure_ascii=False))
    raise SystemExit(0)


def reply(data, question):
    """Only a matching, user-authored reply in the active turn can consent."""
    session, turn = data["session_id"], data["turn_id"]
    pending = approved = None
    with open(data["transcript_path"], "rb") as stream:
        meta = json.loads(next(stream))
        if meta.get("type") != "session_meta" or meta["payload"].get("id") != session:
            return None
        for line in stream:
            if turn.encode() not in line:
                continue
            if b'"function_call"' not in line and b'"UserMessage"' not in line:
                continue
            entry = json.loads(line)
            p = entry["payload"]
            if entry["type"] == "response_item" and p.get("type") == "function_call":
                if p.get("name") != ASK or p.get("internal_chat_message_metadata_passthrough", {}).get("turn_id") != turn:
                    continue
                if json.loads(p["arguments"]).get("questions") == [question]:
                    pending, approved = p["call_id"], None
                continue
            if entry["type"] != "event_msg" or p.get("type") != "item_completed":
                continue
            item = p.get("item", {})
            if p.get("turn_id") != turn or p.get("thread_id") != session or item.get("type") != "UserMessage":
                continue
            approved = None
            content = item.get("content", [])
            if not pending or not item.get("client_id") or len(content) != 1:
                pending = None
                continue
            text = content[0].get("text", "").strip()
            if text.startswith(OPEN) and text.endswith(CLOSE):
                answers = json.loads(text[len(OPEN):-len(CLOSE)])
                # Desktop flattens line breaks in its echo. The original
                # function call above still needs a byte-exact title and options.
                title = question["title"]
                if (len(answers) == 1
                        and answers[0].get("question") in (title, title.replace("\n", " "))
                        and json.loads(answers[0]["questionItemId"]) == [ASK, pending, 0]
                        and answers[0].get("answer") == OPTIONS[1]):
                    approved = pending
            pending = None
    return approved


def consume(data, call):
    # Atomic across simultaneous retries. Multiple hooks on the SAME tool call
    # share the result. Store only digests, never commands or file contents.
    folder = Path.home() / ".codex" / "hook-consent"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    marker = folder / digest([data["session_id"], data["turn_id"], call])
    owner = digest(data["tool_use_id"])
    with marker.open("a+") as state:
        fcntl.flock(state, fcntl.LOCK_EX)
        state.seek(0)
        previous = state.read()
        if previous:
            return previous == owner
        state.write(owner)
        state.flush()
        return True


def shell(data):
    require(data, "允许执行这条涉及模拟器或设备服务的命令吗？\n" + data["tool_input"]["command"])


def require(data, action, fingerprint=None):
    """On consent return silently so all remaining checks still apply."""
    try:
        keys = ("turn_id", "session_id", "tool_use_id", "transcript_path", "cwd")
        if data.get("agent_id") or not all(isinstance(data.get(k), str) and data[k] for k in keys):
            deny("缺少主会话审批信息，操作已拦截。")
        token = digest([data["session_id"], data["turn_id"], data["cwd"],
                        data["tool_name"], data["tool_input"], fingerprint])
        question = {"title": f"{action}（目录 {data['cwd']}，核对码 {token[:20]}）", "options": OPTIONS}
        call = reply(data, question)
        if call and consume(data, call):
            return
        deny("已拦截。仅在尚未询问且用户未拒绝时，使用 request_user_input_async 原样提问："
             + json.dumps({"questions": [question]}, ensure_ascii=False)
             + "。等待明确批准后仅重试相同操作一次。拒绝、疑问或未回复均不得执行。")
    except Exception:
        deny("无法核验本次对话审批，已拦截。请检查会话记录和审批状态。")
