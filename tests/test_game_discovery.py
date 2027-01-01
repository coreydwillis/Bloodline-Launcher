from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from launcher import adapter, game_discovery


class DiscoveryTests(unittest.TestCase):
    def test_only_existing_absolute_installs_are_returned_once(self):
        with tempfile.TemporaryDirectory() as temp:
            game = Path(temp) / "Bloodline"
            game.mkdir()
            (game / "Bloodline.exe").write_bytes(b"fixture")
            locations = [(str(game), "windows-uninstall"), (str(game), "windows-app-path"),
                         (str(game / "missing"), "bad"), ("relative", "bad"),
                         (r"\\server\share", "bad"), ("", "bad")]
            found = game_discovery.candidates(locations)
            self.assertEqual(found, [{"path": str(game.resolve()), "source": "windows-uninstall",
                                      "label": "Bloodline"}])
            with patch.object(game_discovery, "registered_locations", return_value=locations), \
                 patch.object(adapter, "standard_install_parent", return_value=Path(temp) / "Programs"):
                result = adapter.handle("detect_game", {"protocolVersion": 1, "hook": "detect_game"})
            self.assertEqual(result["result"]["candidates"], found)

    def test_malformed_payload_is_a_structured_error(self):
        for key in ("settings", "payload"):
            result = adapter.handle("run_action", {"protocolVersion": 1, "hook": "run_action", key: []})
            self.assertFalse(result["ok"])
            self.assertEqual(result["error"]["code"], "invalid_request")


if __name__ == "__main__":
    unittest.main()
