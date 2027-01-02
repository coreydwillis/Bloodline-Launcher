import json
from pathlib import Path
import unittest

from launcher import adapter

ROOT = Path(__file__).resolve().parents[1]


class CompatibilityUiTests(unittest.TestCase):
    def test_fix_list_remains_visible_in_auto_and_manual_modes(self):
        manifest = json.loads((ROOT / "launcher/launcher.json").read_text(encoding="utf-8"))
        strings = json.loads((ROOT / "launcher/strings.json").read_text(encoding="utf-8"))["strings"]
        tab = next(t for t in manifest["tabs"] if t["id"] == "compat")
        section = next(s for s in tab["sections"] if s["id"] == "sui")
        controls = {c["id"]: c for c in section["controls"]}
        self.assertEqual(controls["apply_all_fixes"]["bind"]["settingKey"], "sui.apply_all")
        self.assertEqual(controls["apply_all_fixes"]["enabledWhen"],
                         {"setting": "compat_enabled", "equals": True})
        for name in ("required_path_fix", "safe_exit_fix", "camera_guard_fix",
                     "window_creation_fix", "aspect_fix", "gamma_fix"):
            self.assertEqual(controls[name]["type"], "info_row")
        optional = {c["bind"]["settingKey"] for c in controls.values()
                    if c.get("type") == "toggle" and c["id"] != "apply_all_fixes"}
        self.assertEqual(optional, set(adapter.OPTIONAL_COMPATIBILITY_FIXES))
        for control in controls.values():
            self.assertNotIn("visibleWhen", control)
            self.assertIn(control["titleKey"], strings)
            self.assertIn(control["subtitleKey"], strings)
            if control.get("type") == "toggle" and control["id"] != "apply_all_fixes":
                self.assertIn({"setting": "apply_all_fixes", "equals": False},
                              control["enabledWhen"]["all"])
                self.assertIn({"setting": "compat_enabled", "equals": True},
                              control["enabledWhen"]["all"])

    def test_mouse_timing_and_focus_gate_are_separate_in_native_patch(self):
        patch = (ROOT / "tools/portable-sui.patch").read_text(encoding="utf-8")
        self.assertIn("g_correctTiming = correctTiming", patch)
        self.assertIn("if (!g_correctTiming)", patch)
        self.assertIn("false), fixMouse);", patch)


if __name__ == "__main__":
    unittest.main()
