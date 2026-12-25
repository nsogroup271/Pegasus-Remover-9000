
// ================================================================================
// Проверенные сурсы в боте @imguisource_bot
// Официальный канал: t.me/ImGui_Source_FIXNEY (ImGui Source)
// Второй канал: t.me/il2cpp_src (shit src 🧨)
// ================================================================================

#pragma once
#include "imgui.h"
namespace blue {
struct Fonts {
    ImFont* heading = nullptr;
    ImFont* regular = nullptr;
    ImFont* medium = nullptr;
    ImFont* fontSmall = nullptr;
    ImFont* brand = nullptr;
    ImFont* splashTitle = nullptr;
    ImFont* splashText = nullptr;
    ImFont* splashLabel = nullptr;
    ImVector<ImWchar> glyphRanges;
    bool load(); // Requires a current ImGui context; atlas owns font data.
};
void applyTheme();
} // namespace blue
