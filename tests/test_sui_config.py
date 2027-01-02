from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from launcher import adapter, fix_manager, sui_config


class SuiConfigTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.game = self.root / "game"
        self.game.mkdir()
        self.data = self.root / "data"
        self.ini = self.game / "dinput8.ini"
        self.original = (
            b"; fixture\r\n[MAIN]\r\n"
            + b"".join(name.encode() + b" = " + str(default).encode() + b" ; keep\r\n"
                       for name, _, default in sui_config.SETTINGS.values())
            + b"[OTHER]\r\nGamma = 8\r\n"
        )
        self.ini.write_bytes(self.original)
        (self.game / "dinput8.dll").write_bytes(b"fixture")

    def test_change_preserves_other_bytes_and_backs_up(self):
        sui_config.update(self.game, self.data, "sui.gamma", 1.5)
        _, _, values, _ = sui_config.load(self.game)
        self.assertEqual(values["sui.gamma"], 1.5)
        self.assertIn(b"[OTHER]\r\nGamma = 8\r\n", self.ini.read_bytes())
        self.assertIn(b" ; keep\r\n", self.ini.read_bytes())
        backups = list((self.data / "sui-config-backups").glob("*.ini"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_bytes(), self.original)

    def test_new_portable_options_default_on_and_are_added_to_main(self):
        original = (Path(__file__).resolve().parents[1] / "integrations/sui/Release/dinput8.ini").read_bytes()
        self.ini.write_bytes(original + b"\r\n[OTHER]\r\nBloodlineSafeExit=0\r\n")
        values = sui_config.load(self.game)[2]
        self.assertTrue(all(values[key] for key in sui_config.PORTABLE_OPTIONS))
        sui_config.update_many(self.game, self.data, {key: False for key in sui_config.PORTABLE_OPTIONS})
        values = sui_config.load(self.game)[2]
        self.assertTrue(all(not values[key] for key in sui_config.PORTABLE_OPTIONS))
        self.assertTrue(self.ini.read_bytes().endswith(b"[OTHER]\r\nBloodlineSafeExit=0\r\n"))
        sui_config.update(self.game, self.data, "sui.safe_exit", True)
        self.assertTrue(sui_config.load(self.game)[2]["sui.safe_exit"])

    def test_rejects_invalid_and_unrecognized(self):
        for key, value in [("sui.gamma", -1), ("sui.alt_tab", 1), ("unknown", True)]:
            with self.assertRaises(ValueError):
                sui_config.update(self.game, self.data, key, value)
        (self.game / "dinput8.dll").unlink()
        with self.assertRaises(ValueError):
            sui_config.update(self.game, self.data, "sui.gamma", 1.5)
        self.assertEqual(self.ini.read_bytes(), self.original)

    def test_preset_is_atomic_and_preserves_other_settings(self):
        sui_config.update(self.game, self.data, "sui.gamma", 1.5)
        previous = self.ini.read_bytes()
        with self.assertRaises(ValueError):
            sui_config.update_many(self.game, self.data, {"sui.width": 1024, "sui.height": -1})
        self.assertEqual(self.ini.read_bytes(), previous)
        sui_config.apply_preset(self.game, self.data, "classic")
        values = sui_config.load(self.game)[2]
        self.assertEqual((values["sui.width"], values["sui.height"], values["sui.gamma"]), (1024, 768, 1.5))
        self.assertIn(b" ; keep\r\n", self.ini.read_bytes())
        for preset, dimensions in (("wide_16_10", (1920, 1200)), ("ultrawide", (2560, 1080))):
            sui_config.apply_preset(self.game, self.data, preset)
            values = sui_config.load(self.game)[2]
            self.assertEqual((values["sui.width"], values["sui.height"]), dimensions)
            self.assertEqual(values["sui.gamma"], 1.5)
        sui_config.apply_preset(self.game, self.data, "defaults")
        self.assertEqual(sui_config.load(self.game)[2]["sui.gamma"], 1.0)
        self.assertIn(previous, [p.read_bytes() for p in (self.data / "sui-config-backups").glob("*.ini")])

    def test_adapter_round_trip(self):
        stopped = patch("launcher.game_process.is_running", return_value=False)
        stopped.start()
        self.addCleanup(stopped.stop)
        pin = patch.object(fix_manager, "SUI_DLL_SHA256", fix_manager.digest(b"fixture"))
        pin.start()
        self.addCleanup(pin.stop)
        base = {"protocolVersion": 1, "gameDir": str(self.game), "dataDir": str(self.data)}
        adapter.save_apply_all_fixes(base, False)
        result = adapter.handle("on_setting_changed", {
            **base, "hook": "on_setting_changed",
            "payload": {"settingKey": "sui.alt_tab", "value": False},
        })
        self.assertTrue(result["ok"])
        result = adapter.handle("read_settings", {**base, "hook": "read_settings"})
        self.assertFalse(result["result"]["settings"]["sui.alt_tab"])

    def test_adapter_preserves_unverified_proxy_and_config(self):
        stopped = patch("launcher.game_process.is_running", return_value=False)
        stopped.start()
        self.addCleanup(stopped.stop)
        base = {"protocolVersion": 1, "gameDir": str(self.game), "dataDir": str(self.data)}
        result = adapter.handle("read_settings", {**base, "hook": "read_settings"})
        self.assertEqual(result["result"]["settings"], {})
        result = adapter.handle("on_setting_changed", {
            **base, "hook": "on_setting_changed",
            "payload": {"settingKey": "sui.gamma", "value": 1.5}})
        self.assertFalse(result["ok"])
        result = adapter.handle("run_action", {
            **base, "hook": "run_action", "payload": {"actionId": "preset_classic"}})
        self.assertFalse(result["ok"])
        self.assertEqual(self.ini.read_bytes(), self.original)
        self.assertFalse(self.data.exists())


if __name__ == "__main__":
    unittest.main()
