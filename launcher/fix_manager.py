"""Install the pinned, user-supplied Sui's Fix proxy without overwriting mods."""
import hashlib
import json
import os
from pathlib import Path
import tempfile

if __package__:
    from . import sui_config
else:
    import sui_config

SUI_DLL_SHA256 = "475865a8396856802e1bedee528486fbc88d0abc3d9aa35d2cd6bf47dc647b01"
SUI_INI_SHA256 = "4225caaafeb3eaefa6f0680de7fd2b5dff9b66583673c0160533299099b9addf"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def record_path(game, data_dir):
    key = digest(str(game.resolve()).casefold().encode("utf-8"))
    return Path(data_dir) / "managed-fixes" / (key + ".json")


def write_record(path, record):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(record, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def install(game_dir, source_dir, data_dir):
    if not game_dir or not source_dir or not data_dir:
        raise ValueError("Select a game folder and a Sui's Fix source folder first.")
    game, source = Path(game_dir).resolve(), Path(source_dir).resolve()
    if not (game / "Bloodline.exe").is_file():
        raise ValueError("The selected game folder has no Bloodline.exe.")
    record = record_path(game, data_dir)
    if record.exists():
        raise ValueError("A managed fix record already exists. Remove it through the launcher first.")
    targets = [game / "dinput8.dll", game / "dinput8.ini"]
    if any(p.exists() or p.is_symlink() for p in targets):
        raise ValueError("Existing dinput8 files conflict with this fix. They were left untouched.")
    sui_config.load(source)
    dll = (source / "dinput8.dll").read_bytes()
    ini = (source / "dinput8.ini").read_bytes()
    if digest(dll) != SUI_DLL_SHA256:
        raise ValueError("The DLL does not match the pinned upstream Sui's Fix build.")
    # Git may convert the text file to CRLF during checkout.
    if digest(ini.replace(b"\r\n", b"\n")) != SUI_INI_SHA256:
        raise ValueError("Use the original upstream dinput8.ini for installation.")
    created = []
    try:
        for path, data in zip(targets, (dll, ini)):
            with path.open("xb") as f:
                created.append(path)
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
        write_record(record, {"version": 1, "game": str(game), "dllSha256": digest(dll)})
    except BaseException:
        for path in reversed(created):
            path.unlink(missing_ok=True)
        raise


def uninstall(game_dir, data_dir):
    if not game_dir or not data_dir:
        raise ValueError("Select a game folder first.")
    game = Path(game_dir).resolve()
    record = record_path(game, data_dir)
    if not record.is_file():
        raise ValueError("This launcher has no managed fix for the selected folder.")
    metadata = json.loads(record.read_text(encoding="utf-8"))
    dll, ini = game / "dinput8.dll", game / "dinput8.ini"
    if metadata.get("version") != 1 or metadata.get("game") != str(game):
        raise ValueError("The managed fix record is invalid.")
    if dll.is_symlink() or ini.is_symlink() or not dll.is_file() or not ini.is_file():
        raise ValueError("Managed files are missing or linked. Inspect them manually.")
    if digest(dll.read_bytes()) != metadata.get("dllSha256"):
        raise ValueError("The proxy has changed. It was left untouched.")
    # Preserve the current configuration, including player edits, before removal.
    config = ini.read_bytes()
    backup_dir = Path(data_dir) / "sui-config-backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / (digest(config) + ".ini")
    if not backup.exists():
        with backup.open("xb") as f:
            f.write(config)
    if backup.read_bytes() != config:
        raise ValueError("Configuration backup failed verification.")
    ini.unlink()
    try:
        dll.unlink()
    except OSError:
        with ini.open("xb") as f:
            f.write(config)
        raise
    record.unlink()
