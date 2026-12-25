
// ================================================================================
// Bot: @imguisource_bot
// Channel #1: @ImGui_Source_FIXNEY | ImGui Source
// Channel #2: @il2cpp_src | shit src 🧨
// ================================================================================

#include "core/state.hpp"
#include "core/animation.hpp"
namespace blue {
float State::animationDelta(float deltaTime) const noexcept {
    return std::clamp(deltaTime, 0.f, .08f) * (smooth ? 1.f : 18.f);
}
void State::advance(float deltaTime) noexcept {
    deltaTime = std::max(0.f, deltaTime);
    const float dt = animationDelta(deltaTime);
    if (firstFrame)
        firstFrame = false;
    else
        startupTime = std::min(startupEnd, startupTime + deltaTime);
    build = 0;
    if (transition < 1.f) {
        transition = std::min(1.f, transition + dt * 4.8f);
        if (transition >= .4f)
            displayed = selected;
    }
    // Progress is driven externally by the launcher thread; do not auto-increment.
}
void State::selectProduct(int index) noexcept {
    if (index < 0 || index >= productCount || selected == index)
        return;
    selected = index;
    transition = 0.f;
    progress = -1.f;
    completed = false;
}
void State::startDemo() noexcept {
    progress = 0.f;
    completed = false;
}
} // namespace blue
