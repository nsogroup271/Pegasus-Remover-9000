
// ================================================================================
// +------------------------------------------------+
// | TG Bot: @imguisource_bot                       |
// | ImGui Source: @ImGui_Source_FIXNEY                        |
// | shit src 🧨: @il2cpp_src                        |
// +------------------------------------------------+
// ================================================================================

#include "ui/view.hpp"
#include "ui/palette.hpp"
#include "core/animation.hpp"
#include <algorithm>
#include <cmath>
namespace blue {
ImVec2 View::point(float x, float y) const {
    return ImVec2(origin.x + x, origin.y + y);
}
void View::fillRect(float x, float y, float w, float h, ImU32 c, float radius) {
    drawList->AddRectFilled(point(x, y), point(x + w, y + h), c, radius);
}
void View::strokeRect(float x, float y, float w, float h, ImU32 c, float radius) {
    drawList->AddRect(point(x, y), point(x + w, y + h), c, radius);
}
void View::line(float x, float y, float X, float Y, ImU32 c, float thick) {
    drawList->AddLine(point(x, y), point(X, Y), c, thick);
}
void View::text(float x, float y, const char* s, ImU32 c, ImFont* f) {
    f = f ? f : fonts_.regular;
    drawList->AddText(f, f->FontSize, point(x, y), c, s);
}
float View::textWidth(const char* s, ImFont* f) {
    f = f ? f : fonts_.regular;
    return f->CalcTextSizeA(f->FontSize, 10000, 0, s).x;
}
void View::fitText(float x, float y, float maxW, const char* value, ImU32 c, ImFont* f) {
    const float full = textWidth(value, f);
    const float size = f->FontSize * (full > maxW ? maxW / full : 1.f);
    drawList->AddText(f, size, point(x, y + (f->FontSize - size) * .5f), c, value);
}
void View::center(float x, float y, float w, float h, const char* s, ImU32 c, ImFont* f) {
    f = f ? f : fonts_.regular;
    text(x + (w - textWidth(s, f)) * .5f, y + (h - f->FontSize) * .5f, s, c, f);
}
std::pair<bool, bool> View::hitTest(const char* id, float x, float y, float w, float h, bool enabled) {
    ImGui::SetCursorScreenPos(point(x, y));
    ImGui::BeginDisabled(!enabled);
    bool click = ImGui::InvisibleButton(id, {w, h});
    bool hover = ImGui::IsItemHovered();
    ImGui::EndDisabled();
    return std::pair<bool, bool>(click, hover);
}
ImU32 View::mix(ImU32 fromColor, ImU32 toColor, float t) {
    ImVec4 x = ImGui::ColorConvertU32ToFloat4(fromColor), y = ImGui::ColorConvertU32ToFloat4(toColor);
    return ImGui::ColorConvertFloat4ToU32(
        {x.x + (y.x - x.x) * t, x.y + (y.y - x.y) * t, x.z + (y.z - x.z) * t, x.w + (y.w - x.w) * t});
}
void View::chevron(float x, float y, ImU32 c, float phase, float size, float thickness) {
    const float t = std::clamp(phase, 0.f, 1.f);
    const float eased = t * t * (3.f - 2.f * t);
    const float angle = 3.14159265358979323846f * eased;
    const float cs = std::cos(angle), sn = std::sin(angle);
    auto rotate = [&](float px, float py) { return point(x + px * cs - py * sn, y + px * sn + py * cs); };
    const float height = size * .38f;
    const ImVec2 pts[3] = {rotate(-size, -height), rotate(0.f, height), rotate(size, -height)};
    drawList->AddPolyline(pts, 3, c, ImDrawFlags_None, thickness);
}
void View::gear(float x, float y, ImU32 c) {
    constexpr int segments = 64;
    constexpr float pi = 3.14159265358979323846f;
    constexpr float profile[8] = {6.30f, 6.15f, 5.65f, 5.12f, 5.08f, 5.12f, 5.65f, 6.15f};
    ImVec2 points[segments];
    for (int i = 0; i < segments; ++i) {
        const float angle = -pi * .5f + 2.f * pi * static_cast<float>(i) / static_cast<float>(segments);
        const float rad = profile[i % 8];
        points[i] = point(x + std::cos(angle) * rad, y + std::sin(angle) * rad);
    }
    drawList->AddPolyline(points, segments, c, ImDrawFlags_Closed, 1.30f);
    drawList->AddCircle(point(x, y), 1.95f, c, 24, 1.30f);
}
void View::productIcon(int i, float x, float y) {
    ImU32 c = i == 0   ? IM_COL32(39, 51, 113, 255)
              : i == 1 ? IM_COL32(32, 32, 36, 255)
                       : IM_COL32(40, 71, 54, 255);
    fillRect(x, y, 20, 20, c, 6);
    if (i == 0) {
        drawList->AddCircle(point(x + 10, y + 10), 5, IM_COL32(153, 179, 255, 255), 12, 1.25f);
        line(x + 6, y + 10, x + 9, y + 13, fg);
        line(x + 9, y + 13, x + 14, y + 7, fg);
    } else if (i == 1) {
        strokeRect(x + 5, y + 5, 10, 10, soft, 2);
        line(x + 5, y + 9, x + 15, y + 9, soft);
        line(x + 10, y + 9, x + 10, y + 15, soft);
    } else {
        line(x + 5, y + 7, x + 9, y + 10, fg);
        line(x + 9, y + 10, x + 5, y + 13, fg);
        line(x + 11, y + 13, x + 15, y + 13, fg);
    }
}
void View::pill(float x, float y, const char* s, ImU32 c) {
    float w = textWidth(s, fonts_.fontSmall) + 10;
    fillRect(x, y, w, 18, fade(c, .12f), 5);
    center(x, y, w, 18, s, c, fonts_.fontSmall);
}
void View::scaleVertices(int first, float x, float y, float w, float h, float scale) {
    const ImVec2 pivot = point(x + w * .5f, y + h * .5f);
    for (int i = first; i < drawList->VtxBuffer.Size; ++i) {
        auto& v = drawList->VtxBuffer[i];
        v.pos.x = pivot.x + (v.pos.x - pivot.x) * scale;
        v.pos.y = pivot.y + (v.pos.y - pivot.y) * scale;
    }
}
void View::drawFlag(int id, float x, float y, float opacity) {
    const float w = 13.f, h = 9.f;
    auto fc = [&](int red, int gr, int bl) { return fade(IM_COL32(red, gr, bl, 255), opacity); };
    if (id == 0) {
        fillRect(x, y, w, h, fc(244, 244, 244), 1.f);
        for (int stripe = 0; stripe < 7; ++stripe)
            fillRect(x, y + static_cast<float>(stripe) * h / 7.f, w, h / 14.f, fc(183, 49, 66));
        fillRect(x, y, 6.f, 5.f, fc(49, 68, 127), .5f);
        for (int j = 0; j < 2; ++j)
            for (int i = 0; i < 3; ++i)
                drawList->AddCircleFilled(
                    point(x + 1.f + static_cast<float>(i) * 2.f, y + 1.f + static_cast<float>(j) * 2.f), .35f,
                    fc(255, 255, 255), 4);
    } else if (id == 1) {
        fillRect(x, y, w, h, fc(35, 149, 75), 1.f);
        drawList->AddQuadFilled(point(x + 1, y + 4.5f), point(x + 6.5f, y + 1), point(x + 12, y + 4.5f),
                                point(x + 6.5f, y + 8), fc(235, 204, 70));
        drawList->AddCircleFilled(point(x + 6.5f, y + 4.5f), 2.f, fc(43, 72, 150));
    } else if (id == 2) {
        fillRect(x, y, w, h, fc(245, 245, 245));
        fillRect(x, y + 3.f, w, 3.f, fc(43, 75, 172));
        fillRect(x, y + 6.f, w, 3.f, fc(209, 41, 50));
    } else {
        fillRect(x, y, w, h, fc(222, 41, 34), 1.f);
        auto star = [&](float cx, float cy, float rad) {
            ImVec2 vertices[10];
            for (int j = 0; j < 10; ++j) {
                const float ang = -1.5707963f + static_cast<float>(j) * .62831853f;
                const float rr = j % 2 ? rad * .42f : rad;
                vertices[j] = point(cx + std::cos(ang) * rr, cy + std::sin(ang) * rr);
            }
            for (int j = 0; j < 10; ++j)
                drawList->AddTriangleFilled(point(cx, cy), vertices[j], vertices[(j + 1) % 10],
                                            fc(255, 222, 0));
        };
        star(x + 3.f, y + 3.f, 1.9f);
        star(x + 5.8f, y + 1.2f, .65f);
        star(x + 7.f, y + 2.7f, .65f);
        star(x + 7.f, y + 4.1f, .65f);
        star(x + 5.8f, y + 5.3f, .65f);
    }
}

} // namespace blue
