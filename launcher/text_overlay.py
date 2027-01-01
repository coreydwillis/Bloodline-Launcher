"""Reversible text-only overlay for the supplied English subtitle set."""
import hashlib
import json
import os
from pathlib import Path
import tempfile

if __package__:
    from .fix_manager import create_file, edition
else:
    from fix_manager import create_file, edition

TEXT_FINGERPRINT = "deeb7759db9307b8ea91ecf46e84adaebaaf77bfa1e490f7e473985ba0a30f6e"
TEXT_COUNT = 185


def sha(data):
    return hashlib.sha256(data).hexdigest()


def atomic_write(path, data):
    fd, temp = tempfile.mkstemp(prefix=".bloodline-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def journal_path(game, data_dir):
    key = sha(str(game.resolve()).casefold().encode("utf-8"))
    return Path(data_dir) / "text-overlays" / (key + ".json")


def source_files(source_dir):
    if not source_dir:
        raise ValueError("Select the English subtitles folder first.")
    root = Path(source_dir)
    if (root / "Czech").is_dir():
        root = root / "Czech"
    if not root.is_dir() or root.is_symlink():
        raise ValueError("The subtitle source folder is unavailable.")
    files = sorted(
        (p for p in root.iterdir() if p.suffix.casefold() == ".txt"
         and p.name.casefold() != "debug.txt"),
        key=lambda p: p.name.casefold(),
    )
    if len(files) != TEXT_COUNT or len({p.name.casefold() for p in files}) != len(files):
        raise ValueError("The subtitle text set has an unexpected file count.")
    fingerprint = hashlib.sha256()
    result = {}
    for path in files:
        if not path.is_file() or path.is_symlink() or path.stat().st_size > 1048576:
            raise ValueError("The subtitle source contains an invalid file.")
        data = path.read_bytes()
        fingerprint.update(path.name.casefold().encode("utf-8") + b"\0" + hashlib.sha256(data).digest())
        result[path.name.casefold()] = data
    if fingerprint.hexdigest() != TEXT_FINGERPRINT:
        raise ValueError("The subtitle source does not match the inspected text set.")
    return result


def plan(game_dir, source_dir):
    if not game_dir:
        raise ValueError("Select an installed game folder first.")
    game = Path(game_dir).resolve()
    target = game / "Czech"
    if not (game / "Bloodline.exe").is_file() or not target.is_dir() or target.is_symlink():
        raise ValueError("The game folder must contain Bloodline.exe and a Czech directory.")
    if edition(game / "Bloodline.exe") != "polish_1000000":
        raise ValueError("The English overlay requires the verified Polish executable.")
    source = source_files(source_dir)
    names = {}
    for p in target.iterdir():
        name = p.name.casefold()
        if name in names:
            raise ValueError("The game text directory has duplicate names.")
        names[name] = p
    entries = []
    for name, translated in source.items():
        path = names.get(name)
        if path is None or path.is_symlink() or not path.is_file() or path.stat().st_size > 1048576:
            raise ValueError("The installed game is missing a matching text file: " + name)
        original = path.read_bytes()
        entries.append((path, original, translated))
    return game, entries


def install(game_dir, source_dir, data_dir):
    if not data_dir:
        raise ValueError("Missing launcher data directory.")
    game, entries = plan(game_dir, source_dir)
    journal = journal_path(game, data_dir)
    if journal.exists():
        raise ValueError("A translation record already exists. Remove or recover it first.")
    blobs = journal.parent / "blobs"
    blobs.mkdir(parents=True, exist_ok=True)
    records = []
    for path, original, translated in entries:
        original_hash = sha(original)
        blob = blobs / original_hash
        try:
            create_file(blob, original)
        except FileExistsError:
            pass
        if blob.is_symlink() or sha(blob.read_bytes()) != original_hash:
            raise ValueError("A text backup failed verification.")
        records.append({"name": path.name, "original": original_hash, "installed": sha(translated)})
    record = {"version": 1, "game": str(game), "state": "installing", "files": records}
    journal.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation prevents two installs from sharing a journal.
    create_file(journal, json.dumps(record).encode("utf-8"))
    try:
        for path, original, translated in entries:
            if path.is_symlink() or path.read_bytes() != original:
                raise ValueError("A game text file changed during installation.")
            atomic_write(path, translated)
        record["state"] = "installed"
        atomic_write(journal, json.dumps(record).encode("utf-8"))
    except Exception:
        try:
            recover(game_dir, data_dir)
        except Exception as recovery_error:
            raise ValueError("Installation stopped. Use Recover translation after inspecting the files.") from recovery_error
        raise
    return len(entries)


def read_record(game_dir, data_dir):
    if not game_dir or not data_dir:
        raise ValueError("Select a game folder first.")
    game = Path(game_dir).resolve()
    journal = journal_path(game, data_dir)
    if not journal.is_file():
        raise ValueError("No managed translation record exists for this game.")
    record = json.loads(journal.read_text(encoding="utf-8"))
    if (not isinstance(record, dict) or record.get("version") != 1
            or record.get("game") != str(game)
            or record.get("state") not in ("installing", "installed", "removing")
            or not isinstance(record.get("files"), list) or len(record["files"]) != TEXT_COUNT):
        raise ValueError("Invalid translation record.")
    names = set()
    for item in record["files"]:
        if not isinstance(item, dict) or not all(isinstance(item.get(k), str)
                                                 for k in ("name", "original", "installed")):
            raise ValueError("Invalid translation record entry.")
        name = item["name"]
        if (Path(name).name != name or "/" in name or "\\" in name or ":" in name
                or Path(name).suffix.casefold() != ".txt" or name.casefold() in names
                or any(len(h) != 64 or any(c not in "0123456789abcdef" for c in h)
                       for h in (item["original"], item["installed"]))):
            raise ValueError("Invalid translation record entry.")
        names.add(name.casefold())
    return game, journal, record


def recover(game_dir, data_dir):
    game, journal, record = read_record(game_dir, data_dir)
    if record["state"] not in ("installing", "removing"):
        raise ValueError("The translation is installed. Use Restore original text.")
    target = game / "Czech"
    if target.is_symlink() or not target.is_dir():
        raise ValueError("The game text directory is unavailable.")
    blobs = journal.parent / "blobs"
    restore = []
    for item in record.get("files", []):
        name, original, installed = item["name"], item["original"], item["installed"]
        if (Path(name).name != name or "/" in name or "\\" in name or ":" in name
                or Path(name).suffix.casefold() != ".txt"
                or any(len(h) != 64 or any(c not in "0123456789abcdef" for c in h)
                       for h in (original, installed))):
            raise ValueError("Invalid translation record entry.")
        path, blob = target / name, blobs / original
        if path.is_symlink() or not path.is_file() or blob.is_symlink() or not blob.is_file():
            raise ValueError("A text file or backup is missing. Recovery stopped.")
        current = sha(path.read_bytes())
        data = blob.read_bytes()
        if sha(data) != original or current not in (original, installed):
            raise ValueError("A text file or backup changed. Recovery stopped without overwriting it.")
        if current != original:
            restore.append((path, current, data))
    for path, expected, data in restore:
        if path.is_symlink() or sha(path.read_bytes()) != expected:
            raise ValueError("A text file changed during recovery.")
        atomic_write(path, data)
    journal.unlink()
    return len(restore)


def remove(game_dir, data_dir):
    _, journal, record = read_record(game_dir, data_dir)
    if record.get("state") != "installed":
        raise ValueError("An interrupted operation exists. Use Recover translation.")
    record["state"] = "removing"
    atomic_write(journal, json.dumps(record).encode("utf-8"))
    return recover(game_dir, data_dir)
