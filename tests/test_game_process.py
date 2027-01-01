import unittest
from unittest.mock import patch

from launcher import adapter


class ProcessGuardTests(unittest.TestCase):
    @patch("launcher.game_process.is_running", return_value=True)
    def test_mutating_hooks_stop_before_accessing_files(self, _running):
        base = {"protocolVersion": 1, "gameDir": "unopened", "dataDir": "unopened"}
        result = adapter.handle("on_setting_changed", {**base, "hook": "on_setting_changed",
                                "payload": {"settingKey": "sui.gamma", "value": 1.5}})
        self.assertFalse(result["ok"])
        self.assertIn("Close Bloodline", result["error"]["fallbackMessage"])
        for action in ("install_sui", "remove_sui", "preset_classic", "backup_saves",
                       "restore_saves", "install_text", "recover_text", "install_music"):
            result = adapter.handle("run_action", {**base, "hook": "run_action",
                                    "payload": {"actionId": action}})
            self.assertFalse(result["ok"], action)
            self.assertIn("Close Bloodline", result["error"]["fallbackMessage"])


if __name__ == "__main__":
    unittest.main()
