import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("stage_sui", ROOT / "tools/Stage-SuiSources.py")
stage_sui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage_sui)


class SuiSourceTests(unittest.TestCase):
    def test_portable_exit_guard_is_narrowly_bound_to_verified_close_callback(self):
        patch = (ROOT / "tools/portable-sui.patch").read_bytes().replace(b"\r\n", b"\n")
        self.assertEqual(hashlib.sha256(patch).hexdigest(),
                         "0e534cdf24508c62605fb2435f098b9530b52fca76cafbfcf2bd6fee46e4deab")
        self.assertIn(b"0x005F1954", patch)
        self.assertIn(b"0x12174", patch)
        self.assertIn(b"ExitProcess(0)", patch)
        self.assertIn(b"0x005F1954", patch)
        self.assertIn(b"0x83, 0xEC, 0x0C", patch)
        self.assertIn(b"return false", patch)

    def test_curated_sources_match_manifest_and_exclude_assets(self):
        source = ROOT / "integrations/sui"
        manifest = json.loads((source / "source-manifest.json").read_text(encoding="utf-8"))
        for name, expected in manifest["files"].items():
            data = (source / name).read_bytes().replace(b"\r\n", b"\n")
            self.assertEqual(hashlib.sha256(data).hexdigest(), expected, name)
        config = (source / "Release/dinput8.ini").read_text(encoding="ascii")
        self.assertRegex(config, r"(?m)^FixCameraRotationSpeed\s*=\s*1\s*$")
        self.assertFalse(any(p.suffix.lower() in {".png", ".dll", ".pdb", ".exe"}
                             for p in source.rglob("*")))

    def test_staging_checks_revision_and_copies_only_listed_files(self):
        manifest = json.loads((ROOT / "integrations/sui/source-manifest.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            checkout = Path(tmp)
            with patch.object(stage_sui.subprocess, "check_output", return_value="wrong\n"):
                with self.assertRaises(ValueError):
                    stage_sui.stage(ROOT, checkout)
            self.assertEqual(list(checkout.iterdir()), [])
            with patch.object(stage_sui.subprocess, "check_output", return_value=manifest["commit"]):
                stage_sui.stage(ROOT, checkout)
            self.assertTrue((checkout / "dinput8/FixPaths.cpp").is_file())
            self.assertFalse((checkout / "wtf.png").exists())
