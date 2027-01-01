#include "bloodline_menu.h"

#include <algorithm>
#include <cmath>
#include <iomanip>
#include <sstream>

BloodlineMenu::BloodlineMenu() {
    auto options = psynet_ui::QuickMenuOptions::single_player();
    options.title_override = "Bloodline";
    options.include_theme_settings_row = false;
    options.include_ui_settings_row = false;
    menu_.set_options(options);
    rebuild();
}

void BloodlineMenu::set_gamma(float observed, bool available) {
    const bool valid = available && std::isfinite(observed) && observed >= 0.3f && observed <= 4.0f;
    if (valid == available_ && (!valid || observed == gamma_)) return;
    available_ = valid;
    if (available_) gamma_ = observed;
    rebuild();
}

void BloodlineMenu::rebuild() {
    psynet_ui::MenuTab tab;
    tab.id = "display"; tab.label = "Display";
    std::ostringstream value;
    value << std::fixed << std::setprecision(2) << gamma_;
    for (int direction : {-1, 1}) {
        psynet_ui::MenuRow row;
        row.id = direction < 0 ? "gamma_down" : "gamma_up";
        row.action_id = row.id;
        row.label = direction < 0 ? "Decrease gamma" : "Increase gamma";
        row.value_text = value.str();
        row.disabled = !available_ || (direction < 0 ? gamma_ <= 0.3f : gamma_ >= 4.0f);
        if (row.disabled) row.disabled_reason = available_ ? "Gamma limit reached." : "Game gamma is unavailable.";
        tab.rows.push_back(row);
    }
    snapshot_.tabs = {tab};
}

void BloodlineMenu::set_open(bool open) { menu_.set_open(open); }

psynet_ui::QuickMenuStepResult BloodlineMenu::step(const psynet_ui::ProcessedInput& input, bool held, float dt) {
    if (input.stop_capture_reason_focus_or_menu) {
        menu_.set_open(false);
        return {};
    }
    return menu_.handle_processed_input(input, held, dt, snapshot_, *this);
}

psynet_ui::OverlayFrameState BloodlineMenu::frame(int width, int height) const {
    return menu_.build_frame(snapshot_, nullptr, width, height);
}

psynet_ui::ActionStatus BloodlineMenu::dispatch(const psynet_ui::OverlayAction& action) {
    psynet_ui::ActionStatus result;
    result.request_id = action.request_id; result.action_id = action.action_id;
    if (!available_ || pending_ || action.kind != psynet_ui::OverlayActionKind::CustomGameAction ||
        (action.action_id != "gamma_down" && action.action_id != "gamma_up")) {
        result.state = psynet_ui::ActionResultState::Denied;
        result.message = "Gamma adjustment is unavailable.";
        return result;
    }
    const float delta = action.action_id == "gamma_down" ? -0.05f : 0.05f;
    const float target = std::clamp(gamma_ + delta, 0.3f, 4.0f);
    pending_ = GammaRequest{action.request_id, target};
    delivered_ = false;
    result.state = psynet_ui::ActionResultState::Pending;
    return result;
}

std::optional<BloodlineMenu::GammaRequest> BloodlineMenu::take_gamma_request() {
    if (!pending_ || delivered_) return std::nullopt;
    delivered_ = true;
    return pending_;
}

bool BloodlineMenu::complete_gamma(std::uint64_t id, bool success, float observed) {
    if (!pending_ || pending_->id != id || !delivered_) return false;
    success = success && std::isfinite(observed) && observed >= 0.3f && observed <= 4.0f;
    psynet_ui::ActionStatus status;
    status.request_id = id;
    status.state = success ? psynet_ui::ActionResultState::Succeeded : psynet_ui::ActionResultState::Failed;
    status.message = success ? "Gamma updated." : "Gamma update failed.";
    if (success) gamma_ = observed;
    pending_.reset(); delivered_ = false;
    rebuild();
    snapshot_.action_updates = {status};
    menu_.sync_state(snapshot_, nullptr);
    snapshot_.action_updates.clear();
    return true;
}
