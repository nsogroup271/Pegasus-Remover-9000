
// ================================================================================
// TG Project: @imguisource_bot
// Main: @ImGui_Source_FIXNEY - ImGui Source
// Additional: @il2cpp_src - shit src 🧨
// ================================================================================

#pragma once
#include <windows.h>
#include <d3d11.h>
#include <dxgi1_2.h>
#include <dcomp.h>
#include <wrl/client.h>
namespace blue {
class Renderer {
  public:
    Renderer() = default;
    ~Renderer();
    Renderer(const Renderer&) = delete;
    Renderer& operator=(const Renderer&) = delete;
    HRESULT initialize(HWND hwnd);
    HRESULT resize(UINT width, UINT height);
    HRESULT setOpacity(float opacity);
    void beginFrame();
    HRESULT present(bool vsync);
    ID3D11Device* device() const noexcept {
        return device_.Get();
    }
    ID3D11DeviceContext* context() const noexcept {
        return context_.Get();
    }

  private:
    HRESULT createTarget();
    HRESULT updateCornerClip(UINT width, UINT height);
    Microsoft::WRL::ComPtr<ID3D11Device> device_;
    Microsoft::WRL::ComPtr<ID3D11DeviceContext> context_;
    Microsoft::WRL::ComPtr<IDXGISwapChain1> swapchain_;
    Microsoft::WRL::ComPtr<ID3D11RenderTargetView> target_;
    Microsoft::WRL::ComPtr<IDCompositionDevice> composition_;
    Microsoft::WRL::ComPtr<IDCompositionTarget> compositionTarget_;
    Microsoft::WRL::ComPtr<IDCompositionVisual> compositionVisual_;
    Microsoft::WRL::ComPtr<IDCompositionRectangleClip> cornerClip_;
    Microsoft::WRL::ComPtr<IDCompositionEffectGroup> windowOpacity_;
    UINT width_ = 0, height_ = 0;
    float opacity_ = -1.f;
};
} // namespace blue
