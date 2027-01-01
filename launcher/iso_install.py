"""Read-only ISO inspection and staged extraction for verified Polish media."""
import ctypes
from ctypes import wintypes
import hashlib
import os
from pathlib import Path
import shutil
import struct
import tempfile

MSI_SHA256 = "382db8c221c8529d4b55e563ec9164fbdecf2dff7410f737f8c74bbd8a8c6036"
CAB_SHA256 = "9b0965226b68e9d0217b5cf2ee7fe55cf4c1f4e01ccd9a50afc99da7a121b016"
EXE_SHA256 = "d2ce3c0bb2b3efa69852ab0a0d237fd159f999cd24a5b71aa0aad4a5ba6781a6"

def long_name(value):
    return value.split(":")[0].split("|")[-1]


def safe_name(name):
    stem = name.split(".")[0].rstrip(" ").upper()
    reserved = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"}
    reserved.update(prefix + digit for prefix in ("COM", "LPT") for digit in "123456789¹²³")
    if (not name or name in (".", "..") or any(c in name for c in '<>:"/\\|?*')
            or any(ord(c) < 32 for c in name) or name.endswith((" ", "."))
            or stem in reserved):
        raise ValueError("Unsafe MSI target name.")
    return name


def file_map(tables):
    directories = {r["Directory"]: r for r in tables["Directory"]}
    components = {r["Component"]: r["Directory_"] for r in tables["Component"]}
    cache = {"INSTALLDIR": ()}

    def relative(key, visiting=None):
        if key in cache:
            return cache[key]
        visiting = set() if visiting is None else visiting
        if key not in directories or key in visiting:
            return None
        visiting.add(key)
        row = directories[key]
        parent = relative(row["Directory_Parent"], visiting)
        if parent is None:
            return None
        name = long_name(row["DefaultDir"])
        value = parent if name in ("", ".") else parent + (safe_name(name),)
        cache[key] = value
        return value

    files, targets, skipped = {}, {}, 0
    for row in tables["File"]:
        folder = relative(components.get(row["Component_"]))
        if folder is None:
            skipped += 1
            continue
        parts = folder + (safe_name(long_name(row["FileName"])),)
        folded = "/".join(parts).casefold()
        size = int(row["FileSize"])
        if size < 0:
            raise ValueError("Invalid MSI file size.")
        if row["File"] in files:
            raise ValueError("Duplicate MSI file identifier.")
        if folded in targets:
            parts, previous_size = targets[folded]
            if previous_size != size:
                raise ValueError("Duplicate MSI targets have different sizes.")
        else:
            targets[folded] = (parts, size)
        files[row["File"]] = (parts, size)
    return files, skipped


def fingerprint(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_cabinet(cab, root, files, progress=None):
    class Info(ctypes.Structure):
        _fields_ = [("Name", wintypes.LPCWSTR), ("Size", wintypes.DWORD),
                    ("Error", wintypes.DWORD), ("Date", wintypes.WORD),
                    ("Time", wintypes.WORD), ("Attributes", wintypes.WORD),
                    ("Target", wintypes.WCHAR * 260)]

    callback_type = ctypes.WINFUNCTYPE(wintypes.UINT, ctypes.c_void_p, wintypes.UINT,
                                       ctypes.c_size_t, ctypes.c_size_t)
    api = ctypes.WinDLL("setupapi", use_last_error=True).SetupIterateCabinetW
    api.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, callback_type, ctypes.c_void_p]
    api.restype = wintypes.BOOL
    seen, errors = set(), []
    destinations, owners, duplicates = {}, {}, []
    for index, (key, (parts, size)) in enumerate(files.items()):
        folded = tuple(part.casefold() for part in parts)
        target = root.joinpath(*parts)
        if folded in owners:
            duplicate = root.parent / "duplicates" / str(index)
            destinations[key] = duplicate
            duplicates.append((target, duplicate))
        else:
            owners[folded] = key
            destinations[key] = target

    @callback_type
    def callback(context, notification, param1, param2):
        if notification == 0x13 and progress and len(seen) % 100 == 0:
            progress(0.35 + 0.53 * len(seen) / len(files),
                     f"Extracting game files ({len(seen):,} of {len(files):,})", "Extracting files")
        if notification == 0x11:
            try:
                info = ctypes.cast(param1, ctypes.POINTER(Info)).contents
                if info.Name not in files:
                    return 2
                parts, size = files[info.Name]
                target = destinations[info.Name]
                if len(str(target)) >= 260:
                    raise ValueError("The installation path exceeds the Windows cabinet extractor's path limit.")
                if info.Size != size:
                    raise ValueError("The cabinet file size does not match the MSI.")
                target.parent.mkdir(parents=True, exist_ok=True)
                info.Target = str(target)
                seen.add(info.Name)
                return 1
            except Exception as exc:
                errors.append(str(exc))
                return 0
        return 0

    if not api(str(cab), 0, callback, None):
        raise ctypes.WinError(ctypes.get_last_error())
    if errors or len(seen) != len(files):
        raise ValueError(f"Cabinet extraction incomplete: {len(seen)} of {len(files)}. {errors}")
    for parts, size in files.values():
        if root.joinpath(*parts).stat().st_size != size:
            raise ValueError("An extracted file has an unexpected size.")
    for original, duplicate in duplicates:
        if fingerprint(original) != fingerprint(duplicate):
            raise ValueError("Duplicate MSI targets contain different data.")


