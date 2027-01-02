"""Install the pinned, user-supplied Sui's Fix proxy without overwriting mods."""
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

if __package__:
    from . import sui_config
else:
    import sui_config

SUI_DLL_SHA256 = "475865a8396856802e1bedee528486fbc88d0abc3d9aa35d2cd6bf47dc647b01"
SUI_INI_SHA256 = "4225caaafeb3eaefa6f0680de7fd2b5dff9b66583673c0160533299099b9addf"
POLISH_EXE_SHA256 = "d2ce3c0bb2b3efa69852ab0a0d237fd159f999cd24a5b71aa0aad4a5ba6781a6"
PORTABLE_SOURCE = "cff765d67da3bcd66254a170c711d49001eb1fd7"
PORTABLE_PATCH = "0e534cdf24508c62605fb2435f098b9530b52fca76cafbfcf2bd6fee46e4deab"
PORTABLE_PATCHES = {PORTABLE_PATCH,
                    "8fe49e627478f77e1adad1bb9495f9ef36a811df22868c9e939226abe7f7d878",
                    "10d7733ed18c46b6eb8a481d1f88cf25f52b3fb87e9e731cf306c83727bfc73e",
                    "d5fb027d4caed7deedb4898c5c551a822515fc4d101ba7735302c75e3719d5be",
                    "6f0142a9f3b3929812f0f4346fe7120d0e1e77caf22b95cdf9b3fc9a4a86b774"}


