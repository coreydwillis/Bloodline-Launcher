"""Stage a locally built portable Sui proxy and its notices for a release."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys


def git(folder, *args):
    return subprocess.check_output(["git", "-C", str(folder), *args], text=True).strip()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    p = argparse.ArgumentParser()
    for name in ("root", "source", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    root = a.root.resolve()
    sys.path.insert(0, str(root))
    from launcher import fix_manager, runtime_inspect

    sui = root / "local-portable-src"
    ini_reader = sui / "externals/inireader"
    detours = root / "local-detours-src"
    revisions = {"sui": git(sui, "rev-parse", "HEAD"),
                 "iniReader": git(ini_reader, "rev-parse", "HEAD"),
                 "detours": git(detours, "rev-parse", "HEAD")}
    if revisions != {"sui": fix_manager.PORTABLE_SOURCE,
                     "iniReader": "85c2845b9dda0fa1f36612f8476d432dab1730d7",
                     "detours": "e4bfd6b03e50de46b47abfbd1e46b384f0c5f833"}:
        raise SystemExit("Unexpected portable Sui dependency revisions.")
    patch = root / "tools/portable-sui.patch"
    if sha(patch.read_bytes().replace(b"\r\n", b"\n")) != fix_manager.PORTABLE_PATCH:
        raise SystemExit("Unexpected portable Sui patch.")
    # The release source manifest is checked against the pinned revision, and
    # the build artifact carries the exact patch hash. Do not require a local
    # checkout to remain in a particular post-build working-tree state.
    source = a.source.resolve()
    manifest = json.loads((source / "portable-build.json").read_text(encoding="utf-8"))
    curated_hash = sha((root / "integrations/sui/source-manifest.json").read_bytes().replace(b"\r\n", b"\n"))
    dll = (source / "dinput8.dll").read_bytes()
    ini = (source / "dinput8.ini").read_bytes()
    mismatches = []
    if manifest.get("sourceCommit") != fix_manager.PORTABLE_SOURCE:
        mismatches.append("source revision")
    if manifest.get("patchSha256") != fix_manager.PORTABLE_PATCH:
        mismatches.append("patch hash")
    if manifest.get("curatedSourceSha256", curated_hash) != curated_hash:
        mismatches.append("curated source manifest")
    if manifest.get("dllSha256") != sha(dll):
        mismatches.append("DLL hash")
    if sha(ini.replace(b"\r\n", b"\n")) != fix_manager.SUI_INI_SHA256:
        mismatches.append("INI hash")
    if mismatches:
        raise SystemExit("Portable build provenance mismatch: " + ", ".join(mismatches) + ".")
    machine, imports = runtime_inspect.imports(source / "dinput8.dll")
    if machine != 0x14c:
        raise SystemExit("Portable proxy must be an x86 PE file.")
    fix_manager.sui_config.load(source)
    target = a.output / "resources/portable-sui"
    target.mkdir(parents=True, exist_ok=False)
    for name in ("dinput8.dll", "dinput8.ini", "portable-build.json"):
        shutil.copy2(source / name, target / name)
    notices = a.output / "notices/portable-sui"
    notices.mkdir(parents=True)
    for path, name in ((sui / "LICENSE.md", "Sui-LICENSE.md"),
                       (ini_reader / "LICENSE.txt", "IniReader-LICENSE.txt"),
                       (detours / "LICENSE.md", "Detours-LICENSE.md")):
        shutil.copy2(path, notices / name)
    (notices / "provenance.json").write_text(json.dumps({
        "revisions": revisions, "patchSha256": fix_manager.PORTABLE_PATCH,
        "curatedSourceSha256": manifest.get("curatedSourceSha256"),
        "dllSha256": sha(dll), "imports": imports,
        "description": "Experimental local-path modification of Sui's Fix.",
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
