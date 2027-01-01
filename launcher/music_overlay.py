"""Reversible installation of the supplied, verified quieter-music patch."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import tempfile

if __package__:
    from . import fix_manager, save_backup, text_overlay
else:
    import fix_manager
    import save_backup
    import text_overlay

COUNT = 68
SOURCE_SHA = "e1bc05a54cc626635c7644903f50b6b427ffba53a8a0b2a8290399f6a7baa6c6"
ORIGINAL_SHA = "d4befc164083a35df6a2df16198daa259d871d6fc5dc2edb9c4c86c1e237e049"


def valid_path(name):
    if not isinstance(name, str) or "\\" in name or ":" in name:
        return False
    path = PurePosixPath(name)
    return (str(path) == name and len(path.parts) >= 2 and path.parts[0] == "Sounds"
            and all(part not in (".", "..") and re.fullmatch(r"[A-Za-z0-9_ .+\-]+", part)
                    and not part.endswith((" ", ".")) for part in path.parts)
            and path.suffix.casefold() == ".wav")


def checked(root, name):
    if not valid_path(name):
        raise ValueError("Invalid music patch path.")
    path = root
    for part in PurePosixPath(name).parts:
        path /= part
        if save_backup.linked(path):
            raise ValueError("Linked music paths are unsupported.")
    return path


def fingerprint(entries, field):
    h = hashlib.sha256()
    for entry in sorted(entries, key=lambda e: e["name"].casefold()):
        h.update(entry["name"].casefold().encode("utf-8") + b"\0" + bytes.fromhex(entry[field]))
    return h.hexdigest()


def plan(game_dir, source_dir):
    game = save_backup.game_root(game_dir)
    if fix_manager.edition(game / "Bloodline.exe") != "polish_1000000":
        raise ValueError("The music patch requires the verified Polish executable.")
    if not source_dir:
        raise ValueError("Select the Quieter music folder.")
    source = Path(source_dir)
    if (source / "Quieter music").is_dir():
        source /= "Quieter music"
    if save_backup.linked(source) or not source.is_dir():
        raise ValueError("The music source folder is unavailable.")
    source = source.resolve()
    entries, seen = [], set()
    def fail(error):
        raise error
    for folder, dirs, files in os.walk(source, followlinks=False, onerror=fail):
        base = Path(folder)
        if any(save_backup.linked(base / name) for name in dirs + files):
            raise ValueError("Linked music source files are unsupported.")
        for filename in files:
            path = base / filename
            name = path.relative_to(source).as_posix()
            if not valid_path(name) or name.casefold() in seen or not path.is_file():
                raise ValueError("The music source contains an unexpected file.")
            seen.add(name.casefold())
            target = checked(game, name)
            if not target.is_file():
                raise ValueError("A matching original music file is missing.")
            entries.append({"name": name, "original": save_backup.file_hash(target),
                            "installed": save_backup.file_hash(path)})
    if (len(entries) != COUNT or fingerprint(entries, "installed") != SOURCE_SHA
            or fingerprint(entries, "original") != ORIGINAL_SHA):
        raise ValueError("The music files do not match the inspected Polish patch and originals.")
    return game, source, sorted(entries, key=lambda e: e["name"].casefold())


def journal_path(game, data_dir):
    key = fix_manager.digest(str(game.resolve()).casefold().encode("utf-8"))
    return Path(data_dir) / "music-overlays" / (key + ".json")


def copy_verified(source, target, expected):
    fd, temp = tempfile.mkstemp(prefix=".bloodline-", dir=target.parent)
    try:
        os.close(fd)
        shutil.copyfile(source, temp)
        if save_backup.file_hash(Path(temp)) != expected:
            raise ValueError("A music file changed during the operation.")
        os.replace(temp, target)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def install(game_dir, source_dir, data_dir):
    if not data_dir:
        raise ValueError("Missing launcher data directory.")
    game, source, entries = plan(game_dir, source_dir)
    journal = journal_path(game, data_dir)
    if journal.exists():
        raise ValueError("A music patch record already exists.")
    blobs = journal.parent / "blobs"
    blobs.mkdir(parents=True, exist_ok=True)
    for entry in entries:
        original = checked(game, entry["name"])
        blob = blobs / entry["original"]
        if save_backup.linked(blob):
            raise ValueError("A music backup is linked.")
        if not blob.exists():
            copy_verified(original, blob, entry["original"])
        if save_backup.file_hash(blob) != entry["original"]:
            raise ValueError("A music backup failed verification.")
    record = {"version": 1, "game": str(game), "state": "installing", "files": entries}
    fix_manager.create_file(journal, json.dumps(record).encode("utf-8"))
    try:
        for entry in entries:
            target = checked(game, entry["name"])
            if save_backup.file_hash(target) != entry["original"]:
                raise ValueError("A game music file changed during installation.")
            copy_verified(checked(source, entry["name"]), target, entry["installed"])
        record["state"] = "installed"
        text_overlay.atomic_write(journal, json.dumps(record).encode("utf-8"))
    except Exception:
        recover(game, data_dir)
        raise
    return len(entries)


def read_record(game_dir, data_dir):
    game = save_backup.game_root(game_dir)
    if not data_dir or fix_manager.edition(game / "Bloodline.exe") != "polish_1000000":
        raise ValueError("Select the verified Polish game and launcher data directory.")
    journal = journal_path(game, data_dir)
    if not journal.is_file() or save_backup.linked(journal) or journal.stat().st_size > 100000:
        raise ValueError("No valid music patch record was found.")
    record = json.loads(journal.read_text(encoding="utf-8"))
    entries = record.get("files") if isinstance(record, dict) else None
    if (not isinstance(entries, list) or len(entries) != COUNT or record.get("version") != 1
            or record.get("game") != str(game) or record.get("state") not in ("installing", "installed", "removing")):
        raise ValueError("Invalid music patch record.")
    seen = set()
    for entry in entries:
        if (not isinstance(entry, dict) or not valid_path(entry.get("name"))
                or not fix_manager.is_sha256(entry.get("original"))
                or not fix_manager.is_sha256(entry.get("installed"))
                or entry["name"].casefold() in seen):
            raise ValueError("Invalid music patch entry.")
        seen.add(entry["name"].casefold())
    if fingerprint(entries, "original") != ORIGINAL_SHA or fingerprint(entries, "installed") != SOURCE_SHA:
        raise ValueError("The music patch record does not match the inspected files.")
    return game, journal, record


def recover(game_dir, data_dir):
    game, journal, record = read_record(game_dir, data_dir)
    if record["state"] not in ("installing", "removing"):
        raise ValueError("The patch is installed. Use Restore original music.")
    restore = []
    for entry in record["files"]:
        target = checked(game, entry["name"])
        blob = journal.parent / "blobs" / entry["original"]
        if save_backup.linked(blob) or not blob.is_file() or save_backup.file_hash(blob) != entry["original"]:
            raise ValueError("A music backup is missing or changed.")
        if not target.is_file():
            raise ValueError("A game music file is missing.")
        current = save_backup.file_hash(target)
        if current not in (entry["original"], entry["installed"]):
            raise ValueError("A game music file changed. It was left untouched.")
        if current != entry["original"]:
            restore.append((target, blob, entry))
    for target, blob, entry in restore:
        checked(game, entry["name"])
        if save_backup.file_hash(target) != entry["installed"]:
            raise ValueError("A game music file changed during recovery.")
        copy_verified(blob, target, entry["original"])
    journal.unlink()
    return len(restore)


def remove(game_dir, data_dir):
    game, journal, record = read_record(game_dir, data_dir)
    if record["state"] != "installed":
        raise ValueError("An interrupted music operation exists. Use Recover music.")
    record["state"] = "removing"
    text_overlay.atomic_write(journal, json.dumps(record).encode("utf-8"))
    return recover(game, data_dir)
