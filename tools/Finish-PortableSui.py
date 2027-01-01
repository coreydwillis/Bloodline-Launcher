"""Write provenance for an explicitly selected, locally built experimental proxy."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

source, output = map(Path, sys.argv[1:3])
patch = Path(__file__).with_name("portable-sui.patch").read_bytes().replace(b"\r\n", b"\n")
sha = lambda data: hashlib.sha256(data).hexdigest()
commit = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
if commit != "cff765d67da3bcd66254a170c711d49001eb1fd7":
    raise SystemExit("Unexpected Sui revision.")
if sha(patch) != "6f0142a9f3b3929812f0f4346fe7120d0e1e77caf22b95cdf9b3fc9a4a86b774":
    raise SystemExit("Unexpected portable patch.")
ini = (source / "Release" / "dinput8.ini").read_bytes()
if sha(ini.replace(b"\r\n", b"\n")) != "4225caaafeb3eaefa6f0680de7fd2b5dff9b66583673c0160533299099b9addf":
    raise SystemExit("Unexpected upstream configuration.")
(output / "dinput8.ini").write_bytes(ini)
curated = (Path(__file__).resolve().parents[1] / "integrations/sui/source-manifest.json").read_bytes()
manifest = {"sourceCommit": commit, "patchSha256": sha(patch),
            "curatedSourceSha256": sha(curated.replace(b"\r\n", b"\n")),
            "dllSha256": sha((output / "dinput8.dll").read_bytes())}
(output / "portable-build.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
