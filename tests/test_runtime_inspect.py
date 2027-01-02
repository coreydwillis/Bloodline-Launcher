import json
from pathlib import Path
import struct
import tempfile
import unittest

from launcher import adapter, runtime_inspect


def sample_pe():
    data = bytearray(0x400)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 0x3c, 0x80)
    data[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<HH", data, 0x84, 0x14c, 1)
    struct.pack_into("<H", data, 0x94, 224)
    optional = 0x98
    struct.pack_into("<H", data, optional, 0x10b)
    struct.pack_into("<II", data, optional + 104, 0x1000, 40)
    struct.pack_into("<IIII", data, optional + 224 + 8, 0x200, 0x1000, 0x200, 0x200)
    struct.pack_into("<IIIII", data, 0x200, 1, 0, 0, 0x1050, 1)
    data[0x250:0x25d] = b"KERNEL32.dll\0"
    return data


class RuntimeInspectTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.game = self.root / "game"
        self.game.mkdir()
        self.exe = self.game / "Bloodline.exe"
        self.exe.write_bytes(sample_pe())

    def test_imports_and_report(self):
        self.assertEqual(runtime_inspect.imports(self.exe), (0x14c, ["KERNEL32.dll"]))
        result = adapter.handle("run_action", {
            "protocolVersion": 1, "hook": "run_action", "gameDir": str(self.game),
            "dataDir": str(self.root / "data"), "payload": {"actionId": "diagnose_game"}})
        self.assertTrue(result["ok"])
        report = next((self.root / "data/diagnostics").glob("*.json")).read_text(encoding="utf-8")
        self.assertNotIn(str(self.root), report)
        parsed = json.loads(report)
        self.assertEqual(parsed["files"]["Bloodline.exe"]["machine"], "0x14c")
        self.assertFalse(parsed["files"]["dinput8.dll"]["present"])

    def test_truncated_and_invalid_imports(self):
        for data in (b"MZ", sample_pe()[:0x220]):
            self.exe.write_bytes(data)
            with self.assertRaises(ValueError):
                runtime_inspect.imports(self.exe)
        data = sample_pe()
        struct.pack_into("<I", data, 0x20c, 0xffffffff)
        self.exe.write_bytes(data)
        with self.assertRaises(ValueError):
            runtime_inspect.imports(self.exe)
        self.assertEqual(runtime_inspect.inspect(self.game)["files"]["Bloodline.exe"]["inspection"], "unavailable")

    def test_x86_runtime_check_uses_game_and_wow64_folders(self):
        data = sample_pe()
        data[0x250:0x280] = b"VCRUNTIME140.dll\0".ljust(0x30, b"\0")
        (self.game / "dinput8.dll").write_bytes(data)
        windows = self.root / "windows"
        system = windows / "SysWOW64"
        system.mkdir(parents=True)
        self.assertEqual(runtime_inspect.missing_x86_vc_runtime(self.game, windows), ["VCRUNTIME140.dll"])
        (system / "VCRUNTIME140.dll").write_bytes(b"fixture")
        self.assertEqual(runtime_inspect.missing_x86_vc_runtime(self.game, windows), [])
        (system / "VCRUNTIME140.dll").unlink()
        (self.game / "VCRUNTIME140.dll").write_bytes(b"fixture")
        self.assertEqual(runtime_inspect.missing_x86_vc_runtime(self.game, windows), [])


    def test_path_and_sui_config_are_redacted(self):
        # Missing files
        rep = runtime_inspect.inspect(self.game)
        self.assertEqual(rep["pathConfig"], {"present": False})
        self.assertEqual(rep["suiConfig"], {"present": False, "dllPresent": False})

        # Matching Bloodline.ini
        (self.game / "Bloodline.ini").write_text(
            f"[PATHS]\r\nWORK_DIR={self.game}\r\nRUN_DIR={self.game}\r\n",
            encoding="ascii",
        )
        rep = runtime_inspect.inspect(self.game)
        self.assertEqual(rep["pathConfig"], {
            "present": True, "valid": True,
            "WORK_DIR": "matches_game_dir", "RUN_DIR": "matches_game_dir",
        })
        self.assertNotIn(str(self.root), json.dumps(rep))

        # Mismatched WORK_DIR must still redact raw paths
        (self.game / "Bloodline.ini").write_text(
            f"[PATHS]\r\nWORK_DIR={self.root / 'other'}\r\nRUN_DIR={self.game}\r\n",
            encoding="ascii",
        )
        rep = runtime_inspect.inspect(self.game)
        self.assertEqual(rep["pathConfig"]["WORK_DIR"], "mismatch")
        self.assertEqual(rep["pathConfig"]["RUN_DIR"], "matches_game_dir")
        self.assertNotIn(str(self.root), json.dumps(rep))

        # Missing RUN_DIR marks pathConfig invalid while preserving per-key status
        (self.game / "Bloodline.ini").write_text(
            f"[PATHS]\r\nWORK_DIR={self.game}\r\n",
            encoding="ascii",
        )
        rep = runtime_inspect.inspect(self.game)
        self.assertFalse(rep["pathConfig"]["valid"])
        self.assertEqual(rep["pathConfig"]["RUN_DIR"], "missing")

        # Valid dinput8.ini still parses when dinput8.dll is absent
        (self.game / "dinput8.ini").write_text(
            "[MAIN]\r\n"
            "Width=1920\r\nHeight=1080\r\n"
            "SuppressChangeDisplaySettings=1\r\nTryFixGarbageFolderCreation=1\r\n"
            "FixCameraRotationSpeed=1\r\nAllowAltTab=1\r\nCacheResourceLoading=1\r\n"
            "Gamma=1\r\nMouseSensitivity=1\r\n",
            encoding="ascii",
        )
        rep = runtime_inspect.inspect(self.game)
        self.assertTrue(rep["suiConfig"]["present"])
        self.assertTrue(rep["suiConfig"]["valid"])
        self.assertFalse(rep["suiConfig"]["dllPresent"])
        self.assertEqual(rep["suiConfig"]["settings"]["sui.width"], 1920)


if __name__ == "__main__":
    unittest.main()
