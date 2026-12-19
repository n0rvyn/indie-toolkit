---
name: swiftui-visual-audit
compatibility: Requires macOS and Xcode
description: "Inspect rendered SwiftUI screens for visual problems on macOS, iOS or iPadOS. Use for a targeted visual review, screenshot comparison, or an app-wide audit across appearances. Respect the requested coverage. For capture alone on Mac use mac-app-shot. For a standalone design handoff gap report use design-parity-audit."
effort: medium
---

# SwiftUI Visual Audit

Review what the user actually sees. A successful build cannot establish that labels fit, colors remain legible or a selected state is distinguishable.

## Scope and evidence

- Use the requested screens, states, device, appearance and comparison baseline. For a clipped label, inspect its screen and relevant adjacent controls or changed states. For an app-wide audit, inventory every reachable view, sheet, modal and relevant subview, including light and dark unless scoped otherwise. Track what remains unseen.
- Use supplied images for visible facts. Identify the build and state before claiming a current fix. A screenshot of one state cannot establish interaction behavior. For a verified fix, repeat the affected user action and inspect the resulting render.
- For live checks, inspect available destinations and project rules first. Prefer the requested device. Check connected hardware before proposing a simulator. Respect device, shared desktop and launch authorization. Ask only about unresolved choices that affect the result. For physical XCTest read `../../references/xc-ui-test-guide.md` §0 before launch and follow the iOS cleanup guidance below.

## Choose a method

Reuse existing screenshots, previews, app controls or tests when they answer the question. For a live Mac window use `mac-app-shot` when useful. For systematic capture, the platform profiles below are examples. An audit alone does not authorize app edits, new test hooks or permanent identifiers.

When using XCUITest, confirm navigation reached the intended state. Keep named attachments and use `xcrun xcresulttool export attachments --path <this-run.xcresult> --output-path <dir>` with its manifest. Tie each image to its screen, appearance and state. An off-screen or ambiguous control needs another route or a coverage note. Distinguish fixtures from live data.

## Review and report

Inspect the images directly or use the rubric in `../../agents/render-auditor.md`. Compare peers side by side for hierarchy, alignment, dimensions, typography, spacing, color, borders and state transitions. Check truncation, untranslated keys and contrast. Investigate suspected crashes and unresponsive controls with interaction evidence or logs.

For larger sets when delegation is authorized and useful, dispatch `apple-dev:render-auditor` with platform, absolute project root, PNG paths, view names, appearances, states, expected controls, crash logs and capture notes. Respect model budgets. Verify significant findings against the original images. If a batch fails or cannot be judged, inspect it directly when feasible or report the missing coverage. Preserve any explicitly required independent review.

Report concrete findings with screen, state and evidence. Identify unverified areas. Match detail to the request. Do not turn an audit into a fix campaign without authorization.

## Forcing light/dark (platform-neutral core + per-platform note)

Use the app’s existing appearance control first. When test edits are authorized and needed, a scene-local override can cover the relevant windows:
```swift
static var auditColorScheme: ColorScheme? {
  switch ProcessInfo.processInfo.environment["AUDIT_APPEARANCE"]?.lowercased() {
  case "light": return .light; case "dark": return .dark; default: return nil } }
```
Pass the override only to the test launch. When absent, preserve the existing app preference. If the app reads an appearance key via `@AppStorage`, a launch argument such as `-appearanceMode dark` can select a state for that run. Test the actual picker separately when its behavior matters.

⛔ **Never use `XCUIDevice.shared.appearance` on a real device.** It changes the **user's own system setting**, and there is no way to put it back: the API accepts only `.light` / `.dark`, and `.unspecified` throws at runtime (`Failed to set appearance mode: Requested appearance value (0) is not valid` — measured, iPhone 16 Pro / iOS 27 / Xcode 26.3). It is also write-only, so the harness cannot even learn what the setting was before it clobbered it. A run that leaves someone's phone forced to light is worse than a run that never happened.
- Use the env-gated `.preferredColorScheme` hook above instead — it changes only the app, never the device.
- If an existing harness changes the device appearance, avoid that path. Use an app-local alternative or report the uncovered appearance.

- **macOS note:** `-AppleInterfaceStyle Light` is a **NO-OP** (only `Dark` forces dark; `Light` falls through to system) — use an app-local setting or the optional hook above.
- **iOS note:** the `@AppStorage` + `launchArguments` route works directly; no `-AppleInterfaceStyle` needed. Watch orientation (see iOS profile — iPad defaults landscape and rotates screenshots).

## Platform profiles

### macOS

