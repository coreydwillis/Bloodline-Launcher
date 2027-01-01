import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from launcher import adapter, iso_install, media_discovery


class MediaDiscoveryTests(unittest.TestCase):
    def test_candidates_are_bounded_and_deduplicated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            disc = root / "disc"
            disc.mkdir()
            (disc / "BLOODLIN.MSI").write_bytes(b"msi")
            (disc / "DATA1.CAB").write_bytes(b"cab")
            (root / "good.iso").touch()
            (root / "other.iso").touch()
            nested = root / "nested"
            nested.mkdir()
            (nested / "hidden.iso").touch()
            def inspect(path):
                return {"BLOODLIN.MSI": 1, "DATA1.CAB": 2} if path.name == "good.iso" else {}
            with patch.object(iso_install, "iso_root_files", side_effect=inspect):
                result = media_discovery.discover([root, root], [disc, disc])
            self.assertEqual(result, [str(disc / "BLOODLIN.MSI"), str(root / "good.iso")])

    def test_selection_and_rescan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "disc.iso"
            source.touch()
            base = {"protocolVersion": 1, "dataDir": str(root)}
            read = {**base, "hook": "read_settings", "payload": {"settingKeys": ["install.iso_source"]}}
            with patch.object(media_discovery, "discover", return_value=[str(source)]):
                self.assertEqual(adapter.handle("read_settings", read)["result"]["settings"]["install.iso_source"], str(source))
                change = {**base, "hook": "on_setting_changed", "payload": {"settingKey": "install.iso_source", "value": ""}}
                self.assertTrue(adapter.handle("on_setting_changed", change)["ok"])
                self.assertEqual(adapter.handle("read_settings", read)["result"]["settings"]["install.iso_source"], "")
                rescan = {**base, "hook": "run_action", "payload": {"actionId": "rescan_media"}}
                self.assertTrue(adapter.handle("run_action", rescan)["ok"])
                self.assertEqual(adapter.handle("read_settings", read)["result"]["settings"]["install.iso_source"], str(source))
            with patch.object(media_discovery, "discover", return_value=["a.iso", "b.iso"]):
                self.assertIn("2 candidate", adapter.handle("run_action", rescan)["result"]["message"])
                self.assertEqual(adapter.handle("read_settings", read)["result"]["settings"]["install.iso_source"], "")

    def test_mounted_file_hash_is_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "BLOODLIN.MSI"
            source.write_bytes(b"test")
            iso_install.copy_verified_file(source, root / "copy", hashlib.sha256(b"test").hexdigest(), 4)
            with self.assertRaises(ValueError):
                iso_install.copy_verified_file(source, root / "bad", "0" * 64, 4)
            with self.assertRaises(ValueError):
                iso_install.copy_verified_file(source, root / "large", "0" * 64, 3)

    @unittest.skipUnless(iso_install.os.name == "nt", "Windows installer path")
    def test_mounted_installer_stages_verified_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            media = root / "disc"
            media.mkdir()
            (media / "BLOODLIN.MSI").write_bytes(b"msi")
            (media / "DATA1.CAB").write_bytes(b"cab")
            def digest(data):
                return hashlib.sha256(data).hexdigest()
            def extract(cab, game, files):
                (game / "Bloodline.exe").write_bytes(b"exe")
            with patch.object(iso_install, "MSI_SHA256", digest(b"msi")), \
                 patch.object(iso_install, "CAB_SHA256", digest(b"cab")), \
                 patch.object(iso_install, "EXE_SHA256", digest(b"exe")), \
                 patch.object(iso_install, "read_msi_tables", return_value={}), \
                 patch.object(iso_install, "file_map", return_value=({"exe": (("Bloodline.exe",), 3)}, 0)), \
                 patch.object(iso_install, "extract_cabinet", side_effect=extract):
                destination = iso_install.install_iso(media / "BLOODLIN.MSI", root)
            self.assertEqual((destination / "Bloodline.exe").read_bytes(), b"exe")

    def test_recorded_install_is_discoverable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            game = root / "Bloodline"
            game.mkdir()
            (game / "Bloodline.exe").touch()
            adapter.fix_manager.write_record(root / "installed-game.json", {"path": str(game)})
            with patch.object(adapter.game_discovery, "registered_locations", return_value=[]), \
                 patch.object(adapter, "standard_install_parent", return_value=root / "Programs"):
                result = adapter.handle("detect_game", {"protocolVersion": 1, "hook": "detect_game", "dataDir": tmp})
            self.assertEqual(result["result"]["candidates"][0]["path"], str(game.resolve()))

    @unittest.skipUnless(os.name == "nt", "Windows Programs folder")
    def test_standard_parent_and_discovery(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"LOCALAPPDATA": tmp}):
            parent = Path(tmp) / "Programs"
            self.assertEqual(adapter.standard_install_parent(), parent)
            game = parent / "Bloodline"
            game.mkdir(parents=True)
            (game / "Bloodline.exe").touch()
            with patch.object(adapter.game_discovery, "registered_locations", return_value=[]):
                result = adapter.handle("detect_game", {"protocolVersion": 1, "hook": "detect_game"})
            self.assertEqual(result["result"]["candidates"][0]["path"], str(game.resolve()))

    def test_sensitivity_percent_conversion(self):
        base = {"protocolVersion": 1, "gameDir": "game", "dataDir": "data"}
        with patch.object(adapter, "require_verified_sui"), patch.object(adapter.game_process, "require_stopped"), \
             patch.object(adapter.sui_config, "update") as update:
            result = adapter.handle("on_setting_changed", {**base, "hook": "on_setting_changed",
                "payload": {"settingKey": "sui.mouse_percent", "value": 125}})
            self.assertTrue(result["ok"])
            update.assert_called_once_with("game", "data", "sui.sensitivity", 1.25)
        with patch.object(adapter, "require_verified_sui"), \
             patch.object(adapter.sui_config, "load", return_value=(None, None, {"sui.sensitivity": 1.25}, None)):
            result = adapter.handle("read_settings", {**base, "hook": "read_settings"})
            self.assertEqual(result["result"]["settings"]["sui.mouse_percent"], 125)
