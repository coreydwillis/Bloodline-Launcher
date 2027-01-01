"""Finish the separate experimental build. Never create a normal portable manifest."""
import hashlib
import json
from pathlib import Path
import shutil
import sys

source, output, plugin = map(Path, sys.argv[1:4])
ini = (source / "Release/dinput8.ini").read_text(encoding="utf-8-sig")
if ini.count("LoadDll=") != 1 or "LoadDll=\n" not in ini:
    raise SystemExit("Unexpected Sui LoadDll setting.")
ini = ini.replace("LoadDll=\n", "LoadDll=BloodlineOverlay.dll\n")
(output / "dinput8.ini").write_text(ini, encoding="utf-8")
shutil.copy2(plugin, output / "BloodlineOverlay.dll")
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
record = {"experimental": True, "suiCommit": "cff765d67da3bcd66254a170c711d49001eb1fd7",
          "dinput8Sha256": sha(output / "dinput8.dll"),
          "overlaySha256": sha(output / "BloodlineOverlay.dll"),
          "iniSha256": sha(output / "dinput8.ini")}
(output / "overlay-experiment.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
