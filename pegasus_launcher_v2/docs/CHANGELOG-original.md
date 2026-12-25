# BlueLoader V3 — Reference layout

Native C++17 desktop launcher demonstration, using Dear ImGui v1.91.9b, DirectX 11 and Win32.

## Build
Install Visual Studio 2022 with Desktop development with C++, Windows SDK, CMake 3.21+ and Git. Run `build.bat`, or:

```powershell
cmake -S . -B build -G "Visual Studio 17 2022" -A x64
cmake --build build --config Release
```

Output: `build/Release/BlueLoader.exe`. First configure needs internet to fetch Dear ImGui.

## V3 changes
- Fixed 720 x 480 reference proportions, centered borderless window, 15px corner radius.
- Title bar, product rows, compact badges, update panel, and bottom controls redrawn to match reference geometry.
- Larger Segoe UI regular and semibold typography; separate small and wordmark fonts. Fonts loaded from the local Windows installation.
- Vector icons for controls and products; no external icon fonts.
- Animated hover, product transitions, dropdowns, modal, toggles and progress. Animation timing uses frame delta time.
- English / Portuguese interface labels, VSync and animation preferences, build selection.

## Scope and verification
The names, logo, abstract banner art and update text are illustrative. Launch only simulates a local demo; no external application is started. Build selection is a UI state, not a download or updater. Settings are not persisted. The Windows executable has not been compiled or visually validated in this Linux environment. The source is designed for the reference's fixed 720x480 client size; no automatic DPI/layout scaling is included.


## V3.1 - MSVC / Windows SDK fix

- Renamed the font variable `small` to `fontSmall` to avoid the Windows RPC header macro.
- Renamed shadowing parameters and made integer-to-float conversions explicit.
- Replaced `_wfopen` with `_wfopen_s` (MSVC).
- Preserved layout, animations, CMake configuration and executable name.
- Source reviewed; native Windows build has not been tested in this environment.

## V3.4 - Smooth window corners

Replaces the binary Win32 window region with a DirectComposition rounded clip (15 px radius, soft border mode). DX11 uses a premultiplied BGRA composition swap chain. Requires a Windows desktop compositor and a current Windows SDK (Windows 10/11 recommended). Transparent corner hit testing is adjusted; no changes to loader layout or animation logic. Windows runtime validation is still required.


## V3.5 — Unified product header

- Replaced the split panel and diagonal artwork with a single rounded gradient mesh.
- Preserved antialiased vertex alpha, existing content transitions, dimensions, and DirectComposition window corners.
- Native Windows build and visual verification are still required.

## V3.6 — Animated startup

- Native compositor fade-in (0.44 s) over the desktop; rounded corners remain unchanged.
- Full-window welcome screen with an animated procedural blue radial glow, two sequential status messages and persistent wordmark/window controls.
- Status crossfade near 2.04 s; main UI crossfade from 3.40 to 3.78 s. Product interactions remain disabled until startup finishes.
- Timings estimated from the supplied video; the startup status is local and does not contact any server. No UAC request, artificial pre-launch wait, or networking added.
- Source review only; not compiled or run on Windows.


## V3.9 - Rotating dropdown chevrons

- Both dropdown chevrons rotate 180 degrees in 220 ms using DeltaTime and smoothstep, and reverse on close (including selection, Escape and outside click).
- Preserves V3.8 footer styling and restores V3.6 startup, unified header and DirectComposition corners that were absent from V3.7/V3.8.
- Honors the Smooth animations preference. Native Windows validation is still required.


## V3.10 - Language selector rounding

- Language selector radius scales proportionally to the build selector (13 px at 37 px height, approximately 9.49 px at 27 px height). All other behavior remains unchanged. Native Windows validation pending.


## V3.11 - Clean selector corners

- Both dropdowns now shade a single rounded mesh, preserving ImGui antialiasing alpha and eliminating the rectangular gradient overlay. Existing dimensions, hover colors, borders, chevron animations and startup are preserved. Native Windows validation pending.


## V3.13 — Startup visual fidelity

- Dedicated startup title font (36 px atlas size, previously 29), status and startup label (19 px, previously 16). Main UI fonts unchanged.
- Welcome title and status repositioned to match the supplied side-by-side screenshots.
- Broader, brighter blue top glow; startup timing, status crossfade, compositor fade and main UI preserved.
- Local demo status retained; no server connection. Native Windows build and visual verification pending.

## V3.14 — Selector press/rebound and active outline

- Based on V3.13 and the supplied 120 FPS recording. Both selectors compress toward 96% while pressed, rebound briefly to 101.4%, then return to 100% within 230 ms of release. The complete visual geometry (including flag, label, outline and rotating chevron) scales about the control center; hit areas remain fixed.
- The one-pixel antialiased outline interpolates to the existing blue accent while the popup is open and returns to its neutral state on close, including outside click, selection and Escape. The existing 220 ms chevron rotation is preserved.
- No animated rectangular overlays, no extra dependencies. Smooth animations disabled snaps the new effects to their static states. All other layout, startup, and composition code retained.
- Timings and amplitudes are approximations of the supplied video. Source review and archive validation only; Windows build/runtime validation pending.


