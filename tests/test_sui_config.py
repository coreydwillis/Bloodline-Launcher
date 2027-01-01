from pathlib import Path
import tempfile
import unittest

from launcher import adapter, sui_config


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

    def test_rejects_invalid_and_unrecognized(self):
        for key, value in [("sui.gamma", -1), ("sui.alt_tab", 1), ("unknown", True)]:
            with self.assertRaises(ValueError):
                sui_config.update(self.game, self.data, key, value)
        (self.game / "dinput8.dll").unlink()
        with self.assertRaises(ValueError):
            sui_config.update(self.game, self.data, "sui.gamma", 1.5)
        self.assertEqual(self.ini.read_bytes(), self.original)

    def test_adapter_round_trip(self):
        base = {"protocolVersion": 1, "gameDir": str(self.game), "dataDir": str(self.data)}
        result = adapter.handle("on_setting_changed", {
            **base, "hook": "on_setting_changed",
            "payload": {"settingKey": "sui.alt_tab", "value": False},
        })
        self.assertTrue(result["ok"])
        result = adapter.handle("read_settings", {**base, "hook": "read_settings"})
        self.assertFalse(result["result"]["settings"]["sui.alt_tab"])


if __name__ == "__main__":
    unittest.main()
