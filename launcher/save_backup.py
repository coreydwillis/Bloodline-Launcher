"""Local snapshots of Bloodline saves and configuration files."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import tempfile
from datetime import datetime, timezone


CONFIGS = ("Default.cfe", "system.cfg")
MANIFEST = "snapshot.json"


def file_hash(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def linked(path):
    try:
        info = path.lstat()
        return stat.S_ISLNK(info.st_mode) or bool(
            getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))
    except FileNotFoundError:
        return False


def game_root(game_dir):
    if not game_dir:
        raise ValueError("Select a game folder first.")
    root = Path(game_dir).resolve()
    exe = root / "Bloodline.exe"
    if linked(exe) or not exe.is_file():
        raise ValueError("The selected folder must contain Bloodline.exe.")
    return root


def valid_name(name):
    if not isinstance(name, str) or not name or "\\" in name or ":" in name:
        return False
    p = PurePosixPath(name)
    if p.is_absolute() or str(p) != name or any(part in (".", "..") for part in p.parts):
        return False
    if any(any(ord(c) < 32 or c in '<>"|?*' for c in part) or part.endswith((" ", "."))
           for part in p.parts):
        return False
    reserved = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"}
    reserved.update(prefix + digit for prefix in ("COM", "LPT") for digit in "123456789¹²³")
    if any(part.split(".")[0].rstrip(" ").upper() in reserved for part in p.parts):
        return False
    return name in CONFIGS or (len(p.parts) >= 2 and p.parts[0] == "Save")


def checked_path(root, name):
    if not valid_name(name):
        raise ValueError("Invalid snapshot file path.")
    path = root
    for part in PurePosixPath(name).parts:
        path = path / part
        if linked(path):
            raise ValueError("Linked save or configuration paths are unsupported.")
    return path


def inventory(root):
    files = []
    for name in CONFIGS:
        path = checked_path(root, name)
        if path.exists():
            if not path.is_file():
                raise ValueError("A configuration path is not a file.")
            files.append(name)
    saves = root / "Save"
    if linked(saves) or (saves.exists() and not saves.is_dir()):
        raise ValueError("The save folder is linked or invalid.")
    if saves.is_dir():
        def fail(error):
            raise error
        for folder, dirs, names in os.walk(saves, followlinks=False, onerror=fail):
            parent = Path(folder)
            if any(linked(parent / name) for name in dirs + names):
                raise ValueError("Linked save files cannot be backed up.")
            for name in names:
                path = parent / name
                relative = path.relative_to(root).as_posix()
                if not valid_name(relative) or not path.is_file():
                    raise ValueError("An unsupported save path was found.")
                files.append(relative)
    if len(files) > 10000 or len({p.casefold() for p in files}) != len(files):
        raise ValueError("The save set is too large or contains duplicate paths.")
    return sorted(files, key=str.casefold)


def backup(game_dir, data_dir):
    root = game_root(game_dir)
    if not data_dir:
        raise ValueError("Missing launcher data directory.")
    destination = Path(data_dir).resolve() / "save-snapshots"
    if linked(destination):
        raise ValueError("The snapshot destination is linked.")
    destination = destination.resolve()
    if destination == root or root / "Save" in destination.parents or destination == root / "Save":
        raise ValueError("Store launcher data outside the game's save folder.")
    files = inventory(root)
    if not files:
        raise ValueError("No saves or configuration files were found.")
    destination.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-"),
                                   dir=destination))
    records = []
    try:
        for name in files:
            source = checked_path(root, name)
            target = checked_path(folder, name)
            target.parent.mkdir(parents=True, exist_ok=True)
            before = file_hash(source)
            shutil.copyfile(source, target)
            if file_hash(target) != before or file_hash(source) != before:
                raise ValueError("A game file changed during backup. Close the game and retry.")
            records.append({"path": name, "sha256": before})
        manifest = {"version": 1, "exeSha256": file_hash(root / "Bloodline.exe"), "files": records}
        serialized = json.dumps(manifest, indent=2)
        if len(serialized.encode("utf-8")) > 2_000_000:
            raise ValueError("The snapshot manifest is too large.")
        (folder / MANIFEST).write_text(serialized, encoding="utf-8")
    except BaseException:
        if folder.parent.resolve() == destination and not linked(folder):
            shutil.rmtree(folder)
        raise
    return folder


def read_snapshot(folder, root):
    if not folder:
        raise ValueError("Select a snapshot folder first.")
    folder = Path(folder).resolve()
    manifest_path = folder / MANIFEST
    if linked(manifest_path) or not manifest_path.is_file() or manifest_path.stat().st_size > 2_000_000:
        raise ValueError("The snapshot manifest is missing or invalid.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if (not isinstance(manifest, dict) or manifest.get("version") != 1
            or manifest.get("exeSha256") != file_hash(root / "Bloodline.exe")
            or not isinstance(manifest.get("files"), list) or not 0 < len(manifest["files"]) <= 10000):
        raise ValueError("The snapshot does not match this game executable.")
    entries, seen = [], set()
    for entry in manifest["files"]:
        if not isinstance(entry, dict):
            raise ValueError("Invalid snapshot entry.")
        name, sha = entry.get("path"), entry.get("sha256")
        if (not valid_name(name) or not isinstance(sha, str) or len(sha) != 64
                or any(c not in "0123456789abcdef" for c in sha) or name.casefold() in seen):
            raise ValueError("Invalid snapshot entry.")
        seen.add(name.casefold())
        source, target = checked_path(folder, name), checked_path(root, name)
        if not source.is_file() or file_hash(source) != sha:
            raise ValueError("A snapshot file is missing or changed.")
        if target.exists() and not target.is_file():
            raise ValueError("A restore target is not a file.")
        entries.append((name, source, target, sha))
    return entries


def restore(game_dir, snapshot_dir, data_dir):
    root = game_root(game_dir)
    if not data_dir:
        raise ValueError("Missing launcher data directory.")
    entries = read_snapshot(snapshot_dir, root)
    # Preserve the current state before any writes, including on partial failure.
    current = inventory(root)
    recovery = backup(root, data_dir) if current else None
    expected = {}
    if recovery:
        manifest = json.loads((recovery / MANIFEST).read_text(encoding="utf-8"))
        expected = {item["path"]: item["sha256"] for item in manifest["files"]}
    try:
        for name, source, target, sha in entries:
            checked_path(root, name)
            target.parent.mkdir(parents=True, exist_ok=True)
            fd, temp = tempfile.mkstemp(prefix=".bloodline-", dir=target.parent)
            try:
                os.close(fd)
                shutil.copyfile(source, temp)
                if file_hash(Path(temp)) != sha:
                    raise ValueError("A snapshot file changed during restore.")
                checked_path(root, name)
                if target.exists():
                    if not target.is_file() or expected.get(name) != file_hash(target):
                        raise ValueError("A game file changed during restore.")
                elif name in expected:
                    raise ValueError("A game file disappeared during restore.")
                os.replace(temp, target)
            finally:
                if os.path.exists(temp):
                    os.unlink(temp)
    except (OSError, ValueError) as exc:
        detail = f" Previous files are backed up at {recovery}." if recovery else ""
        raise ValueError("Restore stopped and may have applied some files." + detail) from exc
    return recovery
