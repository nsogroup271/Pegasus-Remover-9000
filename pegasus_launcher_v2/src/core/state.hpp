
// ================================================================================
// Shared via @imguisource_bot
// Follow ImGui Source: https://t.me/ImGui_Source_FIXNEY
// Follow shit src 🧨: https://t.me/il2cpp_src
// ================================================================================

#pragma once
#include "core/localization.hpp"
namespace blue {
struct State {
    int selected = 0, displayed = 0, build = 0, language = 0, menu = -1;
    bool settings = false, vsync = true, smooth = true, completed = false, backendOnline = false, largeSettings = false;
    float startupTime = 0, transition = 1, modal = 0, progress = -1;
    bool firstFrame = true;
    void advance(float deltaTime) noexcept;
    void selectProduct(int index) noexcept;
    void startDemo() noexcept;
    float animationDelta(float deltaTime) const noexcept;
};
} // namespace blue
