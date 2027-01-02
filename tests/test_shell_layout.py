from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ShellLayoutTests(unittest.TestCase):
    def test_staged_layout_translates_content_coordinates_after_scrolling(self):
        source = (ROOT / "tools/Prepare-BrandedShell.py").read_text(encoding="utf-8")
        self.assertIn("int scrollY = page.AutoScrollPosition.Y;", source)
        self.assertIn("sec.Key.SetBounds(pad, y + scrollY", source)
        self.assertIn("card.Location = new Point(pad, y + scrollY)", source)
        self.assertIn("layout.replace(\", y,\", \", y + scrollY,\")", source)
        self.assertIn("first section displaced after scrolling", source)


if __name__ == "__main__":
    unittest.main()
