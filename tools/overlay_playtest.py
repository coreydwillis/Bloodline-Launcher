"""Prepare a new isolated Polish extraction for the experimental overlay. Never launches it."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from launcher import fix_manager


def stage(game, experiment):
    game, experiment = Path(game).resolve(), Path(experiment).resolve()
    if fix_manager.edition(game / "Bloodline.exe") != "polish_1000000":
        raise ValueError("The test copy must match the inspected Polish executable.")
    record = json.loads((experiment / "overlay-experiment.json").read_text(encoding="utf-8"))
    if record.get("experimental") is not True or record.get("suiCommit") != fix_manager.PORTABLE_SOURCE:
        raise ValueError("Unexpected overlay experiment provenance.")
    files = {}
    for name, key in (("dinput8.dll", "dinput8Sha256"), ("dinput8.ini", "iniSha256"),
                      ("BloodlineOverlay.dll", "overlaySha256")):
        data = (experiment / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != record.get(key):
            raise ValueError("An experimental build file failed verification.")
        files[name] = data
    if b"LoadDll=BloodlineOverlay.dll" not in files["dinput8.ini"]:
        raise ValueError("The experimental plugin is not configured.")
    files["Bloodline.ini"] = fix_manager.portable_path_config(game)
    if any((game / name).exists() or (game / name).is_symlink() for name in files):
        raise ValueError("The test folder already contains conflicting files. Nothing was replaced.")
    created = []
    try:
        for name, data in files.items():
            path = game / name
            fix_manager.create_file(path, data)
            created.append((path, data))
    except BaseException:
        for path, data in reversed(created):
            if path.is_file() and not path.is_symlink() and path.read_bytes() == data:
                path.unlink()
        raise


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("iso", "tables", "experiment", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    if a.output.exists() or a.output.is_symlink():
        p.error("Output must be a new folder.")
    output = a.output.resolve()
    subprocess.run([sys.executable, str(ROOT / "tools/Unpack-PolishGame.py"), "--iso", str(a.iso),
                    "--tables", str(a.tables), "--output", str(output), "--extract"], check=True)
    stage(output, a.experiment)
    print(f"Prepared isolated experimental copy at {output}. The game was not launched.")


if __name__ == "__main__":
    main()
