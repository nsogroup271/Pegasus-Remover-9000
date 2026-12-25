
// ================================================================================
// Источник: @imguisource_bot | ImGui Source: @ImGui_Source_FIXNEY | shit src 🧨: @il2cpp_src
// ================================================================================

#pragma once
#include <array>
#include <cstddef>
namespace blue {
inline constexpr int languageCount = 4;
inline constexpr int productCount = 2;
inline constexpr int noteCount = 3;
enum class Text {
    Starting,
    Welcome,
    PreparingSession,
    Greeting,
    LocalUser,
    Lifetime,
    FreeVersion,
    LatestUpdate,
    Version,
    Performance,
    PreparingDemo,
    DemoReady,
    PreviewBuild,
    StableBuild,
    Loading,
    Launch,
    Settings,
    Personalize,
    VerticalSync,
    SmoothAnimations,
    VsyncHint,
    AnimationsHint,
    Done,
    Count
};
const char* translate(int language, Text key) noexcept;
const char* languageName(int language) noexcept;
const char* productName(int product) noexcept;
const char* productTier(int product) noexcept;
const char* productPlan(int language, int product) noexcept;
const char* productNote(int language, int product, int note) noexcept;
// Enumerate every localized string for the font atlas, without duplicate glyph lists.
void forEachLocalizedString(void (*visit)(const char*, void*), void* userData);
} // namespace blue
