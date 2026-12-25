# Architecture

## Boundaries

`blueloader_core` is a C++17 static library with no Windows or ImGui dependency. `State` owns product selection, startup time, transitions, demo progress, language, settings and preferences. The localization table has one entry per `Text` value and a fallback to English for invalid indices.

`View` owns the interface state and independent control motion values. During each frame, it advances `State`, establishes the draw list and draws the splash/chrome, sidebar, content, footer, menus and dialog in that order. The draw list is valid only within `View::draw()`. UI modules share drawing helpers and the palette. `WindowAction` communicates minimize/close without calling Win32 from the UI. Opacity and VSync are read by the application loop.

`Window` owns native class registration and window lifetime. It records resize messages, handles custom hit testing and retains native system transitions. `Renderer` owns the DirectX 11 device, swap chain, render target and DirectComposition visual using WRL `ComPtr`. It returns HRESULTs to the application and frees resources on early exits. `ImGuiSession` owns the ImGui context and backend shutdown. Fonts are loaded from Windows, and the glyph range data is retained until the context is destroyed.

## Extending

- Add a label to `Text` and its four translations in `localization.cpp`. The glyph atlas derives its localized character list from these strings.
- Change visual colors in `ui/palette.hpp` and the ImGui theme in `ui/theme.cpp`.
- Update product records and the corresponding `productCount`, initial row state and icon layout together; the existing UI is deliberately fixed to three products.
- Add state behavior in `core/state.cpp` and cover it in `tests/core_tests.cpp`.
- Keep platform-specific operations outside `core/` and `ui/` except for the dedicated system font loader.

The current interface uses absolute reference coordinates. Responsive layout, persistent preferences, richer accessibility, real launching and device-loss recovery are out of scope for this refactor.
