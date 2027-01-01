import hashlib
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from launcher import adapter, iso_install


def make_iso(path, content=b"payload"):
    data = bytearray(20 * 2048)
    pvd = 16 * 2048
    data[pvd:pvd + 7] = b"\x01CD001\x01"
    struct.pack_into("<I", data, pvd + 158, 17)
    struct.pack_into("<I", data, pvd + 166, 2048)
    name = b"DATA1.CAB;1"
    length = 33 + len(name) + (len(name) % 2 == 0)
    start = 17 * 2048
    data[start] = length
    struct.pack_into("<I", data, start + 2, 18)
    struct.pack_into("<I", data, start + 10, len(content))
    data[start + 32] = len(name)
    data[start + 33:start + 33 + len(name)] = name
    data[18 * 2048:18 * 2048 + len(content)] = content
    path.write_bytes(data)


class IsoTests(unittest.TestCase):
    def test_read_and_verify_member(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            image = root / "test.iso"
            make_iso(image)
            member = iso_install.iso_root_files(image)["DATA1.CAB"]
            digest = hashlib.sha256(b"payload").hexdigest()
            iso_install.copy_verified_member(image, member, root / "cab", digest, 100)
            self.assertEqual((root / "cab").read_bytes(), b"payload")
            with self.assertRaises(ValueError):
                iso_install.copy_verified_member(image, member, root / "bad", "0" * 64, 100)
            with self.assertRaises(ValueError):
                iso_install.copy_verified_member(image, member, root / "large", digest, 1)

    def test_invalid_image_and_existing_destination(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            image = root / "bad.iso"
            image.write_bytes(b"invalid")
            with self.assertRaises(ValueError):
                iso_install.iso_root_files(image)
            (root / "Bloodline").mkdir()
            if iso_install.os.name == "nt":
                with self.assertRaisesRegex(ValueError, "already exists"):
                    iso_install.install_iso(image, root)

    def test_adapter_installs_and_reports_fix_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp) / "Programs"
            request = {"protocolVersion": 1, "hook": "run_action", "dataDir": str(Path(tmp) / "data"),
                       "settings": {"iso_source": "disc.iso", "iso_destination": "ignored"},
                       "payload": {"actionId": "install_iso"}}
            with patch.object(adapter.game_process, "require_stopped"), \
                 patch.object(adapter, "standard_install_parent", return_value=parent), \
                 patch.object(adapter.iso_install, "install_iso", return_value=parent / "Bloodline") as install, \
                 patch.object(adapter, "bundled_portable_source", return_value="bundle"), \
                 patch.object(adapter.fix_manager, "install", side_effect=ValueError("fixture")):
                result = adapter.handle("run_action", request)
                install.assert_called_once_with("disc.iso", parent)
                self.assertTrue(parent.is_dir())
                self.assertTrue(result["ok"])
                self.assertEqual(result["result"]["selectedGameDir"], str((parent / "Bloodline").resolve()))
                self.assertIn("Compatibility setup failed", result["result"]["message"])
