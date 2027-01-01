#include "overlay_gl.h"

#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <GL/gl.h>
#include "psynet_ui/triangle_recorder.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <vector>

namespace {
using namespace psynet_ui;
using ActiveTexture = void (APIENTRY*)(GLenum);
using UseProgram = void (APIENTRY*)(GLuint);
using BindBuffer = void (APIENTRY*)(GLenum, GLuint);
using BlendEquation = void (APIENTRY*)(GLenum);
constexpr GLenum texture0 = 0x84C0, active_texture = 0x84E0, max_texture_units = 0x84E2;
constexpr GLenum current_program = 0x8B8D, fragment_program = 0x8804, vertex_program = 0x8620;
constexpr GLenum unpack_buffer = 0x88EC, unpack_binding = 0x88EF;

template<class T> T gl_proc(const char* name) {
    auto p = wglGetProcAddress(name);
    const auto n = reinterpret_cast<std::uintptr_t>(p);
    return n <= 3 || n == static_cast<std::uintptr_t>(-1) ? nullptr : reinterpret_cast<T>(p);
}

bool extension(const char* all, const char* name) {
    if (!all) return false;
    const std::string s = std::string(" ") + all + " ";
    return s.find(std::string(" ") + name + " ") != std::string::npos;
}

// Restore fixed-function state even if text shaping or tessellation throws.
struct ScopedGLState {
    ActiveTexture active = nullptr;
    UseProgram use = nullptr;
    BindBuffer bind = nullptr;
    GLint old_active = texture0, old_program = 0, old_matrix = GL_MODELVIEW, old_unpack = 0;
    explicit ScopedGLState(int width, int height) {
        active = gl_proc<ActiveTexture>("glActiveTexture");
        if (!active) active = gl_proc<ActiveTexture>("glActiveTextureARB");
        use = gl_proc<UseProgram>("glUseProgram");
        const char* extensions = reinterpret_cast<const char*>(glGetString(GL_EXTENSIONS));
        int major = 0, minor = 0;
        const char* version = reinterpret_cast<const char*>(glGetString(GL_VERSION));
        if (version) std::sscanf(version, "%d.%d", &major, &minor);
        if (major > 2 || (major == 2 && minor >= 1) || extension(extensions, "GL_ARB_pixel_buffer_object")) {
            bind = gl_proc<BindBuffer>("glBindBuffer");
            if (!bind) bind = gl_proc<BindBuffer>("glBindBufferARB");
        }
        glGetIntegerv(GL_MATRIX_MODE, &old_matrix);
        if (active) glGetIntegerv(active_texture, &old_active);
        if (use) glGetIntegerv(current_program, &old_program);
        if (bind) glGetIntegerv(unpack_binding, &old_unpack);
        glPushAttrib(GL_ALL_ATTRIB_BITS);
        glPushClientAttrib(GL_CLIENT_PIXEL_STORE_BIT);
        if (use) use(0);
        if (bind) bind(unpack_buffer, 0);
        GLint units = 1;
        if (active) glGetIntegerv(max_texture_units, &units);
        for (int i = std::max(1, units) - 1; i >= 0; --i) {
            if (active) active(texture0 + i);
            glDisable(GL_TEXTURE_1D); glDisable(GL_TEXTURE_2D);
            if (major > 1 || (major == 1 && minor >= 2)) glDisable(0x806F); // GL_TEXTURE_3D
            if (major > 1 || (major == 1 && minor >= 3) || extension(extensions, "GL_ARB_texture_cube_map"))
                glDisable(0x8513); // GL_TEXTURE_CUBE_MAP
            glDisable(GL_TEXTURE_GEN_S); glDisable(GL_TEXTURE_GEN_T);
            glDisable(GL_TEXTURE_GEN_R); glDisable(GL_TEXTURE_GEN_Q);
        }
        if (active) active(texture0);
        if (extension(extensions, "GL_ARB_fragment_program")) glDisable(fragment_program);
        if (extension(extensions, "GL_ARB_vertex_program")) glDisable(vertex_program);
        glViewport(0, 0, width, height);
        glDisable(GL_DEPTH_TEST); glDisable(GL_STENCIL_TEST); glDisable(GL_CULL_FACE);
        glDisable(GL_LIGHTING); glDisable(GL_FOG); glDisable(GL_ALPHA_TEST);
        glDisable(GL_SCISSOR_TEST); glDisable(GL_COLOR_LOGIC_OP); glDisable(GL_POLYGON_OFFSET_FILL);
        glDisable(GL_POLYGON_STIPPLE); glDisable(GL_POLYGON_SMOOTH);
        GLint clip_planes = 0;
        glGetIntegerv(GL_MAX_CLIP_PLANES, &clip_planes);
        for (int i = 0; i < clip_planes; ++i) glDisable(GL_CLIP_PLANE0 + i);
        glEnable(GL_BLEND); glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
        auto equation = gl_proc<BlendEquation>("glBlendEquation");
        if (!equation && extension(extensions, "GL_EXT_blend_minmax"))
            equation = gl_proc<BlendEquation>("glBlendEquationEXT");
        if (equation) equation(0x8006); // GL_FUNC_ADD
        glColorMask(GL_TRUE, GL_TRUE, GL_TRUE, GL_FALSE);
        glPolygonMode(GL_FRONT_AND_BACK, GL_FILL);
        glMatrixMode(GL_PROJECTION); glPushMatrix(); glLoadIdentity(); glOrtho(0, width, height, 0, -1, 1);
        glMatrixMode(GL_MODELVIEW); glPushMatrix(); glLoadIdentity();
        glMatrixMode(GL_TEXTURE); glPushMatrix(); glLoadIdentity();
        glMatrixMode(GL_MODELVIEW);
    }
    ~ScopedGLState() {
        if (active) active(texture0);
        glMatrixMode(GL_TEXTURE); glPopMatrix();
        glMatrixMode(GL_MODELVIEW); glPopMatrix();
        glMatrixMode(GL_PROJECTION); glPopMatrix();
        glMatrixMode(old_matrix);
        glPopClientAttrib(); glPopAttrib();
        if (bind) bind(unpack_buffer, static_cast<GLuint>(old_unpack));
        if (active) active(old_active);
        if (use) use(old_program);
    }
};

Rect intersection(Rect a, Rect b) {
    const float x = std::max(a.x, b.x), y = std::max(a.y, b.y);
    return {x, y, std::max(0.0f, std::min(a.right(), b.right()) - x),
            std::max(0.0f, std::min(a.bottom(), b.bottom()) - y)};
}

void color(Color c) { glColor4ub(c.r, c.g, c.b, c.a); }

void clip_text(const std::vector<Rect>& clips, float sx, float sy, int width, int height) {
    if (clips.empty()) { glDisable(GL_SCISSOR_TEST); return; }
    const Rect r = clips.back();
    const int left = std::clamp(static_cast<int>(std::floor(r.x * sx)), 0, width);
    const int right = std::clamp(static_cast<int>(std::ceil(r.right() * sx)), left, width);
    const int top = std::clamp(static_cast<int>(std::floor(r.y * sy)), 0, height);
    const int bottom = std::clamp(static_cast<int>(std::ceil(r.bottom() * sy)), top, height);
    glEnable(GL_SCISSOR_TEST);
    glScissor(left, height - bottom, right - left, bottom - top);
}

void glyph_quad(const GlyphQuad& g, float x, float y) {
    if (g.width <= 0 || g.height <= 0) return;
    const float r = x + g.width, b = y + g.height;
    glBegin(GL_QUADS);
    glTexCoord2f(g.u0, g.v0); glVertex2f(x, y);
    glTexCoord2f(g.u1, g.v0); glVertex2f(r, y);
    glTexCoord2f(g.u1, g.v1); glVertex2f(r, b);
    glTexCoord2f(g.u0, g.v1); glVertex2f(x, b);
    glEnd();
}
}

