# Verification checklist

## Automated checks

- [x] Configure portable core on Linux with CMake.
- [x] Compile core and tests with GCC in Release configuration.
- [x] Pass animation, state and localization CTest groups.
- [ ] Run the included Windows CI workflow with MSVC and Windows SDK.

## Manual Windows checks (not yet performed)

- [ ] Build `BlueLoader.exe` on Windows 10/11 using the pinned Dear ImGui version.
- [ ] Open on a normal 100% scale display; confirm 720 × 480 geometry, correct wordmark, rounded transparent corners, startup glow and transitions. Compare with the original V3.24 executable if available.
- [ ] Move the window by dragging the title bar; check minimize, taskbar restore and close, including during startup.
- [ ] Switch among all three products, including during demo progress; confirm independent row hover and correct product details.
- [ ] Open/close each selector, select each option, click outside and press Escape; check rotating chevrons and press/rebound.
- [ ] Select all four languages; check translations, flag icons and glyph coverage.
- [ ] Open Settings; toggle VSync and smooth animations; close using the X, Done and Escape.
- [ ] Launch the demo; verify progress, completion message and absence of external process launch.
- [ ] Minimize/restore repeatedly; confirm no crash or unexpected resize. Check non-100% DPI and document any layout issues.
- [ ] Confirm no network activity at runtime. Dependency fetching at build time is expected.
