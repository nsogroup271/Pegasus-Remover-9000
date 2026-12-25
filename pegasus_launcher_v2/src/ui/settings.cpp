
// ================================================================================
// t.me/imguisource_bot | t.me/ImGui_Source_FIXNEY (ImGui Source) | t.me/il2cpp_src (shit src 🧨)
// ================================================================================

#include "ui/view.hpp"
#include <cstdio>
#include <cstring>
#include <windows.h>
#include <shellapi.h>
#include "ui/palette.hpp"
#include "core/animation.hpp"
#include <algorithm>
#include <cmath>
namespace blue {
void View::drawSettings() {
    state.modal = approach(state.modal, state.settings ? 1.f : 0.f, 20, dt);
    if (state.modal > .005f) {
        fillRect(0, 0, 720, 480, fade(IM_COL32(0, 0, 0, 180), state.modal));
        float x = 135, y = 80 + (1 - state.modal) * 10, w = 450, h = 380;
        int v0 = drawList->VtxBuffer.Size;
        fillRect(x, y, w, h, IM_COL32(23, 23, 24, 255), 13);
        strokeRect(x, y, w, h, outline, 13);
        text(x + 19, y + 17, label(Text::Settings), fg, fonts_.heading);
        text(x + 19, y + 53, label(Text::Personalize), soft, fonts_.fontSmall);
        // Center the X on its original hit box and use the title-bar hover animation.
        if (chromeButton("##modalX", x + w - 28.f, y + 28.f, true, modalCloseMotion, state.settings, true))
            state.settings = false;
        bool* vals[] = {&state.vsync, &state.smooth};
        const char* labels[] = {label(Text::VerticalSync), label(Text::SmoothAnimations)};
        const char* hints[] = {label(Text::VsyncHint), label(Text::AnimationsHint)};
        for (int i = 0; i < 2; i++) {
            float yy = y + 88.f + static_cast<float>(i) * 58.f;
            ImGui::PushID(300 + i);
            auto z = hitTest("##toggle", x + 14, yy, w - 28, 52, state.settings);
            actionPress(toggleScale[i], state.settings, z.first);
            const int toggleFirst = drawList->VtxBuffer.Size;
            if (z.first)
                *vals[i] = !*vals[i];
            if (z.second)
                fillRect(x + 12, yy, w - 24, 52, IM_COL32(30, 30, 31, 255), 7);
            toggle[i] = approach(toggle[i], *vals[i] ? 1.f : 0.f, 20, dt);
            fitText(x + 20, yy + 4, w - 90.f, labels[i], fg, fonts_.regular);
            fitText(x + 20, yy + 26, w - 90.f, hints[i], soft, fonts_.fontSmall);
            float tx = x + w - 59;
            fillRect(tx, yy + 13, 38, 22, mix(IM_COL32(50, 50, 52, 255), blue, toggle[i]), 11);
            drawList->AddCircleFilled(point(tx + 11 + 16 * toggle[i], yy + 24), 8, fg);
            scaleVertices(toggleFirst, x + 14, yy, w - 28, 52, toggleScale[i]);
            ImGui::PopID();
        }
        const int doneFirst = drawList->VtxBuffer.Size;
        const bool doneClick = button("##done", x + w - 99, y + h - 43, 80, 29, IM_COL32(35, 35, 36, 255),
                                      doneHover, state.settings);
        actionPress(doneScale, state.settings, doneClick);
        center(x + w - 99, y + h - 43, 80, 29, label(Text::Done), fg, fonts_.fontSmall);
        scaleVertices(doneFirst, x + w - 99, y + h - 43, 80, 29, doneScale);
        // Backend URL input
        text(x + 19, y + 205, "Backend URL:", fg, fonts_.fontSmall);
        ImGui::SetCursorScreenPos(point(x + 19, y + 223));
        ImGui::PushItemWidth(w - 38);
        ImGui::InputText("##backendurl", backendUrl, IM_ARRAYSIZE(backendUrl));
        ImGui::PopItemWidth();
        text(x + 19, y + 250, "Username:", fg, fonts_.fontSmall);
        ImGui::SetCursorScreenPos(point(x + 19, y + 268));
        ImGui::PushItemWidth(w - 38);
        ImGui::InputText("##username", username, IM_ARRAYSIZE(username));
        ImGui::PopItemWidth();
        // Save Backend URL button
        const bool saveClick = button("##save", x + 19, y + h - 43, 100, 26, IM_COL32(35, 35, 36, 255), settingsHover, state.settings);
        center(x + 19, y + h - 43, 100, 26, "Save URL", fg, fonts_.fontSmall);
        if (saveClick) {
            FILE* f = fopen("C:\\Users\\Diego\\Documents\\bigfootfix\\bigfoot_backend.ini", "w");
            if (f) { fprintf(f, "[backend]\nserver=%s\nusername=%s\n", backendUrl, username); fclose(f); }
            // Update steam emu config account_name
            FILE* f2 = fopen("C:\\Users\\Diego\\Documents\\bigfootfix\\guest_env\\appdata\\GSE Saves\\settings\\configs.user.ini", "r");
            char buf[4096] = {0};
            if (f2) { fread(buf, 1, sizeof(buf)-1, f2); fclose(f2); }
            // replace account_name line
            char out[4096] = {0};
            char* line = strtok(buf, "\n");
            int pos = 0;
            while (line) {
                if (strncmp(line, "account_name=", 13) == 0) {
                    pos += sprintf(out + pos, "account_name=%s\n", username);
                } else {
                    pos += sprintf(out + pos, "%s\n", line);
                }
                line = strtok(NULL, "\n");
            }
            FILE* f3 = fopen("C:\\Users\\Diego\\Documents\\bigfootfix\\guest_env\\appdata\\GSE Saves\\settings\\configs.user.ini", "w");
            if (f3) { fwrite(out, 1, pos, f3); fclose(f3); }
            char host[256];
            strcpy(host, backendUrl);
            char* p2 = strstr(host, "://");
            if (p2) { memmove(host, p2+3, strlen(p2+3)+1); }
            char* colon = strchr(host, ':');
            if (colon) *colon = 0;
            char* slash = strchr(host, '/');
            if (slash) *slash = 0;
        }

        if (doneClick)
            state.settings = false;
        for (int i = v0; i < drawList->VtxBuffer.Size; i++)
            drawList->VtxBuffer[i].col = fade(drawList->VtxBuffer[i].col, state.modal);
    }
    if (state.modal <= .005f) {
        modalCloseMotion = ChromeMotion{};
        doneScale = 1.f;
        toggleScale[0] = toggleScale[1] = 1.f;
    }
}

} // namespace blue