struct BloodlineOverlayGL::State {
    psynet_ui::FontAtlas font;
    HGLRC context = nullptr;
    GLuint texture = 0;
    std::uint64_t generation = 0;
};

BloodlineOverlayGL::BloodlineOverlayGL() : state_(new State) {}
BloodlineOverlayGL::~BloodlineOverlayGL() { release(); }

void BloodlineOverlayGL::release() {
    if (state_->texture && wglGetCurrentContext() == state_->context) glDeleteTextures(1, &state_->texture);
    state_->texture = 0;
    state_->context = nullptr;
    state_->generation = 0;
}

bool BloodlineOverlayGL::draw(const psynet_ui::DrawList& list, const psynet_ui::Theme& theme, int width, int height) try {
    using namespace psynet_ui;
    const HGLRC context = wglGetCurrentContext();
    if (!context || width <= 0 || height <= 0 || list.layout_w <= 0 || list.layout_h <= 0) return false;
    // Context changes require the owner to release while the old context is current.
    if (state_->context && state_->context != context) return false;
    state_->context = context;
    ScopedGLState gl_state(width, height);

    const float sx = width / list.layout_w, sy = height / list.layout_h;
    std::vector<Rect> clips;
    DrawList batch;
    batch.layout_w = list.layout_w; batch.layout_h = list.layout_h;
    auto flush = [&]() {
        if (batch.commands.empty()) return;
        auto& recorder = TriangleRecorder::instance();
        recorder.record(batch, theme, width, height);
        glDisable(GL_SCISSOR_TEST); glDisable(GL_TEXTURE_2D);
        glBegin(GL_TRIANGLES);
        for (const auto& p : recorder.corners()) {
            glColor4ub(p.red, p.green, p.blue, p.alpha); glVertex2f(p.x, p.y);
        }
        glEnd();
        batch.commands.clear();
    };
    auto seed_clips = [&]() { for (Rect r : clips) batch.push_clip(r); };
    for (const auto& cmd : list.commands) {
        if (cmd.kind != DrawCommandKind::TextRun) {
            batch.commands.push_back(cmd);
            if (cmd.kind == DrawCommandKind::PushClip)
                clips.push_back(clips.empty() ? cmd.rect : intersection(clips.back(), cmd.rect));
            else if (cmd.kind == DrawCommandKind::PopClip && !clips.empty()) clips.pop_back();
            continue;
        }
        flush();
        seed_clips();
        const auto run = state_->font.shape_text(cmd.text, cmd.font_size, cmd.bold);
        if (!state_->texture) { glGenTextures(1, &state_->texture); state_->generation = 0; }
        glBindTexture(GL_TEXTURE_2D, state_->texture);
        glEnable(GL_TEXTURE_2D);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP);
        glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_MODULATE);
        const auto generation = state_->font.atlas_generation();
        if (state_->generation != generation) {
            glPixelStorei(GL_UNPACK_ALIGNMENT, 1); glPixelStorei(GL_UNPACK_ROW_LENGTH, 0);
            glPixelStorei(GL_UNPACK_SKIP_ROWS, 0); glPixelStorei(GL_UNPACK_SKIP_PIXELS, 0);
            glTexImage2D(GL_TEXTURE_2D, 0, GL_ALPHA, state_->font.atlas_width(), state_->font.atlas_height(),
                         0, GL_ALPHA, GL_UNSIGNED_BYTE, state_->font.atlas_pixels().data());
            state_->generation = generation;
        }
        clip_text(clips, sx, sy, width, height);
        const auto col = resolve_color(cmd.color, theme);
        for (int pass = cmd.shadow ? 0 : 1; pass < 2; ++pass) {
            if (pass == 0) color(Color{0, 0, 0, col.a}); else color(col);
            const float shift = pass == 0 ? 1.0f : 0.0f;
            const float baseline = cmd.rect.y + (cmd.rect.h - run.height_px) * 0.5f + run.baseline_px;
            for (const auto& p : run.glyphs) {
                const auto& g = p.glyph;
                glyph_quad(g, (cmd.rect.x + p.x + g.bearing_x + shift) * sx,
                           (baseline + p.y + g.bearing_y + shift) * sy);
            }
        }
    }
    flush();
    return true;
} catch (...) {
    return false;
}
