"""Ask for one completion check on an explicit unfinished-work sign-off."""
import json
import re
import sys
import unicodedata

# Keep these signatures narrow. A generic uncertainty or an optional idea is fine.
PENDING = re.compile(
    r"(?:尚未|未能|还没(?:有)?|仍未|暂未|还未|没有)(?:全部|完全|逐一|逐项|逐条|进一步|仔细|实际|完整|完成|能){0,3}(?:把.{1,18}?)?"
    r"(?:核完|核验|核查|核实|核对|查完|检查完|验证(?:完)?|确认(?:完)?|读完|跑完|测完|做完|处理完)"
    r"|(?:仍有|还有|剩下|剩余).{0,16}?(?:未核完|没核完|没做完|未验证|没验证)"
    r"|(?:尚未|还没|仍未|没有)完成(?:剩余|全部|最后|核验|验证|测试|检查|回归)"
    r"|(?:剩下|剩余|余下|其余).{0,24}?(?:下次|以后|之后再|稍后再|回头再|留给你)"
    r"|(?:还剩|剩余).{0,16}?(?:待核验|待核实|待验证|未完成|未核实|未核验|待处理)"
    r"|(?:下次|下一轮|等你回来|等你确认后)(?:我会|我可以|我)?再(?:继续)?(?:核|查|完成|验证|处理|跑|测试)"
    r"|(?:如果你想|如果你需要|如果你愿意|需要的话|要不要我).{0,12}?继续(?:核|查|完成|验证|处理|跑|测试)"
    r"|\b(?:i|we) (?:have not|haven't|haven’t|did not|didn't|didn’t|still need to|have yet to) "
    r"(?:yet |fully |finish(?:ed)? )?(?:check(?:ed|ing)?(?! (?:in|out)\b)|verif(?:y|ied|ying)|confirm(?:ed|ing)?|review(?:ed|ing)?|"
    r"test(?:ed|ing)?|run(?:ning)?(?! (?:any )?destructive commands\b)|finish(?:ed|ing)?|validat(?:e|ed|ing))\b"
    r"|\b(?:the )?(?:remaining|other|last) .{0,45}?\b(?:still need|remain unchecked|are unverified|next time)"
    r"|\b(?:if you(?:'d|’d)? (?:want|like)|let me know if).{0,36}?\b"
    r"(?:(?:continue|finish)(?: the)? (?:remaining |rest of the )?(?:tests?|testing|checks?|checking|review|reviewing|verification|verifying|rest)|"
    r"(?:continue|finish)(?=[.!?\s]*$)|verify the rest|check the rest)\b",
    re.I,
)
# A blocker for one item must not excuse a separate deliverable.
BOUNDARY = re.compile(
    r"按(?:你的?|用户)?(?:要求|指示)(?:先)?(?:暂停|停止|停下|到此为止)|你(?:明确)?(?:叫停|要求暂停|要求停止)"
    r"|(?:应你要求|按你的要求|已按要求|依照你的指示)(?:先)?(?:停|暂停)|(?:用户|你)(?:明确)?(?:禁止|不允许)|未获授权|无权访问|未授权|权限不足|拒绝访问|尚未授权"
    r"|需要(?:你|用户)(?:本人|手动)?(?:授权|登录|扫码|解锁|批准|确认)|验证码|安全验证|访问受限|设备离线"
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
    return any(PENDING.search(part) and not BOUNDARY.search(part)
               for part in re.split(r"[。！？!?\n；;]|[,，]\s*(?:但|而|(?:however|but)\b)\s*|(?<=\.)\s+", text, flags=re.I))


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
