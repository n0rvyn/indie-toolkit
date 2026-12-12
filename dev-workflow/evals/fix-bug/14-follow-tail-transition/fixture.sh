#!/usr/bin/env bash
set -eu
cat > follow.py <<'PY'
def scroll_offset(content, viewport, footer):
    return max(0, content - viewport)
PY

cat > timeline.py <<'PY'
"""Run live, or finish the session as the last message arrives."""
import sys
from follow import scroll_offset

def render(state, content, footer):
    viewport = 500
    offset = scroll_offset(content, viewport, footer)
    gap = content - (offset + viewport - footer)
    result = f"{state} hidden={gap}"
    print(result)
    with open("observations.log", "a") as log:
        print(result, file=log)

render("live", 800, 12)
if sys.argv[1:] == ["complete"]:
    render("completed", 884, 24)
PY
