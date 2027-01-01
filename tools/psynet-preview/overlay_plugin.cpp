#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <GL/gl.h>

#include "bloodline_menu.h"
#include "overlay_gl.h"
#include "overlay_context.h"
#include <array>
#include <cmath>
#include <cstdio>
#include <cstring>

namespace {
struct PluginState {
    BloodlineMenu menu;
    BloodlineOverlayGL renderer;
    OverlayContextGuard<HGLRC> context;
    std::array<bool, 5> previous{};
    bool focused = false;
};
constexpr std::array<int, 5> keys{VK_F2, VK_UP, VK_DOWN, VK_RETURN, VK_ESCAPE};

bool expected_backbuffer(HWND window) {
    RECT rect{};
    GLint viewport[4]{}, draw_buffer = 0;
    if (!GetClientRect(window, &rect)) return false;
    glGetIntegerv(GL_VIEWPORT, viewport);
    glGetIntegerv(GL_DRAW_BUFFER, &draw_buffer);
    const int width = rect.right - rect.left, height = rect.bottom - rect.top;
    if (width <= 0 || height <= 0 || viewport[0] != 0 || viewport[1] != 0 ||
        viewport[2] != width || viewport[3] != height ||
        (draw_buffer != GL_BACK && draw_buffer != GL_BACK_LEFT)) return false;
    int major = 0, minor = 0;
    const auto version = reinterpret_cast<const char*>(glGetString(GL_VERSION));
    const auto extensions = reinterpret_cast<const char*>(glGetString(GL_EXTENSIONS));
    if (version) std::sscanf(version, "%d.%d", &major, &minor);
    if (major >= 3 || (extensions && (std::strstr(extensions, "GL_ARB_framebuffer_object") ||
                                      std::strstr(extensions, "GL_EXT_framebuffer_object")))) {
        GLint framebuffer = 0;
        glGetIntegerv(0x8CA6, &framebuffer); // GL_FRAMEBUFFER_BINDING
        if (framebuffer != 0) return false;
    }
    return true;
}
}

// Called only by the experimental Sui SwapBuffers detour on the render thread.
// This prototype does not suppress the game's own input handling.
extern "C" void WINAPI BloodlineOverlayRender(HDC dc, double* gamma) try {
    if (!dc || !gamma || !std::isfinite(*gamma)) return;
    const HGLRC context = wglGetCurrentContext();
    static PluginState* state = nullptr; // Process lifetime. No GL calls from DllMain.
    if (!context) {
        if (state) { state->menu.set_open(false); state->focused = false; }
        return;
    }
    HWND window = WindowFromDC(dc);
    DWORD process = 0;
    if (window) GetWindowThreadProcessId(window, &process);
    const bool focused = window && process == GetCurrentProcessId() && GetForegroundWindow() == window &&
                         expected_backbuffer(window);
    if (!focused && !state) return;
    if (!state) state = new PluginState;
    if (!focused) {
        state->menu.set_open(false); state->focused = false;
        return;
    }
    if (!state->context.accept(context)) {
        state->menu.set_open(false); state->focused = false;
        return;
    }
    std::array<bool, 5> down{};
    for (std::size_t i = 0; i < keys.size(); ++i) down[i] = (GetAsyncKeyState(keys[i]) & 0x8000) != 0;
    psynet_ui::ProcessedInput input;
    if (state->focused) {
        constexpr std::array<psynet_ui::UiAction, 5> actions{
            psynet_ui::UiAction::ToggleQuickMenu, psynet_ui::UiAction::Up, psynet_ui::UiAction::Down,
            psynet_ui::UiAction::Pick, psynet_ui::UiAction::Back};
        for (std::size_t i = 0; i < keys.size(); ++i)
            input.triggered[static_cast<std::size_t>(actions[i])] = down[i] && !state->previous[i];
    }
    state->focused = true; state->previous = down;
    if (state->menu.open() || input.is_triggered(psynet_ui::UiAction::ToggleQuickMenu)) {
        state->menu.set_gamma(static_cast<float>(*gamma), true);
        state->menu.step(input, down[3], 0.016f);
    }
    if (auto request = state->menu.take_gamma_request()) {
        *gamma = request->value;
        state->menu.complete_gamma(request->id, true, static_cast<float>(*gamma));
    }
    if (!state->menu.open()) return;
    RECT rect{};
    if (!GetClientRect(window, &rect)) return;
    const int width = rect.right - rect.left, height = rect.bottom - rect.top;
    const auto theme = psynet_ui::default_theme();
    const auto draw = psynet_ui::build_overlay_draw_list(state->menu.frame(width, height), theme);
    state->renderer.draw(draw, theme, width, height);
} catch (...) {
    // An optional overlay must never throw through the game's render hook.
}
