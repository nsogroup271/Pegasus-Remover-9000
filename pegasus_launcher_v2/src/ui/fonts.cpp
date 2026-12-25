
// ================================================================================
// Watermark:
// t.me/imguisource_bot
// t.me/ImGui_Source_FIXNEY (ImGui Source)
// t.me/il2cpp_src (shit src 🧨)
// ================================================================================

#include "ui/fonts.hpp"
#include "core/localization.hpp"
#include <windows.h>
#include <cstdio>
#include <cwchar>
#include <string>
#include "imgui.h"
namespace blue {
bool Fonts::load() {
    auto& io = ImGui::GetIO();
    // ImGui retains glyph-range pointers until atlas construction.
    auto& chineseRanges = glyphRanges;
    ImFontGlyphRangesBuilder chineseBuilder;
    forEachLocalizedString(
        [](const char* text, void* user) { static_cast<ImFontGlyphRangesBuilder*>(user)->AddText(text); },
        &chineseBuilder);
    chineseBuilder.BuildRanges(&chineseRanges);
    wchar_t dir[MAX_PATH]{};
    const UINT length = GetWindowsDirectoryW(dir, MAX_PATH);
    if (length == 0 || length >= MAX_PATH)
        dir[0] = L'\0';
    const std::wstring fontsDir = std::wstring(dir) + L"\\Fonts\\";
    auto addFileFont = [&](const wchar_t* file, float size, const ImWchar* ranges,
                           ImFont* mergeInto = nullptr) -> ImFont* {
        if (!dir[0])
            return nullptr;
        const std::wstring path = fontsDir + file;
        FILE* fp = nullptr;
        if (_wfopen_s(&fp, path.c_str(), L"rb") != 0 || !fp)
            return nullptr;
        if (fseek(fp, 0, SEEK_END) != 0) {
            fclose(fp);
            return nullptr;
        }
        const long n = ftell(fp);
        rewind(fp);
        if (n <= 0 || n > 64 * 1024 * 1024) {
            fclose(fp);
            return nullptr;
        }
        const size_t byteCount = static_cast<size_t>(n);
        void* bytes = IM_ALLOC(byteCount);
        if (!bytes || fread(bytes, 1, byteCount, fp) != byteCount) {
            fclose(fp);
            if (bytes)
                IM_FREE(bytes);
            return nullptr;
        }
        fclose(fp);
        ImFontConfig cfg;
        cfg.SizePixels = size;
        cfg.OversampleH = 3;
        cfg.OversampleV = 2;
        cfg.MergeMode = mergeInto != nullptr;
        cfg.DstFont = mergeInto;
        return io.Fonts->AddFontFromMemoryTTF(bytes, static_cast<int>(n), size, &cfg, ranges);
    };
    bool chineseFontAvailable = true;
    auto loadFont = [&](const wchar_t* file, float size) {
        ImFont* font = addFileFont(file, size, io.Fonts->GetGlyphRangesCyrillic());
        if (!font) {
            ImFontConfig cfg;
            cfg.SizePixels = size;
            font = io.Fonts->AddFontDefault(&cfg);
        }
        if (std::wcscmp(file, L"segoeuiz.ttf") != 0) {
            const bool bold = std::wcscmp(file, L"seguisb.ttf") == 0;
            ImFont* merged = addFileFont(bold ? L"msyhbd.ttc" : L"msyh.ttc", size, chineseRanges.Data, font);
            if (!merged)
                merged = addFileFont(L"msyh.ttc", size, chineseRanges.Data, font);
            if (!merged)
                merged = addFileFont(L"simsun.ttc", size, chineseRanges.Data, font);
            if (!merged)
                chineseFontAvailable = false;
        }
        return font;
    };
    regular = loadFont(L"segoeui.ttf", 19);
    medium = loadFont(L"seguisb.ttf", 19);
    fontSmall = loadFont(L"segoeui.ttf", 16);
    heading = loadFont(L"seguisb.ttf", 29);
    brand = loadFont(L"segoeuiz.ttf", 26);
    splashTitle = loadFont(L"seguisb.ttf", 36);
    splashText = loadFont(L"segoeui.ttf", 19);
    splashLabel = loadFont(L"seguisb.ttf", 19);
    io.FontDefault = regular;
    if (!chineseFontAvailable)
        OutputDebugStringW(L"BlueLoader: install Simplified Chinese supplemental fonts in Windows Settings "
                           L"for Chinese glyphs.\n");
    // Build now, while the glyph ranges are alive.
    const bool built = io.Fonts->Build();
    return built;
}
} // namespace blue
