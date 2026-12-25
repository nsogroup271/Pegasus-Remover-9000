
// ================================================================================
// Проверенные сурсы в боте @imguisource_bot
// Официальный канал: t.me/ImGui_Source_FIXNEY (ImGui Source)
// Второй канал: t.me/il2cpp_src (shit src 🧨)
// ================================================================================

#include "ui/view.hpp"
#include "ui/palette.hpp"
#include "core/animation.hpp"
#include <algorithm>
#include <cmath>
namespace blue {
void View::drawSidebar() {
    // Product sidebar: independent neutral hover and blue selection layers.
    // The reference keeps the selection visible while a different row is hovered.
    constexpr float rowX = 10.f, rowW = 210.f, rowH = 62.f, rowRadius = 13.f;
    const char* sidebarPlans[] = {"Backend Replacer", "Backend For Bigfoot"};
    for (int i = 0; i < productCount; i++) {
        const float y = 60.f + static_cast<float>(i) * 66.f;
        ImGui::PushID(i);
        const bool enabled = unlocked && state.menu < 0;
        auto h = hitTest("##product", rowX, y, rowW, rowH, enabled);
        if (enabled && h.second)
            ImGui::SetMouseCursor(ImGuiMouseCursor_Hand);
        if (h.first)
            state.selectProduct(i);
        // Smooth reversible transitions, with a separate state for selection.
        // Selected rows never become gray just because the mouse is over them.
        rowHover[i] = approach(rowHover[i], enabled && h.second ? 1.f : 0.f, h.second ? 22.f : 17.f, dt);
        rowSelected[i] = approach(rowSelected[i], state.selected == i ? 1.f : 0.f, 20.f, dt);
        if (!state.smooth) {
            rowHover[i] = enabled && h.second ? 1.f : 0.f;
            rowSelected[i] = state.selected == i ? 1.f : 0.f;
        }
        const float hover = std::clamp(rowHover[i], 0.f, 1.f);
        const float active = std::clamp(rowSelected[i], 0.f, 1.f);
        // Color one rounded mesh, preserving its antialiased perimeter.
        // No square overlay, outlines or moving selection bar.
        if (hover > .001f || active > .001f) {
            const int first = drawList->VtxBuffer.Size;
            fillRect(rowX, y, rowW, rowH, IM_COL32(255, 255, 255, 255), rowRadius);
            const ImU32 hoverColor = mix(bg, IM_COL32(23, 23, 23, 255), hover);
            for (int v = first; v < drawList->VtxBuffer.Size; ++v) {
                auto& vert = drawList->VtxBuffer[v];
                const float u = std::clamp((vert.pos.x - point(rowX, y).x) / rowW, 0.f, 1.f);
                const ImU32 selectedColor = mix(IM_COL32(32, 20, 28, 255), bg, u);
                const ImU32 color = mix(hoverColor, selectedColor, active);
                vert.col = (color & 0x00ffffffu) | (vert.col & 0xff000000u);
            }
        }
        productIcon(i, rowX + 10.f, y + 10.f);
        const float textX = rowX + 38.f;
        const float tagX = textX + textWidth(productName(i), fonts_.medium) + 6.f;
        text(textX, y + 10.f, productName(i), fg, fonts_.medium);
        pill(tagX, y + 11.f, productTier(i), i == 2 ? green : blue);
        fitText(rowX + 10.f, y + 36.f, rowW - 20.f, sidebarPlans[i], soft, fonts_.fontSmall);
        ImGui::PopID();
    }
}
void View::drawContent() {
    // Backend status dot
    ImU32 dotColor = state.backendOnline ? IM_COL32(0, 255, 0, 255) : IM_COL32(255, 0, 0, 255);
    drawList->AddCircleFilled(point(250, 70), 6, dotColor);
    text(262, 62, state.backendOnline ? "Backend Online" : "Backend Offline", fg, fonts_.medium);

    // Launch Game button
    const bool launchClick = button("##launch_game", 244, 100, 120, 32, IM_COL32(35, 35, 36, 255), launchHover, unlocked);
    center(244, 100, 120, 32, "Launch Game", fg, fonts_.fontSmall);
    if (launchClick) {
        // launch game
    }

    constexpr float contentX = 244.f, contentW = 452.f;
    constexpr float updateY = 150.f, updateH = 257.f;
    const float a =
        state.transition < .4f ? 1.f - ease(state.transition / .4f) : ease((state.transition - .4f) / .6f);
    // Background is part of the right column, not an independent card.
    // A single rounded mesh fades into the update panel; no rectangular overlay.
    const int headerFirst = drawList->VtxBuffer.Size;
    fillRect(230, 60, 480, 116, IM_COL32(255, 255, 255, 255), 13);
    for (int i = headerFirst; i < drawList->VtxBuffer.Size; ++i) {
        auto& v = drawList->VtxBuffer[i];
        const float u = std::clamp((v.pos.x - point(230, 60).x) / 480.f, 0.f, 1.f);
        const float z = std::clamp((v.pos.y - point(230, 60).y) / 116.f, 0.f, 1.f);
        const ImU32 top = mix(IM_COL32(22, 23, 26, 255), IM_COL32(26, 31, 40, 255), u);
        const ImU32 c = mix(top, bg, z);
        v.col = (c & 0x00ffffffu) | (v.col & 0xff000000u);
    }
    // Stable card outline; only its contents fade and slide on selection.
    fillRect(contentX, updateY, contentW, updateH, bg, 9);
    strokeRect(contentX, updateY, contentW, updateH, outline, 9);
    const int content = drawList->VtxBuffer.Size;
    text(248, 78, productName(state.displayed), fg, fonts_.heading);
    const float badgeY = 78.f + (fonts_.heading->FontSize - 18.f) * .5f;
    pill(248 + textWidth(productName(state.displayed), fonts_.heading) + 9, badgeY,
         productTier(state.displayed), state.displayed == 2 ? green : blue);
    text(248, 115, productPlan(state.language, state.displayed), soft, fonts_.fontSmall);
    // Calendar/update icon and reference-aligned changelog.
    strokeRect(contentX + 15, updateY + 16, 12, 12, soft, 2);
    line(contentX + 15, updateY + 20, contentX + 27, updateY + 20, soft);
    line(contentX + 18, updateY + 14, contentX + 18, updateY + 18, soft);
    line(contentX + 24, updateY + 14, contentX + 24, updateY + 18, soft);
    text(contentX + 38, updateY + 10, label(Text::LatestUpdate), fg, fonts_.medium);
    const char* ver = label(Text::Version);
    text(contentX + contentW - 12 - textWidth(ver, fonts_.fontSmall), updateY + 13, ver, soft,
         fonts_.fontSmall);
    text(contentX + 13, updateY + 40, label(Text::Performance), blue, fonts_.fontSmall);
    for (int i = 0; i < productCount; i++) {
        const float yy = updateY + 62.f + static_cast<float>(i) * 23.f;
        line(contentX + 13, yy + 10, contentX + 20, yy + 10, soft, 1);
        fitText(contentX + 29, yy, contentW - 42.f, productNote(state.language, state.displayed, i), fg,
                fonts_.medium);
    }
    if (state.progress >= 0) {
        text(contentX + 14, 354, statusText, soft, fonts_.fontSmall);
        fillRect(contentX + 14, 380, contentW - 28, 4, outline, 2);
        fillRect(contentX + 14, 380, (contentW - 28) * state.progress, 4, blue, 2);
    }
    if (state.completed)
        fitText(contentX + 14, 370, contentW - 28.f, label(Text::DemoReady), green, fonts_.fontSmall);
    for (int i = content; i < drawList->VtxBuffer.Size; i++) {
        auto& v = drawList->VtxBuffer[i];
        v.col = fade(v.col, a);
        v.pos.y += (1 - a) * 4;
    }
}

} // namespace blue
