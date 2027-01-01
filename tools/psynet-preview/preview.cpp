// Headless contract test for the prospective Bloodline in-game UI.
#include "psynet_ui/layout.h"
#include "psynet_ui/quick_menu.h"
#include "psynet_ui/theme.h"

#include <iostream>

int main()
{
    psynet_ui::OverlayHostSnapshot snapshot;
    psynet_ui::MenuTab compatibility;
    compatibility.id = "compatibility";
    compatibility.label = "Compatibility";
    psynet_ui::MenuRow gamma;
    gamma.id = "gamma";
    gamma.label = "Gamma";
    gamma.description = "Adjust through the launcher until a game hook is verified.";
    gamma.disabled = true;
    gamma.disabled_reason = "In-game integration is not available.";
    compatibility.rows.push_back(gamma);
    snapshot.tabs.push_back(compatibility);

    auto options = psynet_ui::QuickMenuOptions::single_player();
    options.title_override = "Bloodline";
    psynet_ui::QuickMenuController menu;
    menu.set_options(options);
    menu.set_open(true);
    menu.sync_state(snapshot, nullptr);
    const auto tabs = menu.resolve_tabs(snapshot, nullptr);
    bool found_compatibility = false;
    for (const auto& tab : tabs) {
        if (tab.id == "room" || tab.id == "invite" || tab.id == "host") return 1;
        if (tab.id == "compatibility") found_compatibility = true;
    }
    const auto frame = menu.build_frame(snapshot, nullptr, 1280, 720);
    const auto list = psynet_ui::build_overlay_draw_list(frame, psynet_ui::default_theme());
    if (!found_compatibility || frame.quick_menu.title != "Bloodline" ||
        !frame.status_line.empty() || list.commands.empty()) return 1;
    std::cout << "Bloodline single-player UI contract passed. Draw commands: "
              << list.commands.size() << "\n";
    return 0;
}