## V3.16 — Language dropdown and localization

- Based on V3.14 (the original press/hold/rebound behavior, as requested).
- Four languages: English, PT-BR, Русский and 中文 (Simplified Chinese). The current language is excluded from the popup; the other three options show vector flags. Closed selector shows the selected flag and name.
- Localizes UI labels, subscription descriptions, changelogs, settings and startup strings. Product names and tier badges are unchanged. Language selection is session-local, as before.
- Cyrillic glyphs are included in the existing Windows Segoe UI fonts. Chinese glyphs are merged from installed Microsoft YaHei or SimSun fonts, limited to the translated strings. If Chinese glyphs appear as boxes, install the optional Simplified Chinese supplemental fonts in Windows Settings > System > Optional features (location varies by Windows version), then restart the loader. No font files are distributed.
- Menu, arrow and press animations retained. Three rows fit the animated popup; outside-click bounds follow the actual popup size.
- Archive and source checks only; Windows compilation and rendering not validated.


## V3.17 — Title-bar microinteractions

- Based on V3.16. Both minimize and close show the same neutral 24 px rounded hover tile, with continuous opacity and scale interpolation. No red close hover.
- Icons compress while the left mouse button is held; fixed hit areas, hand cursor, and smooth return on release. The existing smooth-animation preference is respected.
- Native minimize/restore and close actions retained; desktop transition depends on Windows/DWM. No custom desktop transition added.
- Startup, DirectComposition corners, localization, and dropdown animations unchanged. Source and archive reviewed; Windows build/runtime not tested.


## V3.18 — Close icon refinement

- Based directly on V3.17. The title-bar close icon uses a single symmetric, antialiased concave silhouette, eliminating overlapping stroke coverage at the intersection. The icon retains the existing hover and held-scale animation.
- Minimize icon, hit boxes, window actions and all other UI unchanged. Windows compilation and rendering not tested.


## V3.19 — Center-out title-bar hover

- Based directly on V3.18. Minimize and close hover tiles expand from the center of their respective icons to 24 × 24 px over 180 ms, then contract over 150 ms. Smoothstep geometry and a short opacity ramp preserve rounded antialiased edges. The timeline reverses from its current value on rapid mouse re-entry.
- Existing icon silhouette, held compression, native window actions, fixed hit areas and smooth-animation preference remain unchanged. No other UI changes. Timings are design estimates; Windows build/render validation pending.

### V3.20 — Sidebar
- Product rows use independent neutral hover and selected blue gradient animations.
- Reference-inspired 210 x 62 px rows, rounded antialiased backgrounds, hand cursor and compact localized subscription labels.
- Existing startup, window controls, dropdowns and product-content transitions are retained.


### V3.21 — Settings icon
- Replaced the spoked circle with a continuous antialiased eight-tooth outlined cog, approximately 14 px across, with a centered inner ring.
- Preserved the 37 x 37 px hit area, 12 px corner radius, hover interpolation and settings modal behavior; refined the neutral fill and inset border against the supplied screenshot.
- No other interface changes. Source and ZIP checks only; Windows runtime not tested.


### V3.22 (corrected base) - Settings and Launch press feedback
- Based directly on the V3.21 archive. Both action buttons scale to 96% while held and smoothly return to 100% after release, with fixed hit boxes and independent motion state. The whole draw geometry scales together, preserving the original cog and Launch arrow.
- Respects the smooth animations preference. Existing actions, translations, startup, sidebar, composition and dropdowns are retained.
- Source diff and ZIP integrity checked; Windows compilation and rendering not tested.

### V3.23 — Global click feedback and native window transitions
- Based on V3.22_fix (the corrected V3.21 lineage). Existing selectors keep their press/rebound and stroke. Popup options, settings switches, modal close and Done now use the same held 96% scale as Settings and Launch; their hit boxes remain fixed. Sidebar and title-bar button motion are unchanged.
- Retains native caption, system menu, minimize and frame styles while WM_NCCALCSIZE keeps the custom client-area chrome. Uses SC_MINIMIZE and enables DWM transitions; restores via the native taskbar. DirectComposition rounded corners and startup remain intact. Avoids resizing the swap chain when restored at the same size.
- Native transitions depend on Windows animation settings and compositor support; no system preferences are modified. Windows build/runtime validation remains pending.

### V3.24 — Settings dialog close control
- Based directly on V3.23. The settings dialog X now reuses the title-bar vector silhouette and reversible center-out gray hover animation (180 ms in, 150 ms out), with a neutral tile tuned for the dialog background. Its independent state resets when the dialog closes.
- Fixed 30 x 30 px hit box, centered glyph, 96% held compression, hand cursor and smooth-animation preference respected. Closing the dialog still does not close the application.
- Native Win32 transition configuration and all other controls retained. Archive and source diff verified; Windows build and rendering not tested.
