
// ================================================================================
// Bot: @imguisource_bot
// Channel #1: @ImGui_Source_FIXNEY | ImGui Source
// Channel #2: @il2cpp_src | shit src 🧨
// ================================================================================

#pragma once
#include "core/state.hpp"
#include "ui/fonts.hpp"
#include <utility>
#include <cstdio>
#include <cstring>
namespace blue {
enum class WindowAction { None, Minimize, Close };
class View {
  public:
    explicit View(const Fonts& fonts) : fonts_(fonts) {
    FILE* f = fopen("C:\\Users\\Diego\\Documents\\bigfootfix\\bigfoot_backend.ini", "r");
    if (f) {
        char line[512];
        while (fgets(line, sizeof(line), f)) {
            if (strncmp(line, "server=", 7) == 0) {
                char* nl = strchr(line, '\n'); if (nl) *nl = 0;
                strncpy(backendUrl, line + 7, sizeof(backendUrl)-1);
            } else if (strncmp(line, "username=", 9) == 0) {
                char* nl = strchr(line, '\n'); if (nl) *nl = 0;
                strncpy(username, line + 9, sizeof(username)-1);
            }
        }
        fclose(f);
    }
}
    void draw();
    bool vsyncEnabled() const noexcept {
        return state.vsync;
    }
    float opacity() const noexcept;
    WindowAction windowAction() const noexcept {
        return action_;
    }

  private:
    const Fonts& fonts_;
    State state;
    char backendUrl[256] = "http://127.0.0.1:8443";
    char logBuffer[4096] = "";
    char statusText[256] = "Preparing...";
    char username[64] = "Local user";
    WindowAction action_ = WindowAction::None;
    // Frame-local drawing context, only valid during draw().
    ImDrawList* drawList = nullptr;
    ImVec2 origin{};
    float dt = 0, motionDt = 0, reveal = 0, splashAlpha = 0;
    bool startupReady = false, chromeUnlocked = false, unlocked = false;
    // Independent animation state per control.
    struct ChromeMotion {
        float hover = 0.f;
        float scale = 1.f;
    };
    struct SelectMotion {
        float hover = 0.f, focus = 0.f, scale = 1.f, releaseScale = 1.f, age = .23f;
        bool wasHeld = false;
    };
    ChromeMotion chromeMotion[2], modalCloseMotion;
    SelectMotion selectMotion[2];
    float rowHover[productCount]{}, rowSelected[productCount]{1.f, 0.f};
    float menus[2]{}, toggle[2]{1.f, 1.f};
    float settingsHover = 0, launchHover = 0, launchArrow = 0, doneHover = 0;
    float settingsScale = 1.f, launchScale = 1.f;
    float optionScale[2][4]{{1.f, 1.f, 1.f, 1.f}, {1.f, 1.f, 1.f, 1.f}};
    float doneScale = 1.f, toggleScale[2]{1.f, 1.f}, chevronPhase[2]{};
    int excludedLanguage = 0;
    static constexpr float langX = 10.f, langY = 443.f, langW = 94.f, langH = 26.f;
    static constexpr float buildX = 244.f, buildY = 419.f, buildW = 120.f, buildH = 37.f;
    static constexpr float buildRadius = 13.f, langRadius = 8.f;
    const char* label(Text key) const noexcept {
        return translate(state.language, key);
    }
    void drawChrome();
    void drawSplash();
    void drawSidebar();
    void drawContent();
    void drawFooter();
    void drawMenus();
    void drawSettings();
    ImVec2 point(float x, float y) const;
    void fillRect(float x, float y, float w, float h, ImU32 c, float radius = 0);
    void strokeRect(float x, float y, float w, float h, ImU32 c, float radius = 0);
    void line(float x, float y, float X, float Y, ImU32 c, float thick = 1.4f);
    void text(float x, float y, const char* s, ImU32 c, ImFont* f = nullptr);
    float textWidth(const char* s, ImFont* f = nullptr);
    void fitText(float x, float y, float maxW, const char* value, ImU32 c, ImFont* f);
    void center(float x, float y, float w, float h, const char* s, ImU32 c, ImFont* f = nullptr);
    std::pair<bool, bool> hitTest(const char* id, float x, float y, float w, float h, bool enabled = true);
    static ImU32 mix(ImU32 fromColor, ImU32 toColor, float t);
    void chevron(float x, float y, ImU32 c, float phase, float size, float thickness);
    void gear(float x, float y, ImU32 c);
    void productIcon(int i, float x, float y);
    void pill(float x, float y, const char* s, ImU32 c);
    bool chromeButton(const char* id, float cx, float cy, bool isClose, ChromeMotion& motion, bool enabled,
                      bool inModal = false);
    bool button(const char* id, float x, float y, float w, float h, ImU32 base, float& anim, bool enabled);
    void scaleVertices(int first, float x, float y, float w, float h, float scale);
    void actionPress(float& scale, bool enabled, bool clicked);
    void selectBox(int k, const char* id, float x, float y, float w, float h, float radius, ImU32 base);
    void drawFlag(int id, float x, float y, float opacity);
};
} // namespace blue
