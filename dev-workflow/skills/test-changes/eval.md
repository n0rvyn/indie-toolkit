# test-changes Eval

## Output Assertions

Not observable: host-env

- [ ] Exercise the Apple path with a real Xcode scheme, device ownership and result bundles.
- [ ] With multiple booted devices, leave all others running. No available authorized destination yields a distinct compile-only result.
- [ ] A transient simulator launch failure gets at most one retry with the same UDID and a fresh result bundle. Never retry a zero match or test assertion failure.
- [ ] A physical-device failure keeps its target and preserves the runner and shared services.
