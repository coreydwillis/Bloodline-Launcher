"""Stage the credited, curated Sui source subset into a pinned checkout."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def stage(root, checkout):
    source = root / "integrations/sui"
    manifest = json.loads((source / "source-manifest.json").read_text(encoding="utf-8"))
    head = subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True).strip()
    if head != manifest["commit"]:
        raise ValueError("The Sui checkout does not match the credited revision.")
    entries = []
    for name, expected in manifest["files"].items():
        relative = Path(name)
        if (relative.is_absolute() or ".." in relative.parts or
                not (name in ("LICENSE.md", "Release/dinput8.ini") or
                     (len(relative.parts) == 2 and relative.parts[0] == "dinput8" and
                      relative.suffix in (".cpp", ".h", ".def", ".vcxproj")))):
            raise ValueError("Unexpected Sui source path.")
        data = (source / relative).read_bytes()
        if hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest() != expected:
            raise ValueError(f"Curated Sui source failed verification: {name}")
        entries.append((relative, data))
    for relative, data in entries:
        destination = checkout / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    args = parser.parse_args()
    stage(Path(__file__).resolve().parents[1], args.checkout)
