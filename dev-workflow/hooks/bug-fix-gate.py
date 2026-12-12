#!/usr/bin/env python3
"""
Claude Code PreToolUse hook for Edit / Write / MultiEdit / NotebookEdit.
Codex apply_patch uses response_item messages from the current turn.

Goal: prevent the model from jumping to a code change on a reported bug
without first articulating the user-visible 现状 (current state) and 预期
(expected state). The block format is enforced by /fix-bug skill template;
this hook is the runtime check.

Two modes:
  - HARD (exit 2 → blocks Edit): /fix-bug skill is active in recent history,
    bug-shaped message present, no 现状/预期 block in subsequent assistant text.
  - SOFT (exit 0 + stderr): bug-shaped message present, /fix-bug NOT active,
    no 现状/预期 block.

Skip rule: if at least one Edit/Write/MultiEdit/NotebookEdit has already
fired since the bug message, the hook silently exits 0 (model is in
execution; only gate the FIRST Edit per bug message).
"""
import json
import os
import re
import sys

MAX_RECORDS = 50
FIXBUG_LOOKBACK = 10
GATED_TOOLS = {'Edit', 'Write', 'MultiEdit', 'NotebookEdit'}

# Bug-shape signals. Tuned to high-confidence patterns; false positives are
# costly because hard mode blocks. False negatives are tolerable because the
# soft mode is just a stderr suggestion.
BUG_PATTERNS = [
    re.compile(r'(?:^|\s)at [\w$.]+\([\w./]+:\d+\)', re.M),      # stack trace
    re.compile(r'Traceback \(most recent call last\)'),
    # CJK-safe: no \W boundary (CJK chars are \w, fail boundary on 崩溃/闪退). List composites explicitly.
    re.compile(r'(崩溃|崩了|闪退|崩死|崩|crashed?|crash)', re.I),
    re.compile(r'(?:不|没)(?:能|可以)?\s*work\b', re.I),
    re.compile(r"doesn'?t work|doesn'?t fire"),
    re.compile(r'为什么.{0,30}(错|失败|不|没)'),
    # Broader repair-verb family: bare "fix", Chinese 修/修复 with optional object, common error words.
    # SOFT mode tolerates false-positives (cost = single stderr); HARD mode only fires when /fix-bug active.
    re.compile(r'(?:\bfix\b|修\s*(?:这个|一下|个|下)\s*(?:bug|问题|这|这里|它)?|修复|\bbroken\b|出错|失败)', re.I),
    re.compile(r'\[Image[^\]]*\].{0,200}(?:错|崩|fail|error|失败|wrong|不对|bug)', re.I | re.S),
    # Restrict to line-start so casual mentions ("讲讲 /fix-bug 的逻辑") don't trigger
    re.compile(r'(?:^|\n)\s*/(?:[\w.-]+:)?fix-bug\b'),
    re.compile(r'<command-name>/(?:[\w.-]+:)?fix-bug</command-name>'),
]

# Format detection for 现状/预期 anchor.
# Strict pattern: matches the format the /fix-bug skill template prescribes,
# plus English variant for international use.
# Colon: accept both ASCII `:` and CJK full-width `：` (U+FF1A). In Chinese
# context, models naturally write full-width colons. Without this, HARD mode
# would falsely block when the user has actually complied.
BLOCK_PATTERN_ZH = re.compile(
    r'\*\*现状\*\*\s*[:：].{0,400}\*\*预期\*\*\s*[:：]', re.S
)
BLOCK_PATTERN_EN = re.compile(
    r'\*\*Current\*\*\s*:.{0,400}\*\*Expected\*\*\s*:', re.S | re.I
)
EXPECTED_LINE = re.compile(
    r'^[ \t]*\[预期\][ \t]*\S.*?—[ \t]*当前行为[:：][ \t]*\S.*?—[ \t]*目标行为[:：][ \t]*\S',
    re.M,
)

SKIP_PREFIXES = (
    '<system-reminder>', '<bash-input>', '<bash-output>',
    'Base directory for this skill:', 'Caveat:', '[Request interrupted',
    'tool_use_id',
)


def is_real_user_text(text: str) -> bool:
    if not text or not text.strip():
        return False
    s = text.lstrip()
    return not s.startswith(SKIP_PREFIXES)


def extract_user_text(record: dict) -> str:
    msg = record.get('message') or {}
    content = msg.get('content', '')
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for c in content:
            if not isinstance(c, dict):
                continue
            if c.get('type') == 'tool_result':
                return ''
            if c.get('type') == 'text':
                parts.append(c.get('text', ''))
        return '\n'.join(parts)
    return ''


def extract_assistant_text(record: dict) -> str:
    msg = record.get('message') or {}
    content = msg.get('content', [])
    if not isinstance(content, list):
        return ''
    parts = []
    for c in content:
        if isinstance(c, dict) and c.get('type') == 'text':
            parts.append(c.get('text', ''))
    return '\n'.join(parts)


def is_bug_shaped(text: str) -> bool:
    head = text[:1500]
    for pat in BUG_PATTERNS:
        if pat.search(head):
            return True
    return False


# The namespace is optional: a plugin skill records as `/dev-workflow:fix-bug`, but a
# `context: fork` skill or a user-level copy records the bare `/fix-bug`.
_FIXBUG_INVOKE_RE = re.compile(
    r'<command-name>/(?:[\w.-]+:)?fix-bug</command-name>'   # explicit slash-command wrap
    r'|(?:^|\n)\s*/(?:[\w.-]+:)?fix-bug\b',                 # or line-start mention (real invocation)
)


