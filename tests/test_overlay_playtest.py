import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from launcher import fix_manager
from tools import overlay_playtest


class OverlayPlaytestTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.game, self.experiment = root / "game", root / "experiment"
        self.game.mkdir(); self.experiment.mkdir()
        exe = b"test executable"
        (self.game / "Bloodline.exe").write_bytes(exe)
        pin = patch.object(fix_manager, "POLISH_EXE_SHA256", hashlib.sha256(exe).hexdigest())
        pin.start(); self.addCleanup(pin.stop)
        files = {"dinput8.dll": b"proxy", "dinput8.ini": b"LoadDll=BloodlineOverlay.dll",
                 "BloodlineOverlay.dll": b"plugin"}
        record = {"experimental": True, "suiCommit": fix_manager.PORTABLE_SOURCE}
        for (name, data), key in zip(files.items(), ("dinput8Sha256", "iniSha256", "overlaySha256")):
            (self.experiment / name).write_bytes(data)
            record[key] = hashlib.sha256(data).hexdigest()
        (self.experiment / "overlay-experiment.json").write_text(json.dumps(record), encoding="utf-8")

    def test_stage_and_refuse_overwrite(self):
        overlay_playtest.stage(self.game, self.experiment)
        self.assertEqual((self.game / "BloodlineOverlay.dll").read_bytes(), b"plugin")
        self.assertTrue((self.game / "Bloodline.ini").is_file())
        with self.assertRaisesRegex(ValueError, "conflicting"):
            overlay_playtest.stage(self.game, self.experiment)

    def test_changed_build_is_rejected_before_writes(self):
        (self.experiment / "BloodlineOverlay.dll").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "verification"):
            overlay_playtest.stage(self.game, self.experiment)
        self.assertEqual(list(self.game.iterdir()), [self.game / "Bloodline.exe"])