Harness shape (adapt the navigation per app):
```swift
final class AuditShotTests: XCTestCase {
    let appearances = ["Dark", "Light"]
    func launch(_ mode: String) -> XCUIApplication {
        let app = XCUIApplication()
        app.launchEnvironment = ["AUDIT_APPEARANCE": mode]   // see Forcing light/dark
        app.launchArguments = ["-uiTestFreshLaunch", "1", "-ApplePersistenceIgnoreState", "YES"]
        app.launch(); _ = app.windows.firstMatch.waitForExistence(timeout: 20); return app
    }
    func shoot(_ app: XCUIApplication, _ name: String) {
        let a = XCTAttachment(screenshot: app.windows.firstMatch.screenshot())   // WINDOW element, not screen
        a.name = name; a.lifetime = .keepAlways; add(a)
    }
    func el(_ app: XCUIApplication, _ id: String) -> XCUIElement {
        app.descendants(matching: .any).matching(NSPredicate(format: "identifier == %@", id)).firstMatch
    }
    // one method per area; loop `appearances`; navigate by id; shoot() at each View.
}
```
Run: `xcodebuild test -scheme <X> -destination 'platform=macOS' -only-testing:<UITests>/AuditShotTests -parallel-testing-enabled NO`. (UI tests need a live Aqua/GUI session; they time out headless.)

macOS gotchas:
- **Settings / separate-scene windows:**
  - The toolbar-style Settings window **resizes per pane** → never identify it by width.
  - `app.windows.element(boundBy: 0)` = the frontmost (Settings) window while it's open. `XCUIScreen.main.screenshot()` grabs the **wrong display** (often your terminal) — always screenshot a **window element**, never the screen.
  - If navigation crashes, retain the reproduction and logs. A direct launch into a pane can isolate the render, but leaves the navigation failure open.
- Inspect both stderr and the crash report for the matching run. A SwiftUI fatal error message can identify a missing environment object even when the stack lacks application frames.

### iOS

Before physical XCTest, read `../../references/xc-ui-test-guide.md` section 0. Capture/restore meaningful prior state; interruption requires verified supported recovery cleanup. Never toggle rotation lock/permissions silently.

Hard-won on iPad real-device (works on simulator too). Harness shape:
```swift
import XCTest
import UIKit

final class AuditShotTests: XCTestCase {
    let appearances = ["dark", "light"]
    @MainActor func launch(_ mode: String, modeRequiresPortrait: Bool = false) -> XCUIApplication {
        let prior = XCUIDevice.shared.orientation  // before launch or orientation change
        let meaningful: [UIDeviceOrientation] = [.portrait, .portraitUpsideDown, .landscapeLeft, .landscapeRight]
        let restore = meaningful.contains(prior) ? prior : .portrait
        addTeardownBlock {
            await MainActor.run { XCUIDevice.shared.orientation = restore }
        } // normal/assertion-failure cleanup; hard termination still needs post-recovery verification
        let app = XCUIApplication()
        app.launchEnvironment = ["UITEST_MODE": "1" /* + app's seed/userId env */]
        app.launchArguments = ["-appearanceMode", mode,            // app's @AppStorage appearance key
                               "-ApplePersistenceIgnoreState", "YES"]
        app.launch()
        if modeRequiresPortrait { XCUIDevice.shared.orientation = .portrait }
        return app
    }
    @MainActor func shoot(_ app: XCUIApplication, _ name: String) {
        let a = XCTAttachment(screenshot: app.screenshot())        // WHOLE SCREEN (single window), not a window element
        a.name = name; a.lifetime = .keepAlways; add(a)
    }
}
```
Example destinations for authorized runs (adapt the scheme and test names):
- Simulator: `xcodebuild test -scheme <X> -destination 'platform=iOS Simulator,id=<UDID>' -only-testing:<UITests>/AuditShotTests`
- Real device (when SOP requires): `... -destination 'platform=iOS,id=<UDID>'`. Get the hardware UDID from `xcrun xctrace list devices`.

iOS gotchas:
- Set portrait only for a requested portrait check. Verify the captured orientation.
- If repeated launches stall, check device and runner readiness. Wait for a visible state before capture.
- **Deep-scroll `isHittable` false-positive**: XCUITest reports an off-screen, deeply-scrolled card as `isHittable` → a tap "lands" but does nothing, and you capture the parent screen instead of the pushed page. Fix: in your tap helper, **drop the coordinate-fallback** (it mis-taps), `swipeUp` to reveal then tap **only if `isHittable`**; if still flaky, fall back to **label navigation** (`label CONTAINS "…"` predicate + swipe-until-hittable — proven to reach deep cards).
- **Back / pop fragility**: a custom tab bar may pop its NavigationStack only on specific re-taps (e.g. re-tapping the Home tab posts `.resetHomeTab`; other tabs don't pop). Screens that hide the nav bar have no system back button. Prefer **fresh launch per screen** over `goBack` to avoid this entirely.
- **Crash diagnosis (real device)**: pull crash reports with `idevicecrashreport -e -k /tmp/crashes`, then read the `.ips` **triggered-thread stack** (JSON 2nd line → `threads[].triggered` frames). This shows e.g. `<Repository>.<method>` ← `closure #N in <caller>` ← `completeTaskWithClosure`, pinpointing a leaked async call. (Contrast macOS: read stderr.) Get the stack BEFORE forming a hypothesis.

## Clean-up

Restore prior test and device state as authorized. Preserve existing tests and user work. Account for any temporary files or hooks and report unresolved cleanup, especially after interruption.
