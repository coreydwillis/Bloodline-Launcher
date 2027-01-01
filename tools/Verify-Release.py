"""Exercise the frozen adapter without launching the game or changing an installation."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile


def main():
    p = argparse.ArgumentParser()
    p.add_argument("release", type=Path)
    a = p.parse_args()
    root = a.release.resolve()
    inventory = json.loads((root / "release-manifest.json").read_text(encoding="utf-8"))
    assert inventory["schemaVersion"] == 1
    files = {p.relative_to(root).as_posix(): p for p in root.rglob("*") if p.is_file()
             and p != root / "release-manifest.json"}
    assert set(files) == set(inventory["sha256"]), "Release file list differs from inventory"
    for name, path in files.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == inventory["sha256"][name], name
    portable = root / "resources/portable-sui"
    if portable.exists():
        provenance = json.loads((root / "notices/portable-sui/provenance.json").read_text(encoding="utf-8"))
        manifest = json.loads((portable / "portable-build.json").read_text(encoding="utf-8"))
        assert hashlib.sha256((portable / "dinput8.dll").read_bytes()).hexdigest() == manifest["dllSha256"] == provenance["dllSha256"]
        for name in ("Sui-LICENSE.md", "IniReader-LICENSE.txt", "Detours-LICENSE.md"):
            assert (root / "notices/portable-sui" / name).is_file()
    manifest = json.loads((root / "launcher.json").read_text(encoding="utf-8"))
    assert manifest["adapter"]["command"] == ["./BloodlineAdapter.exe"]
    with tempfile.TemporaryDirectory(prefix="bloodline-release-test-") as tmp:
        folder = Path(tmp)
        (folder / "Bloodline.exe").write_bytes(b"fixture, never executed")
        for hook in ("detect_game", "verify_edition", "build_launch_plan"):
            request = {"protocolVersion": 1, "hook": hook, "platform": "windows",
                       "gameDir": str(folder), "dataDir": str(folder / "data")}
            result = subprocess.run([str(root / "BloodlineAdapter.exe"), "--json", hook],
                                    input=json.dumps(request).encode(), capture_output=True,
                                    cwd=root, timeout=30, check=True)
            response = json.loads(result.stdout)
            assert response["ok"], response
            if hook == "build_launch_plan":
                assert Path(response["result"]["executable"]).resolve() == (folder / "Bloodline.exe").resolve()
            if hook == "verify_edition":
                assert response["result"]["status"] == "unknown"
        plan = folder / "plan.json"
        assert (root / "BloodlineLauncher.exe").is_file()
        subprocess.run([str(root / "BloodlineLauncher.exe"), "--play", "--dry-run",
                        "--game-dir", str(folder), "--data-dir", str(folder / "shell-data"),
                        "--launch-plan-out", str(plan)], cwd=root, timeout=45, check=True)
        launch = json.loads(plan.read_text(encoding="utf-8-sig"))
        assert Path(launch["executable"]).resolve() == (folder / "Bloodline.exe").resolve(), launch
    print("Frozen adapter and packaged shell protocol checks passed.")


if __name__ == "__main__":
    main()
