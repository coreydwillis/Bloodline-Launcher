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


def create_file(path, data):
    """Publish a complete file without replacing an existing destination."""
    fd, temp = tempfile.mkstemp(prefix=".bloodline-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        if os.name == "nt":
            os.rename(temp, path)
        else:
            os.link(temp, path)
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
    metadata = {"version": 1, "game": str(game), "state": "installing",
                "dllSha256": digest(dll), "iniSha256": digest(ini)}
    record.parent.mkdir(parents=True, exist_ok=True)
    create_file(record, json.dumps(metadata).encode("utf-8"))
    created = []
    try:
        for path, data in zip(targets, (dll, ini)):
            create_file(path, data)
            created.append(path)
        metadata["state"] = "installed"
        write_record(record, metadata)
    except BaseException:
        for path in reversed(created):
            expected = metadata["dllSha256"] if path == targets[0] else metadata["iniSha256"]
            if not path.is_file() or path.is_symlink() or digest(path.read_bytes()) != expected:
                raise ValueError("A fix file changed during installation. Use Recover fix.")
            path.unlink(missing_ok=True)
        record.unlink(missing_ok=True)
        raise


def read_record(game_dir, data_dir):
    if not game_dir or not data_dir:
        raise ValueError("Select a game folder first.")
    game = Path(game_dir).resolve()
    record = record_path(game, data_dir)
    if not record.is_file():
        raise ValueError("This launcher has no managed fix for the selected folder.")
    metadata = json.loads(record.read_text(encoding="utf-8"))
    if (not isinstance(metadata, dict) or metadata.get("version") != 1
            or metadata.get("game") != str(game)
            or metadata.get("state") not in ("installing", "installed", "removing")
            or metadata.get("dllSha256") != SUI_DLL_SHA256
            or not isinstance(metadata.get("iniSha256"), str)
            or len(metadata["iniSha256"]) != 64):
        raise ValueError("The managed fix record is invalid.")
    return game, record, metadata


def inspect_files(game, metadata, require_both):
    dll, ini = game / "dinput8.dll", game / "dinput8.ini"
    if any(p.is_symlink() or (p.exists() and not p.is_file()) for p in (dll, ini)):
        raise ValueError("Managed files are linked or invalid. Inspect them manually.")
    if require_both and not (dll.is_file() and ini.is_file()):
        raise ValueError("Managed files are missing. Inspect them manually.")
    if dll.exists() and digest(dll.read_bytes()) != metadata["dllSha256"]:
        raise ValueError("The proxy has changed. It was left untouched.")
    if ini.exists() and metadata["state"] == "installing" and digest(ini.read_bytes()) != metadata["iniSha256"]:
        raise ValueError("The incomplete configuration has changed. It was left untouched.")
    return dll, ini


def backup_config(config, data_dir):
    backup_dir = Path(data_dir) / "sui-config-backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / (digest(config) + ".ini")
    if not backup.exists():
        try:
            create_file(backup, config)
        except FileExistsError:
            pass
    if backup.read_bytes() != config:
        raise ValueError("Configuration backup failed verification.")


def recover(game_dir, data_dir):
    game, record, metadata = read_record(game_dir, data_dir)
    if metadata["state"] not in ("installing", "removing"):
        raise ValueError("The fix is installed. Use Remove launcher-managed fix.")
    dll, ini = inspect_files(game, metadata, require_both=False)
    if ini.exists():
        config = ini.read_bytes()
        backup_config(config, data_dir)
        if ini.read_bytes() != config:
            raise ValueError("The configuration changed during recovery.")
        ini.unlink()
    if dll.exists():
        if digest(dll.read_bytes()) != metadata["dllSha256"]:
            raise ValueError("The proxy changed during recovery.")
        dll.unlink()
    record.unlink()


def uninstall(game_dir, data_dir):
    game, record, metadata = read_record(game_dir, data_dir)
    if metadata["state"] != "installed":
        raise ValueError("An interrupted fix operation exists. Use Recover fix.")
    inspect_files(game, metadata, require_both=True)
    metadata["state"] = "removing"
    write_record(record, metadata)
    recover(game_dir, data_dir)
