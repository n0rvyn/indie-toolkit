---
name: test-changes
description: "Use when the user says 'test changes', 'run tests', 'test the build', or after execute-plan completes in a run-phase. Runs the project's build/test/lint suite and returns a filtered report with errors only. Branches on project type: Apple projects (.xcodeproj/.xcworkspace) run xcodebuild from the main session with diff-scoped -only-testing; other projects dispatch the dev-workflow:test-runner sub-agent."
effort: medium
---

## Overview

Two execution paths:

- **Apple path** (project root contains `.xcodeproj` or `.xcworkspace`): run `xcodebuild test` from the **main session**, scoped to suites in the recent diff, with destination checks and scoped launch diagnostics. **Do NOT dispatch a sub-agent.**
- **Other projects**: dispatch the `dev-workflow:test-runner` sub-agent.

In both cases, write a structured report to `.claude/test-reports/test-run-{ts}.md` so `run-phase` parsing stays consistent.

### Why "main session only" for Apple

The real constraint is **single-process serialization** of `xcodebuild test`, not anything Apple-specific about which process invokes it. Two concurrent `xcodebuild test` runs break in three ways:

1. **DerivedData `build.db` SQLite lock**: both processes write to the same `~/Library/Developer/Xcode/DerivedData/<Project>-<hash>/Build/Intermediates.noindex/XCBuildData/build.db`, second writer fails with `database is locked`.
2. **`simctl` state is global**: one process can shut down the simulator the other is using, mid-test.
3. **CoreSimulator daemon contention**: under multi-sim CPU load, the simulator's internal system apps (SpringBoard, MobileCal) can't finish launching within 30 seconds → FRONTBOARD process-launch watchdog SIGKILLs them → entire test run aborts.

Coordinate tests in the main session. Check active work first and serialize runs sharing a project, a device or simulator resources. Wait for the owner to release contested resources.

## Process

### Step 1: Detect Project Type

From project root, check for Apple project markers:

```bash
# `find | grep -q .` — the pipeline's status is grep's, so "no match" really is false.
# (The old `ls … | head -1 > /dev/null` took head's status and printed "apple" everywhere.)
if command find . -maxdepth 1 \( -name '*.xcodeproj' -o -name '*.xcworkspace' \) | grep -q .; then
  echo "apple"
else
  echo "other"
fi
```

If `apple` → **Step 2A**. Otherwise → **Step 2B**.

### Step 2A: Apple Path (run from main session)

Run the following Bash snippets in one shell context in the main session, preserving variables between steps. Never delegate to a sub-agent.

#### A1. Identify scheme

```bash
SCHEME=$(xcodebuild -list -json 2>/dev/null | python3 -c "
import sys, json
try:
    d = json.load(sys.stdin)
    schemes = (d.get('project') or d.get('workspace') or {}).get('schemes', [])
    print(schemes[0] if schemes else '')
except Exception:
    pass
")

if [[ -z "$SCHEME" ]]; then
  echo "❌ No scheme detected. Configure a shared scheme in Xcode (Product → Scheme → Manage Schemes → check 'Shared')."
  # Write minimal FAIL report at A8 and return.
fi
```

The python block tolerates malformed JSON, missing `project`/`workspace` keys, and empty `schemes` arrays — all return empty `$SCHEME` instead of a traceback.

#### A2. Derive `-only-testing` filters from diff

```bash
# Prefer uncommitted changes; if empty, fall back to the most recent commit.
CHANGED=$(git diff --name-only HEAD 2>/dev/null)
[[ -z "$CHANGED" ]] && CHANGED=$(git diff --name-only HEAD~1..HEAD 2>/dev/null)

# Filter to Swift test files: under any *Tests/ directory (root- or nested-), file ending in Tests.swift.
# Matches: LifuelTests/RecordHistoryRowTests.swift (root), LifuelTests/Sub/TimerStateTests.swift (nested),
#          apps/X/MyAppTests/AuthTests.swift (deep). Drops non-test files like LifuelTests/Helper.swift.
TEST_FILES=$(echo "$CHANGED" | grep -E '(^|/)[^/]*Tests/.*Tests\.swift$' || true)
```

For each test file, derive `-only-testing:<TestTarget>/<SuiteName>`:

- **TestTarget**: walk *up* the path from the file; the deepest ancestor directory whose name ends in `Tests` is the target (handles `apps/Tests/MyAppTests/Foo.swift` → `MyAppTests`, not `Tests`).
- **SuiteName**: file basename without `.swift` (e.g., `RecordHistoryRowTests`).

```bash
ONLY_TESTING_FLAGS=""
# Use `while read` instead of `for f in` — paths with spaces (legal in Xcode group folders) word-split otherwise.
while IFS= read -r f; do
  [[ -z "$f" ]] && continue
  # Walk up the path, find the deepest ancestor matching *Tests.
  TARGET=""
  d=$(dirname "$f")
  while [[ "$d" != "." && "$d" != "/" && -n "$d" ]]; do
    base=$(basename "$d")
    if [[ "$base" == *Tests ]]; then
      TARGET="$base"
      break
    fi
    d=$(dirname "$d")
  done
  [[ -z "$TARGET" ]] && continue
  SUITE=$(basename "$f" .swift)
  ONLY_TESTING_FLAGS+=" -only-testing:${TARGET}/${SUITE}"
done <<< "$TEST_FILES"
```

