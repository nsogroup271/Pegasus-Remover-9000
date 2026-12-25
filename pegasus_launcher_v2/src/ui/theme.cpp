
// ================================================================================
// Source archive verified by @imguisource_bot
// Channels:
// - ImGui Source (t.me/ImGui_Source_FIXNEY)
// - shit src 🧨 (t.me/il2cpp_src)
// ================================================================================

#include "ui/fonts.hpp"
#include "ui/palette.hpp"
namespace blue {
void applyTheme() {
    auto& s = ImGui::GetStyle();
    s.WindowPadding = {0, 0};
    s.ItemSpacing = {8, 8};
    s.FramePadding = {12, 9};
    s.WindowBorderSize = 0;
    s.ChildBorderSize = 1;
    s.ChildRounding = 9;
    s.FrameRounding = 9;
    s.PopupRounding = 9;
    auto* c = s.Colors;
    c[ImGuiCol_Text] = ImColor(239, 239, 243);
    c[ImGuiCol_TextDisabled] = ImColor(145, 145, 153);
    c[ImGuiCol_WindowBg] = ImColor(15, 15, 15);
    c[ImGuiCol_ChildBg] = ImColor(19, 19, 22);
    c[ImGuiCol_Border] = ImColor(43, 43, 48);
    c[ImGuiCol_FrameBg] = ImColor(34, 34, 39);
    c[ImGuiCol_FrameBgHovered] = ImColor(45, 45, 52);
    c[ImGuiCol_Button] = ImColor(34, 34, 39);
    c[ImGuiCol_ButtonHovered] = ImColor(47, 47, 55);
    c[ImGuiCol_ButtonActive] = ImColor(blue);
    c[ImGuiCol_Header] = ImColor(75, 32, 48);
    c[ImGuiCol_HeaderHovered] = ImColor(90, 43, 60);
    c[ImGuiCol_PopupBg] = ImColor(26, 26, 30);
    c[ImGuiCol_CheckMark] = ImColor(blue);
}
} // namespace blue