def is_sha256(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def digest(data):
    return hashlib.sha256(data).hexdigest()


def edition(executable):
    if not executable:
        return None
    path = Path(executable)
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 67108864:
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return "polish_1000000" if h.hexdigest() == POLISH_EXE_SHA256 else None


def record_path(game, data_dir):
    key = digest(str(game.resolve()).casefold().encode("utf-8"))
    return Path(data_dir) / "managed-fixes" / (key + ".json")


def status(game_dir, data_dir=None):
    """Identify the pinned fix without modifying an installation."""
    if not game_dir:
        return "missing"
    game = Path(game_dir)
    dll, ini = game / "dinput8.dll", game / "dinput8.ini"
    if not dll.exists() and not ini.exists():
        return "missing"
    try:
        if data_dir and record_path(game, data_dir).is_file():
            _, _, metadata = read_record(game, data_dir)
            if metadata.get("version") == 2 and metadata["state"] == "installed":
                inspect_files(game, metadata, require_both=True)
                inspect_portable_ini(game, metadata, require=True)
                sui_config.load(game)
                return "portable"
        if (dll.is_symlink() or ini.is_symlink() or not dll.is_file()
                or dll.stat().st_size > 10485760
                or digest(dll.read_bytes()) != SUI_DLL_SHA256):
            return "unverified"
        sui_config.load(game)
    except (ValueError, OSError):
        return "unverified"
    return "pinned"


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


def portable_path_config(game):
    path = str(game)
    if any(c in path for c in "\r\n"):
        raise ValueError("The game path cannot contain line breaks.")
    try:
        encoded = path.encode("mbcs" if os.name == "nt" else "ascii")
    except UnicodeEncodeError as exc:
        raise ValueError("The game path must be representable in the Windows ANSI code page.") from exc
    if len(encoded) + len(b"\\Bloodline.ini") >= 260:
        raise ValueError("The game path is too long for the portable fix.")
    return b"[PATHS]\r\nWORK_DIR=" + encoded + b"\r\nRUN_DIR=" + encoded + b"\r\n"


def install(game_dir, source_dir, data_dir, portable=False):
    if not game_dir or not source_dir or not data_dir:
        raise ValueError("Select a game folder and a compatibility source folder first.")
    game, source = Path(game_dir).resolve(), Path(source_dir).resolve()
    executable = game / "Bloodline.exe"
    if not executable.is_file():
        raise ValueError("The selected game folder has no Bloodline.exe.")
    if edition(executable) != "polish_1000000":
        raise ValueError("These compatibility hooks are build-specific. The executable must match the inspected Polish release.")
    record = record_path(game, data_dir)
    if record.exists():
        raise ValueError("A managed fix record already exists. Remove it through the launcher first.")
    targets = [game / "dinput8.dll", game / "dinput8.ini"]
    if portable:
        targets.append(game / "Bloodline.ini")
    if any(p.exists() or p.is_symlink() for p in targets):
        raise ValueError("Existing dinput8 files conflict with this fix. They were left untouched.")
    sui_config.load(source)
    dll = (source / "dinput8.dll").read_bytes()
    ini = (source / "dinput8.ini").read_bytes()
    if portable:
        manifest = json.loads((source / "portable-build.json").read_text(encoding="utf-8"))
        if (not isinstance(manifest, dict) or manifest.get("sourceCommit") != PORTABLE_SOURCE
                or manifest.get("patchSha256") != PORTABLE_PATCH
                or manifest.get("dllSha256") != digest(dll)):
            raise ValueError("The portable build manifest does not match this build.")
    elif digest(dll) != SUI_DLL_SHA256:
        raise ValueError("The DLL does not match the verified compatibility build.")
    # Git may convert the text file to CRLF during checkout.
    if digest(ini.replace(b"\r\n", b"\n")) != SUI_INI_SHA256:
        raise ValueError("Use the verified dinput8.ini for installation.")
    metadata = {"version": 1, "game": str(game), "state": "installing",
                "dllSha256": digest(dll), "iniSha256": digest(ini)}
    contents = [dll, ini]
    if portable:
        path_ini = portable_path_config(game)
        contents.append(path_ini)
        metadata.update(version=2, patchSha256=PORTABLE_PATCH, bloodlineIniSha256=digest(path_ini))
    record.parent.mkdir(parents=True, exist_ok=True)
    create_file(record, json.dumps(metadata).encode("utf-8"))
    created = []
    try:
        for path, data in zip(targets, contents):
            create_file(path, data)
            created.append(path)
        metadata["state"] = "installed"
        write_record(record, metadata)
    except BaseException:
        for path in reversed(created):
            expected = digest(contents[targets.index(path)])
            if not path.is_file() or path.is_symlink() or digest(path.read_bytes()) != expected:
                raise ValueError("A fix file changed during installation. Use Recover fix.")
            path.unlink(missing_ok=True)
        record.unlink(missing_ok=True)
        raise


def adopt_exact_portable(game_dir, source_dir, data_dir):
    """Record exact bundled portable files when a launcher's data folder is new.

    This only adopts byte-for-byte files from the current verified package. It
    does not replace game files or claim modified/unknown compatibility files.
    """
    if not game_dir or not source_dir or not data_dir:
        return False
    game, source = Path(game_dir).resolve(), Path(source_dir).resolve()
    executable = game / "Bloodline.exe"
    if edition(executable) != "polish_1000000":
        return False
    record = record_path(game, data_dir)
    if record.exists() or record.is_symlink():
        return False
    created_record = False
    try:
        manifest = json.loads((source / "portable-build.json").read_text(encoding="utf-8"))
        dll, ini, path_ini = (game / "dinput8.dll", game / "dinput8.ini", game / "Bloodline.ini")
        source_dll = source / "dinput8.dll"
        source_ini = source / "dinput8.ini"
        if (not isinstance(manifest, dict)
                or manifest.get("sourceCommit") != PORTABLE_SOURCE
                or manifest.get("patchSha256") != PORTABLE_PATCH
                or not source_dll.is_file() or source_dll.is_symlink()
                or manifest.get("dllSha256") != digest(source_dll.read_bytes())
                or not source_ini.is_file() or source_ini.is_symlink()
                or digest(source_ini.read_bytes().replace(b"\r\n", b"\n")) != SUI_INI_SHA256):
            return False
        if any(not path.is_file() or path.is_symlink() for path in (dll, ini, path_ini)):
            return False
        if (digest(dll.read_bytes()) != manifest["dllSha256"]
                or path_ini.read_bytes() != portable_path_config(game)):
            return False
        # The DLL and path shim must be exact. The INI is user-editable, so
        # validate its known settings and record its current bytes instead of
        # rejecting legitimate launcher-managed settings changes.
        sui_config.load(game)
        metadata = {"version": 2, "game": str(game), "state": "installed",
                    "dllSha256": digest(dll.read_bytes()),
                    "iniSha256": digest(ini.read_bytes()),
                    "patchSha256": PORTABLE_PATCH,
                    "bloodlineIniSha256": digest(path_ini.read_bytes())}
        record.parent.mkdir(parents=True, exist_ok=True)
        create_file(record, json.dumps(metadata).encode("utf-8"))
        created_record = True
        if status(game, data_dir) == "portable":
            return True
    except (OSError, ValueError, TypeError, KeyError):
        pass
    try:
        if created_record and record.is_file() and not record.is_symlink():
            record.unlink()
    except OSError:
        pass
    return False


def read_record(game_dir, data_dir):
    if not game_dir or not data_dir:
        raise ValueError("Select a game folder first.")
    game = Path(game_dir).resolve()
    record = record_path(game, data_dir)
    if not record.is_file():
        raise ValueError("This launcher has no managed fix for the selected folder.")
    metadata = json.loads(record.read_text(encoding="utf-8"))
    if (not isinstance(metadata, dict) or metadata.get("version") not in (1, 2)
            or metadata.get("game") != str(game)
            or metadata.get("state") not in ("installing", "installed", "removing")
            or not is_sha256(metadata.get("dllSha256"))
            or not is_sha256(metadata.get("iniSha256"))
            or (metadata["version"] == 1 and metadata["dllSha256"] != SUI_DLL_SHA256)
            or (metadata["version"] == 2 and
                (metadata.get("patchSha256") not in PORTABLE_PATCHES or
                 not is_sha256(metadata.get("bloodlineIniSha256"))))):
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


def inspect_portable_ini(game, metadata, require):
    if metadata["version"] != 2:
        return None
    path = game / "Bloodline.ini"
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError("The portable path configuration is linked or invalid.")
    if not path.exists():
        if require:
            raise ValueError("The portable path configuration is missing.")
    elif digest(path.read_bytes()) != metadata["bloodlineIniSha256"]:
        raise ValueError("The portable path configuration changed. It was left untouched.")
    return path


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
    path_ini = inspect_portable_ini(game, metadata, require=False)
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
    if path_ini and path_ini.exists():
        inspect_portable_ini(game, metadata, require=True)
        path_ini.unlink()
    record.unlink()


def uninstall(game_dir, data_dir):
    game, record, metadata = read_record(game_dir, data_dir)
    if metadata["state"] != "installed":
        raise ValueError("An interrupted fix operation exists. Use Recover fix.")
    inspect_files(game, metadata, require_both=True)
    inspect_portable_ini(game, metadata, require=True)
    metadata["state"] = "removing"
    write_record(record, metadata)
    recover(game_dir, data_dir)


def upgrade_portable(game_dir, source_dir, data_dir):
    """Upgrade a previously managed portable proxy while preserving user config."""
    game, record, metadata = read_record(game_dir, data_dir)
    if metadata["state"] != "installed" or metadata.get("version") != 2:
        raise ValueError("The managed portable fix is not ready to upgrade.")
    if metadata.get("patchSha256") == PORTABLE_PATCH:
        return False
    if metadata.get("patchSha256") not in PORTABLE_PATCHES:
        raise ValueError("This portable fix version cannot be upgraded automatically.")
    inspect_files(game, metadata, require_both=True)
    inspect_portable_ini(game, metadata, require=True)
    sui_config.load(game)

    source = Path(source_dir)
    manifest = json.loads((source / "portable-build.json").read_text(encoding="utf-8"))
    dll = (source / "dinput8.dll").read_bytes()
    ini = (source / "dinput8.ini").read_bytes()
    if (not isinstance(manifest, dict) or manifest.get("sourceCommit") != PORTABLE_SOURCE
            or manifest.get("patchSha256") != PORTABLE_PATCH
            or manifest.get("dllSha256") != digest(dll)
            or digest(ini.replace(b"\r\n", b"\n")) != SUI_INI_SHA256):
        raise ValueError("The bundled portable upgrade does not match this launcher.")

    target = game / "dinput8.dll"
    old_dll = target.read_bytes()
    fd, temporary = tempfile.mkstemp(prefix=".bloodline-upgrade-", dir=game)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(dll)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
        try:
            if digest(target.read_bytes()) != digest(dll):
                raise ValueError("The upgraded proxy failed verification.")
            updated = dict(metadata, dllSha256=digest(dll), patchSha256=PORTABLE_PATCH)
            write_record(record, updated)
        except (OSError, ValueError):
            rollback_fd, rollback = tempfile.mkstemp(prefix=".bloodline-rollback-", dir=game)
            try:
                with os.fdopen(rollback_fd, "wb") as stream:
                    stream.write(old_dll)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(rollback, target)
            finally:
                if os.path.exists(rollback):
                    os.unlink(rollback)
            raise
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return True