**Fallback policy**: if `ONLY_TESTING_FLAGS` is empty, do **NOT** run the full test suite — full-suite runs are 5–15 minutes on real projects and waste CI time when the diff doesn't touch any test files. Instead, run **build only** in A4 (or, on the A3 degraded path, the build-for-testing that already subsumes it) and report:

> `No *Tests.swift files in diff — ran build only. Re-invoke with explicit -only-testing targets to run tests.`

#### A2.5 Select the destination

Honor the requested platform and device. For a macOS-only scheme use `DESTINATION="platform=macOS"` and skip A3. For iOS prefer an authorized real device. Check connection, pairing and lock state. Compare `xcrun devicectl list devices`, hardware UDIDs from `xcrun xctrace list devices` and `xcodebuild -showdestinations -scheme "$SCHEME"`. Do not substitute a CoreDevice identifier. If several eligible devices remain after applying user and project instructions, ask which to use.

For a real device, set `DEVICE_NAME`, `DEVICE_UDID` and `DESTINATION="platform=iOS,id=$DEVICE_UDID"`. Skip A3. Keep device-specific failures on that device. For code 74, IDE disconnection or timeout, correlate the runner log and result bundle with connection changes, network permissions and device authorization prompts. An exit code alone does not identify the cause. Preserve the runner, app data and shared services.

#### A3. Simulator selection and compilation fallback

Only inspect simulators when the task allows that destination. Check `xcrun simctl list devices booted` and ownership. Select the authorized, available UDID, resolve ambiguity with the user and leave other simulators alone. Set `BOOTED_UDID`, `DEVICE_NAME` and `DESTINATION="platform=iOS Simulator,id=$BOOTED_UDID"`. Never pick the first row or use a device name. Starting a simulator requires explicit authorization. Verify readiness before testing.

Without a suitable destination, compile the test targets with `xcodebuild build-for-testing -scheme "$SCHEME" -destination 'generic/platform=iOS Simulator'` if appropriate for the target. Preserve hardware-specific build requirements. Skip A4–A6, record the actual build outcome and report `Tests not run` with the reason. Compilation cannot satisfy a required test run.

#### A4. Build (skip after the A3 compilation fallback)

```bash
RUN_DIR=$(mktemp -d) || exit 1
xcodebuild build \
  -scheme "$SCHEME" \
  -destination "${DESTINATION:-generic/platform=iOS Simulator}" \
  -quiet 2>&1 | tee "$RUN_DIR/build.log"
BUILD_EXIT=${PIPESTATUS[0]}
```

If `BUILD_EXIT != 0`: write report with build failure, skip A5, return.

#### A5. Test (only if `ONLY_TESTING_FLAGS` non-empty)

```bash
RESULT_BUNDLE="$RUN_DIR/test.xcresult"
LOG="$RUN_DIR/test.log"

xcodebuild test \
  -scheme "$SCHEME" \
  -destination "$DESTINATION" \
  $ONLY_TESTING_FLAGS \
  -resultBundlePath "$RESULT_BUNDLE" \
  2>&1 | tee "$LOG"
TEST_EXIT=${PIPESTATUS[0]}
```

#### A5.1 Tests actually executed (authoritative)

`TEST SUCCEEDED`, exit code 0 and grep can all read green when zero tests ran (a `-only-testing` name that matches nothing, a file-scope `@Test`, a missing `()` on a test id). The only trustworthy count is the result bundle's:

```bash
xcrun xcresulttool get test-results summary --path "$RESULT_BUNDLE" --compact \
  | python3 -c 'import sys,json; d=json.load(sys.stdin); print(d.get("totalTestCount",0), d.get("failedTests",0), d.get("result"))'
```

`totalTestCount == 0` → Tests **FAIL** with `Reason: no tests executed`, whatever the exit code says. A missing or unreadable result bundle cannot establish a pass.

#### A6. Diagnose before one scoped retry

On a nonzero simulator run, inspect the failing process, result bundle and logs for launch failures such as `IDELaunchiPhoneSimulatorLauncher`, `0x8BADF00D`, `FRONTBOARD`, `RequestDenied` or a watchdog timeout. Verify contention, load and the original UDID's state. Preserve the first run. Never shut down other devices, reset the simulator fleet, restart shared services or switch targets to recover.

Retry only a confirmed transient launch failure after its cause clears, with the original approved simulator still booted and available. Repeat A5 once with identical test selection and destination, a fresh `RUN_DIR` for the retry, then repeat A5.1 on that bundle. Keep both attempts in A8. Do not retry assertion failures or zero matches. If blocked or the retry fails, report FAIL with evidence and unresolved conditions.

#### A7. Filter output