def fixbug_active(records: list, since_idx: int) -> bool:
    """Detect if /fix-bug skill was actually invoked (not just casually mentioned)
    in the last FIXBUG_LOOKBACK turns. Restricted to real invocations to avoid
    false-positive HARD blocks during meta-discussion of the skill itself."""
    lookback_start = max(since_idx, len(records) - FIXBUG_LOOKBACK)
    for r in records[lookback_start:]:
        msg = r.get('message') or {}
        content = msg.get('content', '')
        if isinstance(content, str):
            if _FIXBUG_INVOKE_RE.search(content):
                return True
        elif isinstance(content, list):
            for c in content:
                if isinstance(c, dict) and c.get('type') == 'text':
                    if _FIXBUG_INVOKE_RE.search(c.get('text', '')):
                        return True
    return False


def codex_records(stream):
    """Keep the last genuine request and its assistant messages only.

    A pending tool call can already appear in the rollout at PreToolUse.
    Only a completed, successful patch counts as an earlier edit.
    """
    records = []
    patches = set()
    for line in stream:
        # Skip bulky command results unrelated to a pending patch.
        if '"response_item"' not in line or ('"message"' not in line and
                '"apply_patch"' not in line and not patches):
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if not isinstance(entry, dict) or entry.get("type") != "response_item":
            continue
        item = entry.get("payload") or {}
        if not isinstance(item, dict):
            continue
        kind = item.get("type")
        call_id = item.get("call_id")
        if kind in ("custom_tool_call", "function_call") and item.get("name") == "apply_patch":
            if call_id:
                patches.add(call_id)
        elif kind in ("custom_tool_call_output", "function_call_output") and call_id in patches:
            patches.discard(call_id)
            output = str(item.get("output", ""))
            if "Success. Updated the following files:" in output:
                records = []
        elif kind == "message":
            role = item.get("role")
            text = "\n".join(c.get("text", "") for c in (item.get("content") or [])
                             if isinstance(c, dict) and c.get("type") in ("input_text", "output_text"))
            if role == "user" and is_real_user_text(text) and not text.lstrip().startswith(
                    ("# AGENTS.md instructions", "<environment_context>", "<skill>", "<permissions instructions>")):
                # Codex also uses $plugin:skill for explicit invocations.
                text = re.sub(r"^(\s*)\$(?=(?:[\w.-]+:)?fix-bug\b)", r"\1/", text, flags=re.M)
                records = [{"type": "user", "message": {"content": text}}]
                patches.clear()
            elif role == "assistant" and records and text:
                records.append({"type": "assistant", "message": {
                    "content": [{"type": "text", "text": text}]}})
    return records


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        sys.exit(0)

    if data.get('isSidechain'):
        sys.exit(0)

    tool_name = data.get('tool_name', '')
    codex = tool_name == "apply_patch"
    if not codex and tool_name not in GATED_TOOLS:
        sys.exit(0)

    tx_path = data.get('transcript_path')
    if not tx_path or not os.path.isfile(tx_path):
        sys.exit(0)

    try:
        with open(tx_path, errors='ignore') as fh:
            if codex:
                records = codex_records(fh)
            else:
                records = []
                for line in fh.readlines()[-MAX_RECORDS:]:
                    try:
                        records.append(json.loads(line))
                    except ValueError:
                        continue
    except OSError:
        sys.exit(0)

    # Find most recent typed user message
    last_user_idx = None
    for i in range(len(records) - 1, -1, -1):
        r = records[i]
        if r.get('type') != 'user':
            continue
        if r.get('agentId') or r.get('isSidechain'):
            continue
        msg = r.get('message') or {}
        content = msg.get('content', '')
        if isinstance(content, list) and any(
            isinstance(c, dict) and c.get('type') == 'tool_result' for c in content
        ):
            continue
        text = extract_user_text(r)
        if is_real_user_text(text):
            last_user_idx = i
            break

    if last_user_idx is None:
        sys.exit(0)

    user_text = extract_user_text(records[last_user_idx])
    if not is_bug_shaped(user_text):
        sys.exit(0)

    # Skip rule: if any GATED_TOOLS Edit already happened since the bug message,
    # silently exit (model is in execution mode)
    for r in records[last_user_idx + 1:]:
        if r.get('type') != 'assistant':
            continue
        msg = r.get('message') or {}
        content = msg.get('content', [])
        if not isinstance(content, list):
            continue
        for c in content:
            if isinstance(c, dict) and c.get('type') == 'tool_use':
                if c.get('name') in GATED_TOOLS:
                    sys.exit(0)

    # Check assistant text outputs for 现状/预期 block
    has_block = False
    for r in records[last_user_idx + 1:]:
        if r.get('type') != 'assistant':
            continue
        text = extract_assistant_text(r)
        if not text:
            continue
        if any(pattern.search(text) for pattern in (BLOCK_PATTERN_ZH, BLOCK_PATTERN_EN, EXPECTED_LINE)):
            has_block = True
            break

    if has_block:
        sys.exit(0)

    # No block. Decide mode.
    if fixbug_active(records[:1] if codex else records, last_user_idx):
        sys.stderr.write(
            '[fix-gate] 编辑前请用「[预期] 位置 — 当前行为：… — 目标行为：…」'
            '或「**现状**: … / **预期**: …」说明用户看到的变化，任选一种。\n'
        )
        sys.exit(2)
    else:
        note = '[fix-suggest] 编辑前建议用 [预期] 单行或 **现状** / **预期** 两行说明用户看到的变化。'
        if codex:
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "PreToolUse", "additionalContext": note}}, ensure_ascii=False))
        else:
            print(note, file=sys.stderr)
        sys.exit(0)


if __name__ == '__main__':
    main()
