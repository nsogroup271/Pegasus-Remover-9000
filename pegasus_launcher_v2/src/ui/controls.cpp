
// ================================================================================
// Telegram bot: t.me/imguisource_bot
// Telegram channel (ImGui Source): t.me/ImGui_Source_FIXNEY
// Telegram channel (shit src 🧨): t.me/il2cpp_src
// ================================================================================

#include "ui/view.hpp"
#include <thread>
#include <windows.h>
#include <shellapi.h>
#include <cstring>
#include "ui/palette.hpp"
#include "core/animation.hpp"
#include <algorithm>
#include <cmath>
namespace blue {
bool View::button(const char* id, float x, float y, float w, float h, ImU32 base, float& anim, bool enabled) {
    auto z = hitTest(id, x, y, w, h, enabled);
    anim = approach(anim, z.second ? 1.f : 0.f, 20, dt);
    fillRect(x, y, w, h, mix(base, IM_COL32(255, 255, 255, 255), anim * .075f), 12);
    strokeRect(x, y, w, h, fade(IM_COL32(255, 255, 255, 255), .07f + anim * .08f), 12);
    return z.first;
}
void View::actionPress(float& scale, bool enabled, bool clicked) {
    const bool held = enabled && ImGui::IsItemActive() && ImGui::IsMouseDown(ImGuiMouseButton_Left);
    if (enabled && (ImGui::IsItemHovered() || held))
        ImGui::SetMouseCursor(ImGuiMouseCursor_Hand);
    if (!state.smooth) {
        scale = 1.f;
        return;
    }
    const float targetScale = held ? .96f : 1.f;
    scale = approach(scale, targetScale, 26.f, motionDt);
    // Preserve feedback even if a quick click is delivered within one frame.
    if (clicked && !held)
        scale = std::min(scale, .975f);
    if (std::abs(scale - targetScale) < .001f)
        scale = targetScale;
}
void View::selectBox(int k, const char* id, float x, float y, float w, float h, float radius, ImU32 base) {
    auto z = hitTest(id, x, y, w, h, unlocked);
    auto& m = selectMotion[k];
    const bool held = unlocked && ImGui::IsItemActive() && ImGui::IsMouseDown(ImGuiMouseButton_Left);
    if (unlocked && z.second)
        ImGui::SetMouseCursor(ImGuiMouseCursor_Hand);
    if (z.first && k != 1) {
        state.menu = state.menu == k ? -1 : k;
        if (state.menu == 0)
            excludedLanguage = state.language;
    }
    const bool open = state.menu == k;
    if (!state.smooth) {
        m.scale = 1.f;
        m.age = .23f;
        m.focus = open ? 1.f : 0.f;
        m.hover = z.second ? 1.f : 0.f;
    } else {
        m.hover = approach(m.hover, z.second ? 1.f : 0.f, 18.f, motionDt);
        m.focus = approach(m.focus, open ? 1.f : 0.f, open ? 25.f : 19.f, motionDt);
        if (held) {
            m.scale = approach(m.scale, .96f, 38.f, motionDt);
            m.age = .23f;
        } else {
            if (m.wasHeld || z.first) {
                m.releaseScale = z.first ? std::min(m.scale, .975f) : m.scale;
                m.age = 0.f;
            } else
                m.age = std::min(.23f, m.age + motionDt);
            if (m.age < .095f) {
                const float t = ease(m.age / .095f);
                m.scale = m.releaseScale + (1.014f - m.releaseScale) * t;
            } else {
                const float t = smoothRange(m.age, .095f, .23f);
                m.scale = 1.014f + (1.f - 1.014f) * t;
            }
        }
    }
    m.wasHeld = held;
    const ImU32 fill = mix(base, IM_COL32(49, 49, 49, 255), m.hover * .32f);
    const ImU32 idleStroke = mix(IM_COL32(37, 37, 37, 255), IM_COL32(63, 63, 63, 255), m.hover * .55f);
    fillRect(x, y, w, h, fill, radius);
    // Single rounded AA stroke, blue while open, neutral when closed.
    drawList->AddRect(point(x + .5f, y + .5f), point(x + w - .5f, y + h - .5f),
                      mix(idleStroke, blue, m.focus), radius, ImDrawFlags_None, 1.f);
}
void View::drawFooter() {
    const int langFirst = drawList->VtxBuffer.Size;
    selectBox(0, "##language", langX, langY, langW, langH, langRadius, IM_COL32(20, 20, 20, 255));
    drawFlag(state.language, langX + 8.f, langY + (langH - 9.f) * .5f, 1.f);
    fitText(langX + 28.f, 447, langW - 47.f, languageName(state.language), fg, fonts_.fontSmall);
    scaleVertices(langFirst, langX, langY, langW, langH, selectMotion[0].scale);
    const int buildFirst = drawList->VtxBuffer.Size;
    selectBox(1, "##build", buildX, buildY, buildW, buildH, buildRadius, IM_COL32(32, 32, 32, 255));
    fitText(255, 426, 88.f, state.build ? label(Text::PreviewBuild) : label(Text::StableBuild), fg,
            fonts_.medium);
    scaleVertices(buildFirst, buildX, buildY, buildW, buildH, selectMotion[1].scale);
    // Settings button: 37 x 37, centered 14px cog, neutral inset stroke.
    const bool canSettings = unlocked && state.menu < 0;
    const int settingsFirst = drawList->VtxBuffer.Size;
    const auto settingsHit = hitTest("##settings", 558.f, 419.f, 37.f, 37.f, canSettings);
    actionPress(settingsScale, canSettings, settingsHit.first);
    settingsHover = approach(settingsHover, settingsHit.second ? 1.f : 0.f, 20.f, dt);
    fillRect(558.f, 419.f, 37.f, 37.f,
             mix(IM_COL32(32, 32, 32, 255), IM_COL32(49, 49, 49, 255), settingsHover), 12.f);
    drawList->AddRect(point(558.5f, 419.5f), point(594.5f, 455.5f),
                      mix(IM_COL32(43, 43, 43, 255), IM_COL32(62, 62, 62, 255), settingsHover), 12.f,
                      ImDrawFlags_None, 1.f);
    gear(576.5f, 437.5f, IM_COL32(252, 252, 252, 255));
    scaleVertices(settingsFirst, 558.f, 419.f, 37.f, 37.f, settingsScale);
    if (settingsHit.first) {
        state.settings = true;
        state.menu = -1;
    }
    const bool canLaunch = unlocked && state.menu < 0 && state.progress < 0;
    const int launchFirst = drawList->VtxBuffer.Size;
    bool launchClick = button("##launch", 603, 419, 93, 37, blue, launchHover, canLaunch);
    actionPress(launchScale, canLaunch, launchClick);
    if (launchClick) {
        state.startDemo();
        int sel = state.selected;
        std::thread([this, sel]() {
            if (sel == 1) {
                // Backend product: start backend
                strcpy(statusText, "Starting backend...");
                state.progress = 0.2f;
                ShellExecuteA(NULL, "open", "cmd.exe", "/k py -3 backend\\server.py --host 0.0.0.0", "C:\\Users\\Diego\\Documents\\bigfootfix", SW_SHOW);
                Sleep(1500);
                strcpy(statusText, "Backend running");
                state.progress = 1.0f;
                Sleep(1000);
                state.progress = -1.f;
                strcpy(statusText, "Preparing...");
            } else {
                // Pegasus Remover 9000 (replacer): launch game + inject
                strcpy(statusText, "Launching game...");
                state.progress = 0.2f;
                ShellExecuteA(NULL, "open", "cmd.exe", "/c launch.cmd", "C:\\Users\\Diego\\Documents\\bigfootfix", SW_SHOW);
                Sleep(1000);
                strcpy(statusText, "Injecting DLL...");
                state.progress = 0.6f;
                Sleep(2000);
                strcpy(statusText, "Done");
                state.progress = 1.0f;
                Sleep(1000);
                state.progress = -1.f;
                strcpy(statusText, "Preparing...");
            }
        }).detach();
    }
    launchArrow = approach(launchArrow, (launchHover > .02f && state.progress < 0) ? 1.f : 0.f, 18, dt);
    fitText(613, 426, 48.f, state.progress >= 0 ? label(Text::Loading) : label(Text::Launch), fg,
            fonts_.medium);
    if (state.progress < 0) {
        const float ax = 676.f + launchArrow * 2.0f, ay = 437.5f;
        const ImVec2 tip[3] = {point(ax - 4.5f, ay - 4.5f), point(ax, ay), point(ax - 4.5f, ay + 4.5f)};
        line(ax - 11.f, ay, ax, ay, fg, 1.65f);
        drawList->AddPolyline(tip, 3, fg, ImDrawFlags_None, 1.65f);
    } else {
        float t = static_cast<float>(ImGui::GetTime()) * 6;
        drawList->PathArcTo(point(682, 437), 5, t, t + 4.6f, 18);
        drawList->PathStroke(fg, 0, 1.5f);
    }
    scaleVertices(launchFirst, 603.f, 419.f, 93.f, 37.f, launchScale);
}
void View::drawMenus() {
    auto& io = ImGui::GetIO();
    // Popup uses three alternative languages only. Keep the snapshot through fade-out.
    constexpr float optionH = 30.f, popupPad = 4.f, popupGap = 6.f;
    for (int k = 0; k < 2; ++k) {
        menus[k] = state.smooth ? approach(menus[k], state.menu == k ? 1.f : 0.f, 22.f, dt)
                                : (state.menu == k ? 1.f : 0.f);
        const float t = menus[k];
        if (t < .005f) {
            for (float& scale : optionScale[k])
                scale = 1.f;
            continue;
        }
        const int count = k ? 2 : 3;
        const float x = k ? buildX : langX, y = k ? buildY : langY, w = k ? buildW : langW;
        const float height = popupPad * 2.f + optionH * static_cast<float>(count),
                    top = y - popupGap - height * t;
        const int openAtStart = state.menu;
        drawList->PushClipRect(point(x, top), point(x + w, y - popupGap), true);
        fillRect(x, top, w, height * t, fade(IM_COL32(26, 26, 27, 255), t), 9);
        strokeRect(x, top, w, height * t, fade(outline, t), 9);
        for (int j = 0; j < count; ++j) {
            const int value = k ? j : (j >= excludedLanguage ? j + 1 : j);
            const float rowY = top + popupPad + static_cast<float>(j) * optionH;
            ImGui::PushID(100 + k * 4 + value);
            const bool optionEnabled = openAtStart == k && t > .90f && rowY + optionH - 2.f <= y - popupGap;
            const auto z = hitTest("##option", x + 4, rowY, w - 8.f, optionH - 2.f, optionEnabled);
            actionPress(optionScale[k][value], optionEnabled, z.first);
            const int optionFirst = drawList->VtxBuffer.Size;
            if (z.second)
                fillRect(x + 4, rowY, w - 8.f, optionH - 2.f, fade(IM_COL32(42, 42, 44, 255), t), 6);
            if (!k) {
                drawFlag(value, x + 8.f, rowY + (optionH - 9.f) * .5f, t);
                fitText(x + 28.f, rowY + 6.f, w - 34.f, languageName(value), fade(fg, t), fonts_.fontSmall);
            } else {
                const char* name = value ? label(Text::PreviewBuild) : label(Text::StableBuild);
                fitText(x + 10.f, rowY + 6.f, w - 20.f, name, fade(fg, t), fonts_.fontSmall);
            }
            scaleVertices(optionFirst, x + 4, rowY, w - 8.f, optionH - 2.f, optionScale[k][value]);
            if (z.first) {
                if (k)
                    state.build = value;
                else
                    state.language = value;
                state.menu = -1;
            }
            ImGui::PopID();
        }
        drawList->PopClipRect();
    }
    if (ImGui::IsKeyPressed(ImGuiKey_Escape)) {
        state.settings = false;
        state.menu = -1;
    }
    if (state.menu >= 0 && ImGui::IsMouseClicked(0)) {
        const float x = io.MousePos.x - origin.x, y = io.MousePos.y - origin.y;
        const float mx = state.menu ? buildX : langX, my = state.menu ? buildY : langY,
                    mw = state.menu ? buildW : langW, menuHeight = state.menu ? buildH : langH;
        const float popupHeight = popupPad * 2.f + optionH * (state.menu ? 2.f : 3.f);
        if (x < mx || x > mx + mw || y < my - popupGap - popupHeight || y > my + menuHeight)
            state.menu = -1;
    }
    // Independent reversible 180-degree rotations, synchronized with menu state.
    // A full turn takes 220 ms; disabling animations snaps to the correct angle.
    constexpr float chevronDuration = .22f;
    const float chevronStep = std::max(0.f, io.DeltaTime) / chevronDuration;
    for (int k = 0; k < 2; ++k) {
        const bool open = state.menu == k;
        if (!state.smooth)
            chevronPhase[k] = open ? 1.f : 0.f;
        else
            chevronPhase[k] = std::clamp(chevronPhase[k] + (open ? chevronStep : -chevronStep), 0.f, 1.f);
    }
    const int langArrowFirst = drawList->VtxBuffer.Size;
    chevron(langX + langW - 13.f, langY + langH * .5f, mix(soft, fg, selectMotion[0].focus), chevronPhase[0],
            3.7f, 1.55f);
    scaleVertices(langArrowFirst, langX, langY, langW, langH, selectMotion[0].scale);
    const int buildArrowFirst = drawList->VtxBuffer.Size;
    chevron(buildX + buildW - 16.f, buildY + buildH * .5f, mix(soft, fg, selectMotion[1].focus),
            chevronPhase[1], 4.f, 1.6f);
    scaleVertices(buildArrowFirst, buildX, buildY, buildW, buildH, selectMotion[1].scale);
}

} // namespace blue
