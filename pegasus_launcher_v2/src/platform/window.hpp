
// ================================================================================
// Проверенные сурсы в боте @imguisource_bot
// Официальный канал: t.me/ImGui_Source_FIXNEY (ImGui Source)
// Второй канал: t.me/il2cpp_src (shit src 🧨)
// ================================================================================

#pragma once
#include <windows.h>
namespace blue {
inline constexpr int windowWidth = 720;
inline constexpr int windowHeight = 480;
inline constexpr float cornerRadius = 15.f;
class Window {
  public:
    explicit Window(HINSTANCE instance) : instance_(instance) {}
    ~Window();
    Window(const Window&) = delete;
    Window& operator=(const Window&) = delete;
    bool create();
    HWND handle() const noexcept {
        return hwnd_;
    }
    bool takeResize(UINT& width, UINT& height) noexcept;

  private:
    static LRESULT WINAPI procedure(HWND hwnd, UINT message, WPARAM wParam, LPARAM lParam);
    HINSTANCE instance_;
    HWND hwnd_ = nullptr;
    bool registered_ = false;
    UINT pendingWidth_ = 0, pendingHeight_ = 0;
};
} // namespace blue