def iso_root_files(image):
    """Read the primary ISO 9660 root directory, using 2048-byte sectors."""
    size = image.stat().st_size
    with image.open("rb") as stream:
        stream.seek(16 * 2048)
        pvd = stream.read(2048)
        if len(pvd) != 2048 or pvd[:7] != b"\x01CD001\x01":
            raise ValueError("Select a 2048-byte ISO 9660 image.")
        block, length = struct.unpack_from("<I", pvd, 158)[0], struct.unpack_from("<I", pvd, 166)[0]
        if not 0 < length <= 16 * 1024 * 1024 or block * 2048 + length > size:
            raise ValueError("Invalid ISO root directory.")
        stream.seek(block * 2048)
        directory = stream.read(length)
    result = {}
    pos = 0
    while pos < len(directory):
        record_length = directory[pos]
        if not record_length:
            pos = (pos // 2048 + 1) * 2048
            continue
        if record_length < 34 or pos + record_length > len(directory) or pos % 2048 + record_length > 2048:
            raise ValueError("Invalid ISO directory record.")
        row = directory[pos:pos + record_length]
        name_length = row[32]
        if name_length > record_length - 33:
            raise ValueError("Invalid ISO filename.")
        if not row[25] & 2:
            name = row[33:33 + name_length].decode("ascii", errors="strict").split(";")[0].upper()
            if name in result:
                raise ValueError("Duplicate ISO root file.")
            extent, size = struct.unpack_from("<II", row, 2)[0], struct.unpack_from("<I", row, 10)[0]
            if extent * 2048 + size > image.stat().st_size:
                raise ValueError("ISO file extends beyond the image.")
            result[name] = (extent, size)
        pos += record_length
    return result


def copy_verified_member(image, entry, destination, expected, limit):
    extent, remaining = entry
    if remaining > limit:
        raise ValueError("ISO member exceeds the supported size.")
    digest = hashlib.sha256()
    with image.open("rb") as source, destination.open("xb") as output:
        source.seek(extent * 2048)
        while remaining:
            chunk = source.read(min(remaining, 1024 * 1024))
            if not chunk:
                raise ValueError("Truncated ISO member.")
            output.write(chunk)
            digest.update(chunk)
            remaining -= len(chunk)
    if digest.hexdigest() != expected:
        raise ValueError("The ISO does not match the verified Polish installer payload.")


def copy_verified_file(source, destination, expected, limit):
    if source.stat().st_size > limit:
        raise ValueError("Disc file exceeds the supported size.")
    digest = hashlib.sha256()
    with source.open("rb") as src, destination.open("xb") as dst:
        for chunk in iter(lambda: src.read(1024 * 1024), b""):
            digest.update(chunk)
            dst.write(chunk)
    if digest.hexdigest() != expected:
        raise ValueError("The disc does not match the verified Polish installer payload.")


def read_msi_tables(msi):
    """Read three MSI tables through Windows Installer's read-only database API."""
    if os.name != "nt":
        raise ValueError("ISO installation requires Windows.")
    api = ctypes.WinDLL("msi", use_last_error=True)
    handle = wintypes.UINT
    api.MsiOpenDatabaseW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.POINTER(handle)]
    api.MsiDatabaseOpenViewW.argtypes = [handle, wintypes.LPCWSTR, ctypes.POINTER(handle)]
    api.MsiViewExecute.argtypes = [handle, handle]
    api.MsiViewFetch.argtypes = [handle, ctypes.POINTER(handle)]
    api.MsiRecordGetStringW.argtypes = [handle, wintypes.UINT, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    api.MsiCloseHandle.argtypes = [handle]

    def check(code):
        if code:
            raise ValueError(f"Windows Installer database error {code}.")

    database = handle()
    check(api.MsiOpenDatabaseW(str(msi), None, ctypes.byref(database)))
    tables = {}
    try:
        for table, columns in {"Directory": ("Directory", "Directory_Parent", "DefaultDir"),
                               "Component": ("Component", "Directory_"),
                               "File": ("File", "FileName", "Component_", "FileSize")}.items():
            fields = ",".join("`" + column + "`" for column in columns)
            view = handle()
            check(api.MsiDatabaseOpenViewW(database, f"SELECT {fields} FROM `{table}`", ctypes.byref(view)))
            try:
                check(api.MsiViewExecute(view, 0))
                rows = []
                while True:
                    record = handle()
                    code = api.MsiViewFetch(view, ctypes.byref(record))
                    if code == 259:  # ERROR_NO_MORE_ITEMS
                        break
                    check(code)
                    try:
                        row = {}
                        for index, column in enumerate(columns, 1):
                            length = wintypes.DWORD(0)
                            code = api.MsiRecordGetStringW(record, index, None, ctypes.byref(length))
                            if code not in (0, 234):  # ERROR_MORE_DATA
                                check(code)
                            buffer = ctypes.create_unicode_buffer(length.value + 1)
                            length.value += 1
                            check(api.MsiRecordGetStringW(record, index, buffer, ctypes.byref(length)))
                            row[column] = buffer.value
                        rows.append(row)
                    finally:
                        api.MsiCloseHandle(record)
                tables[table] = rows
            finally:
                api.MsiCloseHandle(view)
    finally:
        api.MsiCloseHandle(database)
    return tables


def install_iso(image, parent, progress=None):
    """Publish a verified extraction into a new Bloodline folder on Windows."""
    if os.name != "nt":
        raise ValueError("ISO installation requires Windows.")
    if not image or not parent:
        raise ValueError("Select an ISO or mounted installer first.")
    if progress:
        progress(0.02, "Checking the selected installation media.", "Checking media")
    image, parent = Path(image).resolve(), Path(parent).resolve()
    if not image.is_file():
        raise ValueError("The selected installation media was not found.")
    if not parent.is_dir():
        raise ValueError("The standard installation folder is unavailable.")
    destination = parent / "Bloodline"
    if destination.exists() or destination.is_symlink():
        raise ValueError("The standard Bloodline folder already exists. Existing files were left untouched.")
    mounted = image.name.casefold() == "bloodlin.msi"
    members = None if mounted else iso_root_files(image)
    if not mounted and ("BLOODLIN.MSI" not in members or "DATA1.CAB" not in members):
        raise ValueError("This ISO does not contain the supported Polish installer payload.")
    # Keep the staging path short for SetupAPI's MAX_PATH-sized cabinet target.
    with tempfile.TemporaryDirectory(prefix="bl-", dir=parent) as temp:
        temp = Path(temp)
        msi, cab, game = temp / "BLOODLIN.MSI", temp / "DATA1.CAB", temp / "g"
        if mounted:
            copy_verified_file(image, msi, MSI_SHA256, 32 * 1024 * 1024)
            copy_verified_file(image.parent / "DATA1.CAB", cab, CAB_SHA256, 2 * 1024**3)
        else:
            copy_verified_member(image, members["BLOODLIN.MSI"], msi, MSI_SHA256, 32 * 1024 * 1024)
            copy_verified_member(image, members["DATA1.CAB"], cab, CAB_SHA256, 2 * 1024**3)
        if progress:
            progress(0.30, "Installer verified. Reading the file list.", "Reading installer")
        files, _ = file_map(read_msi_tables(msi))
        if not any(parts == ("Bloodline.exe",) for parts, _ in files.values()):
            raise ValueError("The MSI has no expected game executable.")
        required = sum(dict(files.values()).values())
        if shutil.disk_usage(parent).free < required + 64 * 1024 * 1024:
            raise ValueError("Insufficient free space for the extracted game.")
        game.mkdir()
        if progress:
            progress(0.35, "Extracting game files.", "Extracting files")
            extract_cabinet(cab, game, files, progress)
            progress(0.90, "Checking the executable and finalizing the install.", "Finalizing installation")
        else:
            extract_cabinet(cab, game, files)
        if fingerprint(game / "Bloodline.exe") != EXE_SHA256:
            raise ValueError("The extracted executable failed verification.")
        # Windows rename refuses an existing destination. The temporary directory
        # is on the same volume and is cleaned up on failure.
        os.rename(game, destination)
    return destination
