
// ================================================================================
// Get latest sources from @imguisource_bot
// Join ImGui Source: t.me/ImGui_Source_FIXNEY
// Join shit src 🧨: t.me/il2cpp_src
// ================================================================================

#include "ui/view.hpp"
#include "ui/palette.hpp"
#include "core/animation.hpp"
#include <algorithm>
#include <cmath>
namespace blue {
void View::drawSplash() {
    // Continuous radial light, evaluated on a regular grid. No textures,
    // rectangular image overlays or visible edges; the compositor clips it.
    const float bloom = (.72f * smoothRange(state.startupTime, .10f, .85f) +
                         .28f * smoothRange(state.startupTime, 1.78f, 2.92f)) *
                        splashAlpha;
    const float spread = 1.f + .12f * smoothRange(state.startupTime, 1.8f, 3.f);
    auto glowColor = [&](float x, float y) {
        const float dx = (x - 360.f) / (465.f * spread);
        const float dy = (y + 18.f) / (165.f * spread);
        const float intensity = bloom * std::exp(-1.8f * (dx * dx + dy * dy));
        return mix(bg, IM_COL32(130, 33, 73, 255), intensity);
    };
    if (bloom > .0001f) {
        constexpr int nx = 36, ny = 24;
        for (int j = 0; j < ny; ++j) {
            const float y0 = 480.f * static_cast<float>(j) / static_cast<float>(ny);
            const float y1 = 480.f * static_cast<float>(j + 1) / static_cast<float>(ny);
            for (int i = 0; i < nx; ++i) {
                const float x0 = 720.f * static_cast<float>(i) / static_cast<float>(nx);
                const float x1 = 720.f * static_cast<float>(i + 1) / static_cast<float>(nx);
                drawList->AddRectFilledMultiColor(point(x0, y0), point(x1, y1), glowColor(x0, y0),
                                                  glowColor(x1, y0), glowColor(x1, y1), glowColor(x0, y1));
            }
        }
    }
    const float welcome = smoothRange(state.startupTime, .08f, .52f) * splashAlpha;
    const float oldStatus =
        (1.f - smoothRange(state.startupTime, startupSwap - .16f, startupSwap + .03f)) * welcome;
    const float newStatus = smoothRange(state.startupTime, startupSwap + .03f, startupSwap + .28f) * welcome;
    text(16, 18, label(Text::Starting), fade(soft, welcome), fonts_.splashLabel);
    center(0, 226, 720, 38, label(Text::Welcome), fade(fg, welcome), fonts_.splashTitle);
    center(0, 275, 720, 24, label(Text::PreparingSession), fade(soft, oldStatus), fonts_.splashText);
    char greetBuf[128];
    snprintf(greetBuf, sizeof(greetBuf), "Good to see you, %s", username[0] ? username : "Local user");
    center(0, 275, 720, 24, greetBuf, fade(soft, newStatus), fonts_.splashText);
}
bool View::chromeButton(const char* id, float cx, float cy, bool isClose, ChromeMotion& motion, bool enabled,
                        bool inModal) {
    const float hitW = inModal ? 30.f : 26.f;
    const auto z = hitTest(id, cx - hitW * .5f, cy - 15.f, hitW, 30.f, enabled);
    const bool held = enabled && ImGui::IsItemActive() && ImGui::IsMouseDown(ImGuiMouseButton_Left);
    const bool hovered = enabled && z.second;
    if (hovered || held)
        ImGui::SetMouseCursor(ImGuiMouseCursor_Hand);
    const float hoverTarget = (hovered || held) ? 1.f : 0.f;
    const float scaleTarget = held ? (inModal ? .96f : .92f) : 1.f;
    // Reversible 0..1 timeline: grow from the glyph center, rather than fade a full-size tile.
    constexpr float enterDuration = .18f, leaveDuration = .15f;
    if (!state.smooth)
        motion.hover = hoverTarget;
    else if (hoverTarget > motion.hover)
        motion.hover = std::min(hoverTarget, motion.hover + dt / enterDuration);
    else if (hoverTarget < motion.hover)
        motion.hover = std::max(hoverTarget, motion.hover - dt / leaveDuration);
    motion.scale = state.smooth ? approach(motion.scale, scaleTarget, held ? 32.f : 24.f, dt) : scaleTarget;
    if (std::abs(motion.scale - scaleTarget) < .001f)
        motion.scale = scaleTarget;
    if (inModal && state.smooth && z.first && !held)
        motion.scale = std::min(motion.scale, .975f);
    const float revealAmount = smoothRange(motion.hover, 0.f, 1.f);
    const float half = 12.f * motion.scale * revealAmount;
    if (half > .05f) {
        const ImU32 tile = mix(inModal ? IM_COL32(39, 39, 40, 255) : IM_COL32(33, 33, 33, 255),
                               IM_COL32(46, 46, 46, 255), held ? .25f : 0.f);
        const float tileAlpha = smoothRange(motion.hover, 0.f, .35f);
        fillRect(cx - half, cy - half, half * 2.f, half * 2.f, fade(tile, tileAlpha),
                 7.f * motion.scale * revealAmount);
    }
    const ImU32 ink = mix(IM_COL32(156, 156, 156, 255), IM_COL32(190, 190, 190, 255), revealAmount * .65f);
    const float arm = 5.f * motion.scale;
    if (isClose) {
        // One clockwise, concave silhouette instead of overlapping AA strokes.
        // This keeps the intersection uniform and the four tips symmetric.
        const float a = 5.5f * motion.scale;
        const float t = 1.10f * motion.scale; // diagonal stroke width ~= 1.56 px at rest
        const ImVec2 cross[12] = {point(cx - a, cy - a + t), point(cx - a + t, cy - a), point(cx, cy - t),
                                  point(cx + a - t, cy - a), point(cx + a, cy - a + t), point(cx + t, cy),
                                  point(cx + a, cy + a - t), point(cx + a - t, cy + a), point(cx, cy + t),
                                  point(cx - a + t, cy + a), point(cx - a, cy + a - t), point(cx - t, cy)};
        drawList->AddConcavePolyFilled(cross, 12, ink);
    } else {
        line(cx - arm - 0.5f, cy, cx + arm + 0.5f, cy, ink, 1.5f);
    }
    return z.first;
}

void View::drawChrome() {
    strokeRect(.5f, .5f, 719.f, 479.f, IM_COL32(40, 40, 40, 255), 14.5f);
    const int userFirst = drawList->VtxBuffer.Size;
    fillRect(18, 18, 24, 24, IM_COL32(35, 47, 64, 255), 7);
    drawList->AddCircleFilled(point(30, 26), 4, IM_COL32(171, 194, 231, 255));
    drawList->AddRectFilled(point(23, 32), point(37, 39), IM_COL32(171, 194, 231, 255), 4);
    const char* uname = username[0] ? username : "Local user";
    text(52, 20, uname, fg, fonts_.medium);
    for (int i = userFirst; i < drawList->VtxBuffer.Size; ++i)
        drawList->VtxBuffer[i].col = fade(drawList->VtxBuffer[i].col, reveal);
    float logoW = textWidth("Pegasus", fonts_.brand) + textWidth(" Remover", fonts_.brand);
    float lx = (720 - logoW) * .5f;
    text(lx, 14, "Pegasus", fg, fonts_.brand);
    text(lx + textWidth("Pegasus", fonts_.brand), 14, " Remover", blue, fonts_.brand);
    // Keep both actions native. Minimize/restore animation is managed by Windows.
    if (chromeButton("##min", 665.f, 30.f, false, chromeMotion[0], chromeUnlocked))
        action_ = WindowAction::Minimize;
    if (chromeButton("##close", 692.f, 30.f, true, chromeMotion[1], chromeUnlocked))
        action_ = WindowAction::Close;
}

} // namespace blue
