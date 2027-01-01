import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from launcher import fix_manager, text_overlay as overlay


class TextOverlayTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.game, self.source, self.data = root / "game", root / "source", root / "data"
        (self.game / "Czech").mkdir(parents=True)
        self.source.mkdir()
        (self.game / "Bloodline.exe").write_bytes(b"fixture")
        edition = patch.object(fix_manager, "POLISH_EXE_SHA256", hashlib.sha256(b"fixture").hexdigest())
        edition.start()
        self.addCleanup(edition.stop)
        self.originals = {"one.txt": b"original one", "two.txt": b"original two"}
        self.translations = {"one.txt": b"English one", "two.txt": b"English two"}
        for name in self.originals:
            (self.game / "Czech" / name).write_bytes(self.originals[name])
            (self.source / name).write_bytes(self.translations[name])
        (self.source / "voice.wav").write_bytes(b"excluded audio")
        h = hashlib.sha256()
        for name in sorted(self.translations):
            h.update(name.encode() + b"\0" + hashlib.sha256(self.translations[name]).digest())
        for key, value in (("TEXT_COUNT", 2), ("TEXT_FINGERPRINT", h.hexdigest())):
            p = patch.object(overlay, key, value)
            p.start()
            self.addCleanup(p.stop)

    def assert_originals(self):
        for name, data in self.originals.items():
            self.assertEqual((self.game / "Czech" / name).read_bytes(), data)

    def test_install_and_restore_text_only(self):
        self.assertEqual(overlay.install(self.game, self.source, self.data), 2)
        for name, data in self.translations.items():
            self.assertEqual((self.game / "Czech" / name).read_bytes(), data)
        self.assertFalse((self.game / "Czech" / "voice.wav").exists())
        with self.assertRaises(ValueError):
            overlay.recover(self.game, self.data)
        self.assertEqual(overlay.remove(self.game, self.data), 2)
        self.assert_originals()

    def test_reject_changed_source_and_missing_target(self):
        (self.source / "one.txt").write_bytes(b"unexpected")
        with self.assertRaises(ValueError):
            overlay.install(self.game, self.source, self.data)
        (self.source / "one.txt").write_bytes(self.translations["one.txt"])
        (self.game / "Czech" / "two.txt").unlink()
        with self.assertRaises(ValueError):
            overlay.install(self.game, self.source, self.data)
        self.assertEqual((self.game / "Czech" / "one.txt").read_bytes(), self.originals["one.txt"])

    def test_reject_unverified_game(self):
        (self.game / "Bloodline.exe").write_bytes(b"other edition")
        with self.assertRaisesRegex(ValueError, "verified Polish"):
            overlay.install(self.game, self.source, self.data)
        self.assert_originals()

    def test_changed_game_file_stops_restore(self):
        overlay.install(self.game, self.source, self.data)
        (self.game / "Czech" / "two.txt").write_bytes(b"user edit")
        with self.assertRaises(ValueError):
            overlay.remove(self.game, self.data)
        self.assertEqual((self.game / "Czech" / "one.txt").read_bytes(), self.translations["one.txt"])
        self.assertEqual((self.game / "Czech" / "two.txt").read_bytes(), b"user edit")

    def test_failed_install_rolls_back(self):
        write = overlay.atomic_write
        def fail_once(path, data):
            if path.name == "two.txt" and data == self.translations["two.txt"]:
                raise OSError("fixture failure")
            write(path, data)
        with patch.object(overlay, "atomic_write", side_effect=fail_once):
            with self.assertRaises(OSError):
                overlay.install(self.game, self.source, self.data)
        self.assert_originals()
        self.assertFalse(overlay.journal_path(self.game, self.data).exists())

    def test_interrupted_install_recovery(self):
        overlay.install(self.game, self.source, self.data)
        journal = overlay.journal_path(self.game, self.data)
        record = json.loads(journal.read_text(encoding="utf-8"))
        record["state"] = "installing"
        journal.write_text(json.dumps(record), encoding="utf-8")
        (self.game / "Czech" / "two.txt").write_bytes(self.originals["two.txt"])
        self.assertEqual(overlay.recover(self.game, self.data), 1)
        self.assert_originals()


if __name__ == "__main__":
    unittest.main()
