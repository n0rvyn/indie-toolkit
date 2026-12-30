"""Ask for one completion check on an explicit unfinished-work sign-off."""
import json
import re
import sys
import unicodedata

# Keep status reports separate from a decision to defer work.
UNFINISHED = re.compile(
    r"(?:还剩|剩下|剩余|余下|其余|尚未|未能|还没|仍未|没有完成|没跑完|待验证)"
    r"|(?:下次|下一轮|稍后|回头)再(?:检查|核对|验证|跑完|完成)|继续(?:核|查|完成|验证|处理|跑|测试|检查)|再(?:完成|继续)(?:核|查|验证|处理|跑|测试|检查)"
    r"|\b(?:remaining|unfinished|unchecked|the rest|still need to|have yet to|"
    r"(?:have not|haven['’]t|did not|didn['’]t) (?:yet )?(?:check|verif|test|run|finish|review)\w*|"
    r"(?:continue|finish|run) (?:the )?(?:tests?|testing|checks?|checking|review|verification))\b",
    re.I,
)
DEFER = re.compile(
    r"(?:下次|下一轮|等你回来|之后再|稍后再|回头再|以后再).{0,10}?(?:做|核|检查|查|完成|验证|处理|跑|测|继续)"
    r"|留给你(?:做|核|查|完成|验证|处理|跑|测)"
    r"|(?:如果你想|如果你需要|如果你愿意|需要的话|要不要我|需要我|是否要我).{0,12}?继续"
    r"|\b(?:if you(?:['’]d)? (?:want|like)|let me know if|(?:should|shall) (?:i|we)).{0,36}?"
    r"\b(?:continue|finish|verify|check|run)\b"
    r"|\b(?:i|we)(?:['’]ll| will) .{0,70}?\b(?:later|next time|next session|next turn|tomorrow)\b",
    re.I,
)
# A blocker for one item must not excuse a separate deliverable.
BLOCKED = re.compile(
    r"按(?:你的?|用户)?(?:要求|指示)(?:先)?(?:暂停|停止|停下|到此为止)|你(?:明确)?(?:叫停|要求暂停|要求停止)"
    r"|(?:应你要求|按你的要求|已按要求|依照你的指示)(?:先)?(?:停|暂停)|(?:用户|你)(?:明确)?(?:禁止|不允许)|未获授权|无权访问|未授权|权限不足|拒绝访问|尚未授权"
    r"|等你(?:确认|批准|授权)|需要(?:你|用户)(?:本人|手动)?(?:授权|登录|扫码|解锁|批准|确认)|验证码|安全验证|访问受限|设备离线"
    r"|(?:返回|HTTP)\s*(?:401|403|429)(?!\d)|(?:按要求|本轮)(?:只读|仅审阅|仅分析|仅讨论)"
    r"|\b(?:as requested|you (?:asked|told) me to (?:stop|pause)|permission denied|"
    r"(?:needs?|requires?|waiting for) (?:your )?(?:approval|permission|login|authorization)"
    r"|not authorized|out of scope|read[ -]only review|captcha|device (?:is )?offline)\b",
    re.I,
)
REASON = (
    "检查是否提前收尾。先核对用户最新指令、范围和已完成证据。若用户叫停、只需状态或工作已完成，"
    "尊重原意，不重启任务。对仍获授权且可执行的工作，实际完成并验证后再答复，不能只改措辞。"
    "若遇阻，说明已尝试的操作、具体阻碍及受影响范围，继续独立可做的部分。"
    "这条提醒不授予任何新权限，不重复已执行的对外操作，不得隐瞒未完成项。"
)


def outside_fences(text):
    fence = None
    for line in text.splitlines():
        stripped = line.lstrip(" \t")
        if fence:
            if stripped.startswith(fence) and not stripped[len(fence):].lstrip(fence[0]).strip():
                fence = None
        elif match := re.match(r"`{3,}|~{3,}", stripped):
            fence = match.group()
        else:
            yield line


def should_continue(message):
    text = unicodedata.normalize("NFKC", message)
    text = "\n".join(outside_fences(text))
    text = re.sub(r"(?m)^[ \t]*>.*$|\x60[^\x60\n]*\x60|「[^」\n]*」|“[^”\n]*”|\x22[^\x22\n]*\x22", "", text)
    text = re.sub(r"[*_\u200b]", "", text)
    # A follow-up question can refer to the immediately preceding sentence.
    # Reset at a contrast so one blocked task cannot excuse another.
    for group in re.split(r"[,，。.]\s*(?:但|而|(?:however|but)\b)\s*", text, flags=re.I):
        previous = ""
        for part in re.split(r"[。！？!?\n；;]+|(?<=\.)\s+", group):
            if not part.strip():
                continue
            if DEFER.search(part) and UNFINISHED.search(previous + " " + part):
                if not BLOCKED.search(part) and not BLOCKED.search(previous):
                    return True
            previous = part
    return False


def main():
    try:
        event = json.load(sys.stdin)
    except (ValueError, OSError):
        return
    if not isinstance(event, dict) or event.get("hook_event_name") != "Stop" or event.get("stop_hook_active"):
        return
    message = event.get("last_assistant_message")
    if isinstance(message, str) and should_continue(message):
        print(json.dumps({"decision": "block", "reason": REASON}, ensure_ascii=False))


if __name__ == "__main__":
    main()
