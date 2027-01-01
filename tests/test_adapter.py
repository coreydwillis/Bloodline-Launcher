import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location(
    "bloodline_adapter", Path(__file__).resolve().parents[1] / "launcher" / "adapter.py")
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)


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
        self.assertEqual(self.call("detect_game")["result"]["candidates"], [])


if __name__ == "__main__":
    unittest.main()
