
// ================================================================================
// t.me/imguisource_bot | t.me/ImGui_Source_FIXNEY (ImGui Source) | t.me/il2cpp_src (shit src 🧨)
// ================================================================================

#include "platform/renderer.hpp"
#include "platform/window.hpp"
#include <algorithm>
namespace blue {
using Microsoft::WRL::ComPtr;
Renderer::~Renderer() {
    if (context_)
        context_->ClearState();
    if (compositionTarget_)
        compositionTarget_->SetRoot(nullptr);
    if (compositionVisual_)
        compositionVisual_->SetContent(nullptr);
    if (composition_)
        composition_->Commit();
}
HRESULT Renderer::createTarget() {
    ComPtr<ID3D11Texture2D> buffer;
    HRESULT hr = swapchain_->GetBuffer(0, IID_PPV_ARGS(buffer.GetAddressOf()));
    if (FAILED(hr))
        return hr;
    return device_->CreateRenderTargetView(buffer.Get(), nullptr, target_.ReleaseAndGetAddressOf());
}
HRESULT Renderer::updateCornerClip(UINT width, UINT height) {
    HRESULT hr = cornerClip_->SetLeft(0.f);
    if (SUCCEEDED(hr))
        hr = cornerClip_->SetTop(0.f);
    if (SUCCEEDED(hr))
        hr = cornerClip_->SetRight(static_cast<float>(width));
    if (SUCCEEDED(hr))
        hr = cornerClip_->SetBottom(static_cast<float>(height));
    if (SUCCEEDED(hr))
        hr = composition_->Commit();
    return hr;
}
HRESULT Renderer::initialize(HWND hwnd) {
    constexpr UINT flags = D3D11_CREATE_DEVICE_BGRA_SUPPORT;
    const D3D_FEATURE_LEVEL levels[] = {D3D_FEATURE_LEVEL_11_0, D3D_FEATURE_LEVEL_10_0};
    HRESULT hr =
        D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr, flags, levels, 2, D3D11_SDK_VERSION,
                          device_.GetAddressOf(), nullptr, context_.GetAddressOf());
    if (FAILED(hr)) {
        hr = D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_WARP, nullptr, flags, levels, 2, D3D11_SDK_VERSION,
                               device_.ReleaseAndGetAddressOf(), nullptr, context_.ReleaseAndGetAddressOf());
    }
    if (FAILED(hr))
        return hr;
    ComPtr<IDXGIDevice> dxgiDevice;
    ComPtr<IDXGIAdapter> adapter;
    ComPtr<IDXGIFactory2> factory;
    if (FAILED(hr = device_.As(&dxgiDevice)))
        return hr;
    if (FAILED(hr = dxgiDevice->GetAdapter(adapter.GetAddressOf())))
        return hr;
    if (FAILED(hr = adapter->GetParent(IID_PPV_ARGS(factory.GetAddressOf()))))
        return hr;
    RECT client{};
    if (!GetClientRect(hwnd, &client))
        return HRESULT_FROM_WIN32(GetLastError());
    width_ = static_cast<UINT>(client.right - client.left);
    height_ = static_cast<UINT>(client.bottom - client.top);
    DXGI_SWAP_CHAIN_DESC1 desc{};
    desc.Width = width_;
    desc.Height = height_;
    desc.Format = DXGI_FORMAT_B8G8R8A8_UNORM;
    desc.SampleDesc.Count = 1;
    desc.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
    desc.BufferCount = 2;
    desc.Scaling = DXGI_SCALING_STRETCH;
    desc.SwapEffect = DXGI_SWAP_EFFECT_FLIP_SEQUENTIAL;
    desc.AlphaMode = DXGI_ALPHA_MODE_PREMULTIPLIED;
    if (FAILED(hr = factory->CreateSwapChainForComposition(device_.Get(), &desc, nullptr,
                                                           swapchain_.GetAddressOf())))
        return hr;
    if (FAILED(hr = DCompositionCreateDevice(dxgiDevice.Get(), IID_PPV_ARGS(composition_.GetAddressOf()))))
        return hr;
    if (FAILED(hr = composition_->CreateTargetForHwnd(hwnd, TRUE, compositionTarget_.GetAddressOf())))
        return hr;
    if (FAILED(hr = composition_->CreateVisual(compositionVisual_.GetAddressOf())))
        return hr;
    if (FAILED(hr = composition_->CreateRectangleClip(cornerClip_.GetAddressOf())))
        return hr;
    if (FAILED(hr = composition_->CreateEffectGroup(windowOpacity_.GetAddressOf())))
        return hr;
    // Let DirectComposition antialias against the real desktop.
    if (FAILED(hr = cornerClip_->SetTopLeftRadiusX(cornerRadius)))
        return hr;
    if (FAILED(hr = cornerClip_->SetTopLeftRadiusY(cornerRadius)))
        return hr;
    if (FAILED(hr = cornerClip_->SetTopRightRadiusX(cornerRadius)))
        return hr;
    if (FAILED(hr = cornerClip_->SetTopRightRadiusY(cornerRadius)))
        return hr;
    if (FAILED(hr = cornerClip_->SetBottomLeftRadiusX(cornerRadius)))
        return hr;
    if (FAILED(hr = cornerClip_->SetBottomLeftRadiusY(cornerRadius)))
        return hr;
    if (FAILED(hr = cornerClip_->SetBottomRightRadiusX(cornerRadius)))
        return hr;
    if (FAILED(hr = cornerClip_->SetBottomRightRadiusY(cornerRadius)))
        return hr;
    if (FAILED(hr = compositionVisual_->SetBitmapInterpolationMode(
                   DCOMPOSITION_BITMAP_INTERPOLATION_MODE_LINEAR)))
        return hr;
    if (FAILED(hr = compositionVisual_->SetBorderMode(DCOMPOSITION_BORDER_MODE_SOFT)))
        return hr;
    if (FAILED(hr = compositionVisual_->SetClip(cornerClip_.Get())))
        return hr;
    if (FAILED(hr = windowOpacity_->SetOpacity(0.f)))
        return hr;
    if (FAILED(hr = compositionVisual_->SetEffect(windowOpacity_.Get())))
        return hr;
    if (FAILED(hr = compositionVisual_->SetContent(swapchain_.Get())))
        return hr;
    if (FAILED(hr = compositionTarget_->SetRoot(compositionVisual_.Get())))
        return hr;
    if (FAILED(hr = updateCornerClip(width_, height_)))
        return hr;
    opacity_ = 0.f;
    return createTarget();
}
HRESULT Renderer::resize(UINT width, UINT height) {
    if (!width || !height || (width == width_ && height == height_))
        return S_OK;
    context_->OMSetRenderTargets(0, nullptr, nullptr);
    target_.Reset();
    HRESULT hr = swapchain_->ResizeBuffers(0, width, height, DXGI_FORMAT_UNKNOWN, 0);
    if (FAILED(hr))
        return hr;
    if (FAILED(hr = createTarget()))
        return hr;
    if (FAILED(hr = updateCornerClip(width, height)))
        return hr;
    width_ = width;
    height_ = height;
    return S_OK;
}
HRESULT Renderer::setOpacity(float opacity) {
    opacity = std::clamp(opacity, 0.f, 1.f);
    if (opacity == opacity_)
        return S_OK;
    HRESULT hr = windowOpacity_->SetOpacity(opacity);
    if (SUCCEEDED(hr))
        hr = composition_->Commit();
    if (SUCCEEDED(hr))
        opacity_ = opacity;
    return hr;
}
void Renderer::beginFrame() {
    const float clear[] = {15.f / 255.f, 15.f / 255.f, 15.f / 255.f, 1.f};
    ID3D11RenderTargetView* target = target_.Get();
    context_->OMSetRenderTargets(1, &target, nullptr);
    context_->ClearRenderTargetView(target, clear);
}
HRESULT Renderer::present(bool vsync) {
    return swapchain_->Present(vsync ? 1 : 0, 0);
}
} // namespace blue
