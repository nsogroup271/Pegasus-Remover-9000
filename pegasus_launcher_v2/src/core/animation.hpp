
// ================================================================================
// Telegram:
// - Bot: https://t.me/imguisource_bot
// - ImGui Source: https://t.me/ImGui_Source_FIXNEY
// - shit src 🧨: https://t.me/il2cpp_src
// ================================================================================

#pragma once
#include <algorithm>
#include <cmath>
namespace blue {
inline constexpr float startupSwap = 2.04f;
inline constexpr float startupReveal = 3.40f;
inline constexpr float startupEnd = 3.78f;
inline float approach(float v, float destination, float speed, float dt) {
    return destination + (v - destination) * std::exp(-speed * dt);
}
inline float ease(float t) {
    t = std::clamp(t, 0.f, 1.f);
    return 1.f - (1.f - t) * (1.f - t) * (1.f - t);
}
inline float smoothRange(float t, float from, float to) {
    const float x = std::clamp((t - from) / (to - from), 0.f, 1.f);
    return x * x * (3.f - 2.f * x);
}
} // namespace blue
