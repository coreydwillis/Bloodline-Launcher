import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


@unittest.skipUnless(os.name == "nt", "Windows shortcuts require Windows")
class GameShortcutTests(unittest.TestCase):
    def test_creates_without_launching_and_refuses_overwrite(self):
        shell = shutil.which("pwsh") or shutil.which("powershell")
        if not shell:
            self.skipTest("PowerShell is unavailable")
        script = Path(__file__).resolve().parents[1] / "tools/New-GameShortcut.ps1"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            game = root / "Game With Spaces"
            game.mkdir()
            (game / "Bloodline.exe").write_bytes(b"fixture, never executed")
            link = root / "Test.lnk"
            command = [shell, "-NoProfile", "-NonInteractive", "-File", str(script),
                       "-GameDir", str(game), "-ShortcutPath", str(link)]
            subprocess.run(command, capture_output=True, check=True, timeout=30)
            self.assertTrue(link.is_file())
            original = link.read_bytes()
            again = subprocess.run(command, capture_output=True, timeout=30)
            self.assertNotEqual(again.returncode, 0)
            self.assertEqual(link.read_bytes(), original)
