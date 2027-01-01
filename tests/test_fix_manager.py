from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch

from launcher import fix_manager, sui_config


class FixManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.game, self.source, self.data = root / "game", root / "source", root / "data"
        self.game.mkdir()
        self.source.mkdir()
        executable = b"test marker"
        (self.game / "Bloodline.exe").write_bytes(executable)
        edition = patch.object(fix_manager, "POLISH_EXE_SHA256", fix_manager.digest(executable))
        edition.start()
        self.addCleanup(edition.stop)
        self.dll = b"synthetic proxy"
        pin = patch.object(fix_manager, "SUI_DLL_SHA256", fix_manager.digest(self.dll))
        pin.start()
        self.addCleanup(pin.stop)
        self.ini = b"[MAIN]\n" + b"".join(
            name.encode() + b" = " + str(default).encode() + b"\n"
            for name, _, default in sui_config.SETTINGS.values()
        )
        (self.source / "dinput8.dll").write_bytes(self.dll)
        (self.source / "dinput8.ini").write_bytes(self.ini)

    def install_fixture(self):
        with patch.object(fix_manager, "SUI_DLL_SHA256", fix_manager.digest(self.dll)), \
             patch.object(fix_manager, "SUI_INI_SHA256", fix_manager.digest(self.ini)):
            fix_manager.install(self.game, self.source, self.data)

    def test_install_edit_remove(self):
        self.install_fixture()
        sui_config.update(self.game, self.data, "sui.gamma", 1.5)
        edited = (self.game / "dinput8.ini").read_bytes()
        fix_manager.uninstall(self.game, self.data)
        self.assertFalse((self.game / "dinput8.dll").exists())
        self.assertFalse((self.game / "dinput8.ini").exists())
        backups = list((self.data / "sui-config-backups").glob("*.ini"))
        self.assertIn(edited, [p.read_bytes() for p in backups])

    def test_reject_unknown_source_and_conflicts(self):
        with self.assertRaises(ValueError):
            fix_manager.install(self.game, self.source, self.data)
        target = self.game / "dinput8.dll"
        target.write_bytes(b"existing mod")
        with self.assertRaises(ValueError):
            self.install_fixture()
        self.assertEqual(target.read_bytes(), b"existing mod")

    def test_reject_unverified_game_build(self):
        (self.game / "Bloodline.exe").write_bytes(b"another edition")
        with self.assertRaisesRegex(ValueError, "build-specific"):
            self.install_fixture()
        self.assertFalse((self.game / "dinput8.dll").exists())

    def test_fix_status(self):
        self.assertEqual(fix_manager.status(self.game), "missing")
        self.install_fixture()
        self.assertEqual(fix_manager.status(self.game), "pinned")
        (self.game / "dinput8.dll").write_bytes(b"other proxy")
        self.assertEqual(fix_manager.status(self.game), "unverified")

    def test_crlf_checkout_is_accepted(self):
        (self.source / "dinput8.ini").write_bytes(self.ini.replace(b"\n", b"\r\n"))
        self.install_fixture()
        self.assertIn(b"\r\n", (self.game / "dinput8.ini").read_bytes())

    def test_changed_proxy_is_never_removed(self):
        self.install_fixture()
        target = self.game / "dinput8.dll"
        target.write_bytes(b"changed mod")
        with self.assertRaises(ValueError):
            fix_manager.uninstall(self.game, self.data)
        self.assertEqual(target.read_bytes(), b"changed mod")
        self.assertTrue((self.game / "dinput8.ini").exists())

    def test_interrupted_install_can_be_recovered(self):
        self.install_fixture()
        record = fix_manager.record_path(self.game, self.data)
        metadata = json.loads(record.read_text(encoding="utf-8"))
        metadata["state"] = "installing"
        fix_manager.write_record(record, metadata)
        (self.game / "dinput8.ini").unlink()
        fix_manager.recover(self.game, self.data)
        self.assertFalse((self.game / "dinput8.dll").exists())
        self.assertFalse(record.exists())

    def test_recovery_preserves_changed_files(self):
        self.install_fixture()
        record = fix_manager.record_path(self.game, self.data)
        metadata = json.loads(record.read_text(encoding="utf-8"))
        metadata["state"] = "installing"
        fix_manager.write_record(record, metadata)
        (self.game / "dinput8.ini").write_bytes(b"unexpected")
        with self.assertRaises(ValueError):
            fix_manager.recover(self.game, self.data)
        self.assertTrue((self.game / "dinput8.dll").exists())
        self.assertEqual((self.game / "dinput8.ini").read_bytes(), b"unexpected")


if __name__ == "__main__":
    unittest.main()
