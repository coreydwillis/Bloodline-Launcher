import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class BrandingTests(unittest.TestCase):
    def test_launcher_surface_uses_product_language(self):
        strings = json.loads((ROOT / "launcher/strings.json").read_text(encoding="utf-8"))["strings"]
        manifest = json.loads((ROOT / "launcher/launcher.json").read_text(encoding="utf-8"))
        visible = list(strings.values())
        for tab in manifest.get("tabs", []):
            if tab.get("platformReason"):
                visible.append(tab["platformReason"])
            for section in tab.get("sections", []):
                for control in section.get("controls", []):
                    visible.extend(control.get("keywords", []))
        for text in visible:
            self.assertNotIn("sui", str(text).casefold())

    def test_credits_retain_compatibility_attribution(self):
        credits = (ROOT / "docs/credits.md").read_text(encoding="utf-8")
        self.assertIn("SuiMachine", credits)


if __name__ == "__main__":
    unittest.main()
