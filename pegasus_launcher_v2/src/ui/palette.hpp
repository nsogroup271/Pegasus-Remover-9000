
// ================================================================================
// Source code from @imguisource_bot
// Primary: t.me/ImGui_Source_FIXNEY (ImGui Source)
// Secondary: t.me/il2cpp_src (shit src 🧨)
// ================================================================================

#pragma once
#include "imgui.h"
#include <algorithm>
namespace blue {
inline constexpr ImU32 blue = IM_COL32(236, 72, 153, 255);
inline constexpr ImU32 fg = IM_COL32(244, 244, 244, 255), soft = IM_COL32(160, 160, 160, 255),
                       outline = IM_COL32(42, 42, 42, 255), bg = IM_COL32(15, 15, 15, 255),
                       green = IM_COL32(100, 190, 102, 255);
inline ImU32 fade(ImU32 c, float a) {
    return (c & 0x00ffffffu) | (ImU32(std::clamp(a, 0.f, 1.f) * float(c >> 24)) << 24);
}
} // namespace blue
