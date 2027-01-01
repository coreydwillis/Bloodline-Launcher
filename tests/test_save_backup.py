import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from launcher import adapter, save_backup


class SaveBackupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.game, self.data = self.root / "game", self.root / "data"
        (self.game / "Save" / "slot").mkdir(parents=True)
        (self.game / "Bloodline.exe").write_bytes(b"game fixture")
        (self.game / "Default.cfe").write_bytes(b"config")
        (self.game / "system.cfg").write_bytes(b"system")
        self.save = self.game / "Save" / "slot" / "data.sav"
        self.save.write_bytes(b"original")

    def test_restore_preserves_previous_and_extra_files(self):
        snapshot = save_backup.backup(self.game, self.data)
        self.save.write_bytes(b"new progress")
        extra = self.game / "Save" / "extra.sav"
        extra.write_bytes(b"extra")
        recovery = save_backup.restore(self.game, snapshot, self.data)
        self.assertEqual(self.save.read_bytes(), b"original")
        self.assertEqual(extra.read_bytes(), b"extra")
        self.assertEqual((recovery / "Save/slot/data.sav").read_bytes(), b"new progress")

    def test_corrupt_or_foreign_snapshot_does_not_write(self):
        snapshot = save_backup.backup(self.game, self.data)
        (snapshot / "Save/slot/data.sav").write_bytes(b"corrupt")
        self.save.write_bytes(b"current")
        with self.assertRaisesRegex(ValueError, "changed"):
            save_backup.restore(self.game, snapshot, self.data)
        self.assertEqual(self.save.read_bytes(), b"current")
        (self.game / "Bloodline.exe").write_bytes(b"other edition")
        with self.assertRaisesRegex(ValueError, "match"):
            save_backup.restore(self.game, snapshot, self.data)

    def test_rejects_path_traversal_and_reserved_names(self):
        for name in ("../other", "Save/../other", "Save//a", "Save/NUL.txt",
                     "C:/file", r"Save\file", "Bloodline.exe"):
            self.assertFalse(save_backup.valid_name(name), name)
        snapshot = save_backup.backup(self.game, self.data)
        manifest = snapshot / save_backup.MANIFEST
        record = json.loads(manifest.read_text(encoding="utf-8"))
        record["files"][0]["path"] = "Save/../../outside"
        manifest.write_text(json.dumps(record), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Invalid"):
            save_backup.restore(self.game, snapshot, self.data)

    def test_rejects_data_inside_save_folder(self):
        with self.assertRaises(ValueError):
            save_backup.backup(self.game, self.game / "Save" / "backups")

    def test_adapter_actions(self):
        stopped = patch("launcher.game_process.is_running", return_value=False)
        stopped.start()
        self.addCleanup(stopped.stop)
        base = {"protocolVersion": 1, "hook": "run_action", "gameDir": str(self.game),
                "dataDir": str(self.data)}
        result = adapter.handle("run_action", {**base, "payload": {"actionId": "backup_saves"}})
        self.assertTrue(result["ok"])
        snapshot = next((self.data / "save-snapshots").iterdir())
        self.save.write_bytes(b"changed")
        result = adapter.handle("run_action", {**base, "payload": {"actionId": "restore_saves"},
                                               "settings": {"snapshot_source": str(snapshot)}})
        self.assertTrue(result["ok"])
        self.assertEqual(self.save.read_bytes(), b"original")


if __name__ == "__main__":
    unittest.main()
