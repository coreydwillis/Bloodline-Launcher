#pragma once

#include "psynet_ui/draw_list.h"
#include "psynet_ui/font.h"

#include <memory>

// Windows OpenGL 1.1 renderer. Call on the thread owning the current game context.
// The caller owns the context and must release resources before destroying it.
class BloodlineOverlayGL {
public:
    BloodlineOverlayGL();
    ~BloodlineOverlayGL();
    BloodlineOverlayGL(const BloodlineOverlayGL&) = delete;
    BloodlineOverlayGL& operator=(const BloodlineOverlayGL&) = delete;
    bool draw(const psynet_ui::DrawList& list, const psynet_ui::Theme& theme, int width, int height);
    void release();
private:
    struct State;
    std::unique_ptr<State> state_;
};
