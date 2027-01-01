#pragma once

#include "psynet_ui/quick_menu.h"
#include <cstdint>
#include <optional>

// Render-thread bridge. The game integration owns applying and persisting requests.
class BloodlineMenu final : private psynet_ui::IOverlayHost {
public:
    BloodlineMenu();
    void set_gamma(float observed, bool available);
    void set_open(bool open);
    bool open() const noexcept { return menu_.open(); }
    psynet_ui::QuickMenuStepResult step(const psynet_ui::ProcessedInput& input, bool activate_held, float dt);
    psynet_ui::OverlayFrameState frame(int width, int height) const;
    struct GammaRequest { std::uint64_t id; float value; };
    std::optional<GammaRequest> take_gamma_request();
    bool complete_gamma(std::uint64_t id, bool success, float observed);
private:
    psynet_ui::ActionStatus dispatch(const psynet_ui::OverlayAction& action) override;
    void rebuild();
    psynet_ui::QuickMenuController menu_;
    psynet_ui::OverlayHostSnapshot snapshot_;
    float gamma_ = 1.0f;
    bool available_ = false;
    bool delivered_ = false;
    std::optional<GammaRequest> pending_;
};