Keep only these line patterns in the report. Build phase reads the original `$RUN_DIR/build.log`; test phase reads `$LOG` (which A6 reassigns to the retry log if recovery ran, so the filter sees the most recent test output):

- Compile errors/warnings: `error:`, `warning:`
- XCTest: `Test Case '-[…]' passed|failed`
- Swift Testing: lines containing `recorded an issue` (failure) or `recorded a known issue`, plus the `Test run with N tests … (passed|failed)` summary. Do NOT filter on `✔`/`✘`/`◇` glyphs: some toolchains print private-use code points, so a glyph filter drops every failure line
- Suite summary: `Test Suite '…' passed|failed`, `Executed N tests, with M failures`
- Crash tokens: `0x8BADF00D`, `FRONTBOARD`, `RequestDenied`

Drop everything else (compile noise, Copying / Linking lines, etc.). Cap each section at 200 lines; append `... (N more lines truncated)` if exceeded.

#### A8. Write report

When a required test could not run, record overall FAIL and test result SKIPPED with the actual reason. Report compile-only success separately.

Create `.claude/test-reports/` if missing. Write `.claude/test-reports/test-run-{YYYY-MM-DDTHH-MM-SS}.md`:

```markdown
## Test Report

**Timestamp:** {ISO 8601}
**Project:** {root basename}
**Path:** apple
**Scheme:** {SCHEME}
**Destination:** {actual platform and selected UDID when applicable, or build-for-testing only}
**Status:** {PASS | FAIL}
**Tests executed:** {totalTestCount from A5.1, or "n/a — tests not run"}

### Build
**Command:** {actual build command — plain `build`, or `build-for-testing` on the degraded path}
**Result:** {PASS | FAIL} (exit code {N})
{filtered build output if FAIL}

### Tests
**Command:** {actual test command and result bundle path, or skipped with reason}
**Targets:** {list of -only-testing flags, or the actual skip reason}
**Result:** {PASS | FAIL | SKIPPED} (exit code {N})
**Recovery:** {none | applied — {token that triggered}}
{if totalTestCount == 0: **Reason:** no tests executed — list the -only-testing flags; they matched nothing}
{filtered per-test pass/fail lines if FAIL}

### Lint
**Result:** SKIPPED (no lint configured for Apple projects)
```

#### A9. Plan-supplied commands — ignored on Apple path

The `test-runner` agent (non-Apple) extracts verification commands from the plan file. The Apple path **ignores** plan-supplied commands to keep all `xcodebuild test` invocations on the established invocation template (`-destination "$DESTINATION"` — device or booted-sim UDID — + `-only-testing` + isolated `-resultBundlePath`). A plan-supplied command using `name=` instead of `id=`, or omitting `-only-testing`, would re-introduce the failure modes Step 2A is designed to prevent. If the plan needs different test targets, surface that in the report and let the user decide.

### Step 2B: Other Projects (dispatch sub-agent)

For non-Apple projects, dispatch `dev-workflow:test-runner` with `model: "sonnet"` (always pass explicitly):

```
Run the project's build, test, and lint suite.

Project root: {project root}
Plan file: {plan file path, or "none" if standalone}
```

The agent detects the project type (Node / Swift Package / Cargo / Go / Python) and writes a report to `.claude/test-reports/`.

**Why pass `model: "sonnet"` explicitly:** if the parent session runs a 1M-context variant (e.g., `claude-opus-4-7[1m]`), agent dispatch may inherit the 1M context flag and fail with `API Error: Extra usage is required for 1M context`. The explicit `model: "sonnet"` parameter (no `[1m]` suffix) forces standard 200k context and bypasses the billing gate. Standard sonnet context is sufficient for a single test-suite run.

### Step 3: Process Results

1. Read the report file (Apple path: written in A8; sub-agent path: from agent's return).
   - If sub-agent didn't return a path, search `.claude/test-reports/test-run-*.md` and use the most recent.
2. Present summary to user:
   - Build: PASS/FAIL
   - Tests: X/Y passed (Z failed) — for Apple path, also note `Recovery: applied` if it ran
   - Lint: PASS/FAIL/SKIPPED
3. If any failures: show the filtered errors from the report (already filtered — do not re-filter).

**Standalone mode** (not within run-phase):
- All pass: "All build, test, and lint checks pass."
- All pass + 改动 > 0：追加 hint「下一步可 `/review-execution` 做 5-lens 深审（correctness / test-coverage / breaking-changes / root-cause-depth）」
- Failures: present errors and suggest fixing in main context.

## State Integration

When running within a phase orchestrated by `run-phase`:

- After report is written, do NOT update `phase_step` (orchestrator owns state transitions)
- Output the report path for run-phase to read
- Output: "Test run complete. Returning to run-phase."

## Completion Criteria

- Project type detected (apple / other)
- Apple path: build + (test or skip-with-reason) executed from main session, recovery applied at most once if triggered, report written
- Other path: test-runner agent dispatched and returned, report read
- Summary presented to user
- When in run-phase context: report path output for orchestrator
