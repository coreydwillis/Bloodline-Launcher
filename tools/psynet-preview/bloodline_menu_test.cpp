#include "bloodline_menu.h"

#include <cmath>
#include <cstdio>
#include <limits>

int main() {
    using namespace psynet_ui;
    BloodlineMenu menu;
    ProcessedInput pick, down, lost;
    pick.triggered[static_cast<std::size_t>(UiAction::Pick)] = true;
    down.triggered[static_cast<std::size_t>(UiAction::Down)] = true;
    lost.stop_capture_reason_focus_or_menu = true;
    menu.set_open(true);
    menu.step(pick, false, 0.016f);
    if (menu.take_gamma_request()) return 1;
    menu.set_gamma(1.0f, true);
    auto action = menu.step(pick, false, 0.016f);
    if (!action.action_dispatched) return 2;
    auto request = menu.take_gamma_request();
    if (!request || std::fabs(request->value - 0.95f) > 0.001f || menu.take_gamma_request()) return 3;
    if (menu.complete_gamma(request->id + 1, true, 0.95f)) return 4;
    if (!menu.complete_gamma(request->id, true, 0.95f)) return 5;
    auto frame = menu.frame(1280, 720);
    if (!frame.quick_menu.open || frame.quick_menu.rows.empty() || frame.quick_menu.rows[0].value_text != "0.95") return 6;
    menu.step(down, false, 0.016f);
    menu.step(pick, false, 0.016f);
    request = menu.take_gamma_request();
    if (!request || std::fabs(request->value - 1.0f) > 0.001f || !menu.complete_gamma(request->id, false, 0)) return 7;
    menu.step(lost, false, 0.016f);
    if (menu.frame(1280, 720).quick_menu.open) return 8;
    menu.set_gamma(4.0f, true);
    menu.set_open(true);
    menu.step({}, false, 0.016f);
    if (menu.frame(1280, 720).quick_menu.selected_index == 0) menu.step(down, false, 0.016f);
    menu.step(pick, false, 0.016f);
    if (menu.take_gamma_request()) return 9;
    menu.set_gamma(std::numeric_limits<float>::quiet_NaN(), true);
    menu.step(pick, false, 0.016f);
    if (menu.take_gamma_request()) return 10;
    std::puts("Bloodline single-player menu bridge passed.");
    return 0;
}
