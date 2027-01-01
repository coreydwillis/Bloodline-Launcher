from pathlib import Path
import runpy
import unittest

unpack = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/Unpack-PolishGame.py"))


class UnpackTests(unittest.TestCase):
    def setUp(self):
        self.tables = {
            "Directory": [
                {"Directory": "CZECH", "Directory_Parent": "INSTALLDIR", "DefaultDir": "CZECH|Czech"},
                {"Directory": "OTHER", "Directory_Parent": "TARGETDIR", "DefaultDir": "Other"},
            ],
            "Component": [
                {"Component": "A", "Directory_": "CZECH"},
                {"Component": "B", "Directory_": "OTHER"},
            ],
            "File": [
                {"File": "ONE", "FileName": "ONE.TXT|one.txt", "Component_": "A", "FileSize": "5"},
                {"File": "TWO", "FileName": "one.txt", "Component_": "A", "FileSize": "5"},
                {"File": "THREE", "FileName": "other.txt", "Component_": "B", "FileSize": "2"},
            ],
        }

    def test_mapping_and_duplicate_targets(self):
        files, skipped = unpack["file_map"](self.tables)
        self.assertEqual(files["ONE"], (("Czech", "one.txt"), 5))
        self.assertEqual(files["ONE"], files["TWO"])
        self.assertEqual(skipped, 1)

    def test_conflicting_duplicate(self):
        self.tables["File"][1]["FileSize"] = "6"
        with self.assertRaises(ValueError):
            unpack["file_map"](self.tables)

    def test_unsafe_names(self):
        for name in ("..", "a/b", "a\\b", "CON.txt", "a:", "trailing."):
            with self.assertRaises(ValueError):
                unpack["safe_name"](name)


if __name__ == "__main__":
    unittest.main()
