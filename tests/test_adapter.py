from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from launcher import adapter


class AdapterTests(unittest.TestCase):
    def call(self, hook, **kwargs):
        return adapter.handle(hook, {"protocolVersion": 1, "hook": hook, **kwargs})

    def test_missing_and_platform(self):
        self.assertEqual(self.call("verify_edition")["result"]["status"], "unsupported")
        self.assertFalse(self.call("build_launch_plan", platform="linux")["ok"])

    def test_unverified_install(self):
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / "Bloodline.exe"
            exe.write_bytes(b"test fixture")
            self.assertEqual(self.call("verify_edition", gameDir=folder)["result"]["status"], "unknown")
            plan = self.call("build_launch_plan", platform="windows", gameDir=folder)
            self.assertEqual(plan["result"]["executable"], str(exe.resolve()))
            self.assertEqual(exe.read_bytes(), b"test fixture")

    def test_protocol(self):
        self.assertFalse(adapter.handle("detect_game", {})["ok"])
        with patch.object(adapter.game_discovery, "registered_locations", return_value=[]), \
             patch.object(adapter, "standard_install_parent", side_effect=ValueError):
            self.assertEqual(self.call("detect_game")["result"]["candidates"], [])

    def test_bundled_portable_source_is_used_only_when_selected_source_is_empty(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            bundled = root / "resources" / "portable-sui"
            bundled.mkdir(parents=True)
            (bundled / "portable-build.json").write_text("{}", encoding="utf-8")
            with patch.object(adapter.sys, "frozen", True, create=True), \
                 patch.object(adapter.sys, "executable", str(root / "BloodlineAdapter.exe")), \
                 patch.object(adapter.game_process, "is_running", return_value=False), \
                 patch.object(adapter.fix_manager, "install") as install:
                base = {"payload": {"actionId": "install_portable_sui"}, "gameDir": "game", "dataDir": "data"}
                self.assertTrue(self.call("run_action", **base)["ok"])
                install.assert_called_once_with("game", str(bundled.resolve()), "data", portable=True)
                install.reset_mock()
                self.assertTrue(self.call("run_action", **base, settings={"fix_source": "custom"})["ok"])
                install.assert_called_once_with("game", "custom", "data", portable=True)

    def test_launch_warns_about_missing_x86_runtime(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "Bloodline.exe").write_bytes(b"fixture")
            with patch.object(adapter.fix_manager, "status", return_value="pinned"), \
                 patch.object(adapter.runtime_inspect, "missing_x86_vc_runtime", return_value=["VCRUNTIME140.dll"]):
                result = self.call("build_launch_plan", platform="windows", gameDir=folder)
            self.assertTrue(any("VCRUNTIME140.dll" in warning for warning in result["result"]["preflightWarnings"]))


if __name__ == "__main__":
    unittest.main()
