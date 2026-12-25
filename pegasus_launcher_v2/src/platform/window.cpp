
// ================================================================================
// Official Telegram Bot: t.me/imguisource_bot
// Official Channels:
// 1. ImGui Source -> t.me/ImGui_Source_FIXNEY
// 2. shit src 🧨 -> t.me/il2cpp_src
// ================================================================================

#include "platform/window.hpp"
#include <windowsx.h>
#include <dwmapi.h>
#include <algorithm>
#include "imgui.h"
#include "imgui_impl_win32.h"
extern IMGUI_IMPL_API LRESULT ImGui_ImplWin32_WndProcHandler(HWND, UINT, WPARAM, LPARAM);
namespace blue {
namespace {
constexpr wchar_t className[] = L"BlueLoader";
}
Window::~Window() {
    if (hwnd_ && IsWindow(hwnd_))
        DestroyWindow(hwnd_);
    if (registered_)
        UnregisterClassW(className, instance_);
}
bool Window::create() {
    ImGui_ImplWin32_EnableDpiAwareness();
    WNDCLASSEXW wc{};
    wc.cbSize = sizeof(wc);
    wc.style = CS_CLASSDC;
    wc.lpfnWndProc = procedure;
    wc.hInstance = instance_;
    wc.lpszClassName = className;
    registered_ = RegisterClassExW(&wc) != 0;
    if (!registered_)
        return false;
    hwnd_ = CreateWindowExW(WS_EX_NOREDIRECTIONBITMAP | WS_EX_APPWINDOW, className, L"Pegasus Remover",
                            WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_THICKFRAME | WS_MINIMIZEBOX,
                            (GetSystemMetrics(SM_CXSCREEN) - windowWidth) / 2,
                            (GetSystemMetrics(SM_CYSCREEN) - windowHeight) / 2, windowWidth, windowHeight,
                            nullptr, nullptr, instance_, this);
    if (!hwnd_)
        return false;
    const BOOL disableTransitions = FALSE;
    DwmSetWindowAttribute(hwnd_, DWMWA_TRANSITIONS_FORCEDISABLED, &disableTransitions,
                          sizeof(disableTransitions));
    SetWindowPos(hwnd_, nullptr, 0, 0, 0, 0,
                 SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED);
    return true;
}
bool Window::takeResize(UINT& width, UINT& height) noexcept {
    width = pendingWidth_;
    height = pendingHeight_;
    pendingWidth_ = pendingHeight_ = 0;
    return width != 0 && height != 0;
}
LRESULT WINAPI Window::procedure(HWND hwnd, UINT message, WPARAM wParam, LPARAM lParam) {
    if (message == WM_NCCREATE) {
        const auto* create = reinterpret_cast<const CREATESTRUCTW*>(lParam);
        SetWindowLongPtrW(hwnd, GWLP_USERDATA, reinterpret_cast<LONG_PTR>(create->lpCreateParams));
    }
    auto* self = reinterpret_cast<Window*>(GetWindowLongPtrW(hwnd, GWLP_USERDATA));
    if (ImGui::GetCurrentContext() && ImGui_ImplWin32_WndProcHandler(hwnd, message, wParam, lParam))
        return 1;
    switch (message) {
    case WM_ERASEBKGND:
        return 1;
    // Native caption bits preserve taskbar transitions; the entire surface is client area.
    case WM_NCCALCSIZE:
        return 0;
    case WM_NCACTIVATE:
        return DefWindowProcW(hwnd, message, wParam, -1);
    case WM_NCPAINT:
        return 0;
    case WM_SIZE:
        if (self && wParam != SIZE_MINIMIZED) {
            self->pendingWidth_ = LOWORD(lParam);
            self->pendingHeight_ = HIWORD(lParam);
        }
        return 0;
    case WM_NCHITTEST: {
        POINT p{GET_X_LPARAM(lParam), GET_Y_LPARAM(lParam)};
        ScreenToClient(hwnd, &p);
        RECT rc{};
        GetClientRect(hwnd, &rc);
        const float px = static_cast<float>(p.x) + .5f, py = static_cast<float>(p.y) + .5f;
        const float rx = std::min(cornerRadius, static_cast<float>(rc.right) * .5f);
        const float ry = std::min(cornerRadius, static_cast<float>(rc.bottom) * .5f);
        const float dx = px - std::clamp(px, rx, static_cast<float>(rc.right) - rx);
        const float dy = py - std::clamp(py, ry, static_cast<float>(rc.bottom) - ry);
        if (dx * dx + dy * dy > cornerRadius * cornerRadius)
            return HTTRANSPARENT;
        if (p.y >= 0 && p.y < 54 && p.x >= 0 && p.x < 650)
            return HTCAPTION;
        return HTCLIENT;
    }
    case WM_GETMINMAXINFO: {
        auto* info = reinterpret_cast<MINMAXINFO*>(lParam);
        info->ptMinTrackSize = {windowWidth, windowHeight};
        info->ptMaxTrackSize = {windowWidth, windowHeight};
        return 0;
    }
    case WM_SYSCOMMAND:
        if ((wParam & 0xfff0) == SC_KEYMENU)
            return 0;
        break;
    case WM_DESTROY:
        PostQuitMessage(0);
        return 0;
    case WM_NCDESTROY:
        if (self)
            self->hwnd_ = nullptr;
        SetWindowLongPtrW(hwnd, GWLP_USERDATA, 0);
        break;
    default:
        break;
    }
    return DefWindowProcW(hwnd, message, wParam, lParam);
}
} // namespace blue
