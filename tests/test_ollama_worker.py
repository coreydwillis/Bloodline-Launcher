import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("ollama_worker", ROOT / "tools/Ask-LocalModel.py")
worker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(worker)


class OllamaWorkerTests(unittest.TestCase):
    def test_cloud_model_rejected_before_network_access(self):
        result = subprocess.run([sys.executable, str(ROOT / "tools/Ask-LocalModel.py"),
                                 "--model", "example:cloud", "--task", "review",
                                 "--file", "launcher/adapter.py"], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("never a cloud model", result.stderr)

    def test_selected_files_stay_in_repository(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            repo = base / "repo"
            repo.mkdir()
            (repo / "ok.py").write_text("pass\n", encoding="utf-8")
            (base / "outside.py").write_text("secret\n", encoding="utf-8")
            (repo / ".hidden.py").write_text("secret\n", encoding="utf-8")
            with patch.object(worker, "ROOT", repo.resolve()):
                self.assertEqual(worker.selected_files(["ok.py"]), {"ok.py": "pass\n"})
                for name in ("../outside.py", ".hidden.py"):
                    with self.assertRaises(ValueError):
                        worker.selected_files([name])


if __name__ == "__main__":
    unittest.main()
