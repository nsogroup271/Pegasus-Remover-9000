
// ================================================================================
// @project     ImGui Source
// @bot         t.me/imguisource_bot
// @channel_1   t.me/ImGui_Source_FIXNEY (ImGui Source)
// @channel_2   t.me/il2cpp_src (shit src 🧨)
// ================================================================================

#include "platform/renderer.hpp"
#include "platform/window.hpp"
#include "ui/fonts.hpp"
#include "ui/view.hpp"
#include "imgui_impl_dx11.h"
#include "imgui_impl_win32.h"
#include <cwchar>
namespace {
int reportError(const wchar_t* message, HRESULT hr = E_FAIL) {
    wchar_t buffer[256]{};
    swprintf_s(buffer, sizeof(buffer) / sizeof(buffer[0]), L"%ls\nHRESULT: 0x%08lX", message, static_cast<unsigned long>(hr));
    MessageBoxW(nullptr, buffer, L"Pegasus Remover", MB_OK | MB_ICONERROR);
    return 1;
}
// Shutdown in reverse initialization order, including partial failures.
class ImGuiSession {
  public:
    ImGuiSession() {
        IMGUI_CHECKVERSION();
        ImGui::CreateContext();
    }
    ~ImGuiSession() {
        if (dx11_)
            ImGui_ImplDX11_Shutdown();
        if (win32_)
            ImGui_ImplWin32_Shutdown();
        ImGui::DestroyContext();
    }
    ImGuiSession(const ImGuiSession&) = delete;
    ImGuiSession& operator=(const ImGuiSession&) = delete;
    bool initialize(HWND hwnd, blue::Renderer& renderer) {
        win32_ = ImGui_ImplWin32_Init(hwnd);
        if (win32_)
            dx11_ = ImGui_ImplDX11_Init(renderer.device(), renderer.context());
        return dx11_;
    }

  private:
    bool win32_ = false, dx11_ = false;
};
} // namespace
int WINAPI wWinMain(HINSTANCE instance, HINSTANCE, PWSTR, int) {
    blue::Window window(instance);
    if (!window.create())
        return reportError(L"Could not create the application window.");
    blue::Renderer renderer;
    HRESULT hr = renderer.initialize(window.handle());
    if (FAILED(hr))
        return reportError(L"Could not initialize DirectX 11 / DirectComposition.", hr);
    blue::Fonts fonts;
    ImGuiSession session;
    auto& io = ImGui::GetIO();
    io.ConfigFlags |= ImGuiConfigFlags_NavEnableKeyboard;
    io.IniFilename = nullptr;
    if (!fonts.load())
        return reportError(L"Could not build the font atlas.");
    blue::applyTheme();
    if (!session.initialize(window.handle(), renderer))
        return reportError(L"Could not initialize Dear ImGui.");
    blue::View view(fonts);
    ShowWindow(window.handle(), SW_SHOWDEFAULT);
    UpdateWindow(window.handle());
    while (true) {
        MSG message{};
        while (PeekMessageW(&message, nullptr, 0, 0, PM_REMOVE)) {
            if (message.message == WM_QUIT)
                return static_cast<int>(message.wParam);
            TranslateMessage(&message);
            DispatchMessageW(&message);
        }
        if (IsIconic(window.handle())) {
            Sleep(30);
            continue;
        }
        UINT width = 0, height = 0;
        if (window.takeResize(width, height) && FAILED(hr = renderer.resize(width, height)))
            return reportError(L"Could not resize the swap chain.", hr);
        ImGui_ImplDX11_NewFrame();
        ImGui_ImplWin32_NewFrame();
        ImGui::NewFrame();
        view.draw();
        ImGui::Render();
        if (FAILED(hr = renderer.setOpacity(view.opacity())))
            return reportError(L"Could not update window opacity.", hr);
        switch (view.windowAction()) {
        case blue::WindowAction::Minimize:
            PostMessageW(window.handle(), WM_SYSCOMMAND, SC_MINIMIZE, 0);
            break;
        case blue::WindowAction::Close:
            PostMessageW(window.handle(), WM_CLOSE, 0, 0);
            break;
        default:
            break;
        }
        renderer.beginFrame();
        ImGui_ImplDX11_RenderDrawData(ImGui::GetDrawData());
        hr = renderer.present(view.vsyncEnabled());
        if (hr == DXGI_STATUS_OCCLUDED)
            Sleep(30);
        else if (FAILED(hr))
            return reportError(L"Could not present the frame.", hr);
    }
}
