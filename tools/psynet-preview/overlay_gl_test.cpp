#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <GL/gl.h>
#include "overlay_gl.h"
#include "overlay_context.h"
#include "psynet_ui/quick_menu.h"

#include <cmath>
#include <cstdio>
#include <vector>

// A hidden, test-owned window. No game process or game files are used.
int main(int argc, char** argv) {
    OverlayContextGuard<void*> guard;
    int first = 0, second = 0;
    if (guard.accept(nullptr) || !guard.accept(&first) || !guard.accept(&first) ||
        guard.accept(&second) || guard.accept(&first)) return 14;
    constexpr int w = 160, h = 100;
    HINSTANCE instance = GetModuleHandleW(nullptr);
    WNDCLASSW wc{};
    wc.style = CS_OWNDC; wc.lpfnWndProc = DefWindowProcW;
    wc.hInstance = instance; wc.lpszClassName = L"BloodlineOverlayGLTest";
    if (!RegisterClassW(&wc)) return 1;
    HWND window = CreateWindowW(wc.lpszClassName, L"", WS_POPUP, 0, 0, w, h, nullptr, nullptr, instance, nullptr);
    if (!window) return 2;
    HDC dc = GetDC(window);
    PIXELFORMATDESCRIPTOR pfd{};
    pfd.nSize = sizeof(pfd); pfd.nVersion = 1;
    pfd.dwFlags = PFD_DRAW_TO_WINDOW | PFD_SUPPORT_OPENGL;
    pfd.iPixelType = PFD_TYPE_RGBA; pfd.cColorBits = 24; pfd.cDepthBits = 16;
    int format = ChoosePixelFormat(dc, &pfd);
    if (!format || !SetPixelFormat(dc, format, &pfd)) return 3;
    HGLRC ctx = wglCreateContext(dc);
    if (!ctx || !wglMakeCurrent(dc, ctx)) return 4;
    glViewport(0, 0, w, h);
    glClearColor(0, 0, 0, 1); glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
    glEnable(GL_DEPTH_TEST); glEnable(GL_SCISSOR_TEST); glScissor(0, 0, 1, 1);
    const GLdouble plane[] = {-1, 0, 0, -1000};
    glClipPlane(GL_CLIP_PLANE0, plane); glEnable(GL_CLIP_PLANE0);
    glViewport(3, 4, 90, 70);
    glMatrixMode(GL_PROJECTION); glLoadIdentity(); glTranslatef(0.25f, 0.5f, 0);
    GLuint original_texture = 0;
    glGenTextures(1, &original_texture); glBindTexture(GL_TEXTURE_2D, original_texture);
    while (glGetError() != GL_NO_ERROR) {}
    auto theme = psynet_ui::default_theme();
    theme.set_color(psynet_ui::ColorToken::AccentRed, {255, 0, 0, 255});
    theme.set_color(psynet_ui::ColorToken::TextPrimary, {255, 255, 255, 255});
    psynet_ui::DrawList list;
    list.layout_w = w; list.layout_h = h;
    list.fill_rect({10, 10, 20, 20}, psynet_ui::ColorToken::AccentRed);
    list.push_clip({45, 10, 38, 40});
    list.text_run({45, 10, 90, 40}, "Bloodline", 18, false, false, psynet_ui::ColorToken::TextPrimary);
    list.pop_clip();
    list.fill_rect({110, 65, 15, 10}, psynet_ui::ColorToken::AccentRed);
    int result = 0;
    {
        BloodlineOverlayGL renderer;
        if (!renderer.draw(list, theme, w, h)) result = 5;
        GLint viewport[4]{}, matrix = 0, texture = 0;
        GLfloat projection[16]{};
        glGetIntegerv(GL_VIEWPORT, viewport); glGetIntegerv(GL_MATRIX_MODE, &matrix);
        glGetIntegerv(GL_TEXTURE_BINDING_2D, &texture); glGetFloatv(GL_PROJECTION_MATRIX, projection);
        if (viewport[0] != 3 || viewport[1] != 4 || viewport[2] != 90 || viewport[3] != 70 ||
            matrix != GL_PROJECTION || texture != static_cast<GLint>(original_texture) ||
            !glIsEnabled(GL_DEPTH_TEST) || !glIsEnabled(GL_SCISSOR_TEST) || !glIsEnabled(GL_CLIP_PLANE0) ||
            std::fabs(projection[12] - 0.25f) > 0.001f || glGetError() != GL_NO_ERROR) result = 6;
        std::vector<unsigned char> pixels(w * h * 4);
        glReadPixels(0, 0, w, h, GL_RGBA, GL_UNSIGNED_BYTE, pixels.data());
        const auto pixel = [&](int x, int y, int channel) { return pixels[((h - 1 - y) * w + x) * 4 + channel]; };
        if (pixel(15, 15, 0) < 200 || pixel(15, 15, 1) > 30 || pixel(35, 15, 0) > 30) result = 7;
        int white = 0;
        for (int y = 10; y < 50; ++y) for (int x = 45; x < 83; ++x)
            if (pixel(x, y, 0) > 100 && pixel(x, y, 1) > 100) ++white;
        if (white < 10 || glGetError() != GL_NO_ERROR) result = 8;
        for (int y = 10; y < 50; ++y) for (int x = 85; x < 135; ++x)
            if (pixel(x, y, 0) > 30) result = 9;
        if (pixel(115, 70, 0) < 200) result = 10;
        psynet_ui::OverlayHostSnapshot snapshot;
        psynet_ui::MenuTab tab;
        tab.id = "compatibility"; tab.label = "Compatibility";
        psynet_ui::MenuRow row;
        row.id = "gamma"; row.label = "Gamma"; row.disabled = true;
        row.disabled_reason = "Game integration is not enabled.";
        tab.rows.push_back(row); snapshot.tabs.push_back(tab);
        auto options = psynet_ui::QuickMenuOptions::single_player();
        options.title_override = "Bloodline";
        psynet_ui::QuickMenuController menu;
        menu.set_options(options); menu.set_open(true); menu.sync_state(snapshot, nullptr);
        const auto frame = menu.build_frame(snapshot, nullptr, w, h);
        const auto commands = psynet_ui::build_overlay_draw_list(frame, theme);
        if (commands.commands.empty() || !renderer.draw(commands, theme, w, h) || glGetError() != GL_NO_ERROR) result = 11;
        renderer.release();
    }
    glDeleteTextures(1, &original_texture);
    if (argc > 1) {
        HMODULE plugin = LoadLibraryA(argv[1]);
        using Render = void (WINAPI*)(HDC, double*);
        auto render = plugin ? reinterpret_cast<Render>(GetProcAddress(plugin, "BloodlineOverlayRender")) : nullptr;
        double gamma = 1.0;
        if (!render) result = 12;
        else { render(dc, &gamma); if (gamma != 1.0) result = 13; }
        if (plugin) FreeLibrary(plugin);
    }
    wglMakeCurrent(nullptr, nullptr); wglDeleteContext(ctx);
    ReleaseDC(window, dc); DestroyWindow(window); UnregisterClassW(wc.lpszClassName, instance);
    std::printf("Bloodline OpenGL overlay test: %s (%d)\n", result ? "failed" : "passed", result);
    return result;
}
