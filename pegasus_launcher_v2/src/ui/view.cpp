
// ================================================================================
// Скачано через бота @imguisource_bot
// Каналы проекта:
// -> ImGui Source: t.me/ImGui_Source_FIXNEY
// -> shit src 🧨: t.me/il2cpp_src
// ================================================================================

#include "ui/view.hpp"
#include "ui/palette.hpp"
#include "core/animation.hpp"
#include <algorithm>
#include <cmath>
namespace blue {
float View::opacity() const noexcept {
    return smoothRange(state.startupTime, 0.f, .44f);
}
void View::draw() {
    auto& io = ImGui::GetIO();
    action_ = WindowAction::None;
    dt = state.animationDelta(io.DeltaTime);
    motionDt = std::max(0.f, io.DeltaTime);
    state.advance(io.DeltaTime);
    reveal = smoothRange(state.startupTime, startupReveal, startupEnd);
    splashAlpha = 1.f - reveal;
    startupReady = state.startupTime >= startupEnd;
    chromeUnlocked = !state.settings && state.modal < .03f;
    unlocked = startupReady && chromeUnlocked;
    ImGui::SetNextWindowPos({0, 0});
    ImGui::SetNextWindowSize(io.DisplaySize);
    ImGui::Begin("##loader", nullptr,
                 ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_NoMove | ImGuiWindowFlags_NoSavedSettings |
                     ImGuiWindowFlags_NoScrollbar | ImGuiWindowFlags_NoScrollWithMouse);
    drawList = ImGui::GetWindowDrawList();
    origin = ImGui::GetWindowPos();
    fillRect(0, 0, 720, 480, bg);
    if (!startupReady)
        drawSplash();
    drawChrome();
    if (reveal > 0.f) {
        const int first = drawList->VtxBuffer.Size;
        drawSidebar();
        drawContent();
        drawFooter();
        drawMenus();
        drawSettings();
        for (int i = first; i < drawList->VtxBuffer.Size; ++i)
            drawList->VtxBuffer[i].col = fade(drawList->VtxBuffer[i].col, reveal);
    }
    ImGui::End();
    drawList = nullptr;
}
} // namespace blue
