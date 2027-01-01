from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch

from launcher import fix_manager, music_overlay as music, save_backup


class MusicOverlayTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.game, self.source, self.data = root / "game", root / "Quieter music", root / "data"
        (self.game / "Sounds" / "Music").mkdir(parents=True)
        (self.source / "Sounds" / "Music").mkdir(parents=True)
        (self.game / "Bloodline.exe").write_bytes(b"fixture")
        self.names = ["Sounds/Music/one.wav", "Sounds/Music/two.wav"]
        originals, installed = [], []
        for name in self.names:
            (self.game / name).write_bytes(("original " + name).encode())
            (self.source / name).write_bytes(("quiet " + name).encode())
            originals.append({"name": name, "hash": save_backup.file_hash(self.game / name)})
            installed.append({"name": name, "hash": save_backup.file_hash(self.source / name)})
        for obj, key, value in (
            (fix_manager, "POLISH_EXE_SHA256", fix_manager.digest(b"fixture")),
            (music, "COUNT", 2),
            (music, "ORIGINAL_SHA", music.fingerprint(originals, "hash")),
            (music, "SOURCE_SHA", music.fingerprint(installed, "hash")),
        ):
            p = patch.object(obj, key, value)
            p.start()
            self.addCleanup(p.stop)

    def test_install_and_restore(self):
        self.assertEqual(music.install(self.game, self.source, self.data), 2)
        for name in self.names:
            self.assertEqual((self.game / name).read_bytes(), (self.source / name).read_bytes())
        self.assertEqual(music.remove(self.game, self.data), 2)
        for name in self.names:
            self.assertEqual((self.game / name).read_bytes(), ("original " + name).encode())

    def test_changed_files_are_preserved(self):
        music.install(self.game, self.source, self.data)
        changed = self.game / self.names[1]
        changed.write_bytes(b"user edit")
        with self.assertRaisesRegex(ValueError, "changed"):
            music.remove(self.game, self.data)
        self.assertEqual(changed.read_bytes(), b"user edit")
        self.assertEqual((self.game / self.names[0]).read_bytes(), (self.source / self.names[0]).read_bytes())

    def test_interrupted_install_recovers(self):
        music.install(self.game, self.source, self.data)
        journal = music.journal_path(self.game, self.data)
        record = json.loads(journal.read_text(encoding="utf-8"))
        record["state"] = "installing"
        journal.write_text(json.dumps(record), encoding="utf-8")
        self.assertEqual(music.recover(self.game, self.data), 2)
        self.assertFalse(journal.exists())

    def test_corrupt_backup_stops_restore(self):
        music.install(self.game, self.source, self.data)
        journal = music.journal_path(self.game, self.data)
        entry = json.loads(journal.read_text(encoding="utf-8"))["files"][0]
        (journal.parent / "blobs" / entry["original"]).write_bytes(b"corrupt")
        with self.assertRaisesRegex(ValueError, "backup"):
            music.remove(self.game, self.data)
        for name in self.names:
            self.assertEqual((self.game / name).read_bytes(), (self.source / name).read_bytes())

    def test_failed_install_rolls_back(self):
        copy = music.copy_verified
        def fail_once(source, target, expected):
            if target.resolve() == (self.game / self.names[1]).resolve():
                raise OSError("fixture failure")
            copy(source, target, expected)
        with patch.object(music, "copy_verified", side_effect=fail_once):
            with self.assertRaises(OSError):
                music.install(self.game, self.source, self.data)
        for name in self.names:
            self.assertEqual((self.game / name).read_bytes(), ("original " + name).encode())
        self.assertFalse(music.journal_path(self.game, self.data).exists())

    def test_reject_changed_source_and_paths(self):
        (self.source / self.names[0]).write_bytes(b"unexpected")
        with self.assertRaises(ValueError):
            music.install(self.game, self.source, self.data)
        for name in ("../outside.wav", "Sounds/../outside.wav", "Sounds/a.exe", r"Sounds\file.wav"):
            self.assertFalse(music.valid_path(name))


if __name__ == "__main__":
    unittest.main()
