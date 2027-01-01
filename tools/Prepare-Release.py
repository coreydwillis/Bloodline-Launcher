"""Assemble a Windows release from locally built components. No game files are copied."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import platform
import importlib.metadata
import subprocess


def main():
    p = argparse.ArgumentParser()
    for name in ("root", "framework", "adapter", "output", "shell"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--portable-sui", type=Path)
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=False)
    shutil.copytree(a.adapter, a.output, dirs_exist_ok=True)
    for name in ("launcher.json", "strings.json"):
        shutil.copy2(a.root / "launcher" / name, a.output / name)
    manifest = a.output / "launcher.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["adapter"]["command"] = ["./BloodlineAdapter.exe"]
    manifest.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    shutil.copy2(a.shell, a.output / "BloodlineLauncher.exe")
    shutil.copy2(a.framework / "core/std_controls.json", a.output)
    notices = a.output / "notices"
    notices.mkdir()
    for name in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
        shutil.copy2(a.framework / name, notices)
    shutil.copy2(Path(sys.base_prefix) / "LICENSE.txt", notices / "Python-LICENSE.txt")
    dist = importlib.metadata.distribution("pyinstaller")
    license_file = next(f for f in dist.files if str(f).endswith("licenses/COPYING.txt"))
    shutil.copy2(dist.locate_file(license_file), notices / "PyInstaller-COPYING.txt")
    shutil.copy2(a.root / "docs/release-usage.md", a.output / "README.md")
    shutil.copy2(a.root / "docs/updates.md", a.output / "updates.md")
    if a.portable_sui:
        subprocess.run([sys.executable, str(a.root / "tools/Bundle-PortableSui.py"),
                        "--root", str(a.root), "--source", str(a.portable_sui),
                        "--output", str(a.output)], check=True)
    hashes = {}
    for path in sorted(a.output.rglob("*")):
        if path.is_file():
            hashes[path.relative_to(a.output).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    inventory = {"schemaVersion": 1, "productVersion": data["product"]["version"],
                 "psylaunchRevision": "0655dec983cf2628c821ab587a3c37e7d24b4c30",
                 "pythonVersion": platform.python_version(), "architecture": platform.machine(),
                 "pyinstallerVersion": dist.version, "sha256": hashes}
    (a.output / "release-manifest.json").write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
