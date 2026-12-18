#!/bin/bash
# Check tool paths and shell targets against the same project policy.
result=$(python3 "$(dirname "$0")/codex_patch.py" project) || exit 2
if [ "$result" = "hit" ]; then
    echo '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"Direct editing of .pbxproj/.xcworkspace files is prohibited. Use Xcode or xcodebuild to manage project structure."}}'
fi
