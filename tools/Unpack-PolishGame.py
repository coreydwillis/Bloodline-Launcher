"""Extract the inspected Polish MSI cabinet to a new isolated game folder.

This does not run Windows Installer or any extracted program.
"""
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import tempfile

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


def copy_cabinet(image, destination):
    with image.open("rb") as f:
        f.seek(16 * 2048)
        pvd = f.read(2048)
        if pvd[:7] != b"\x01CD001\x01":
            raise ValueError("Expected a 2048-byte ISO 9660 image.")
        f.seek(struct.unpack_from("<I", pvd, 158)[0] * 2048)
        directory = f.read(struct.unpack_from("<I", pvd, 166)[0])
        pos = 0
        while pos < len(directory):
            length = directory[pos]
            if not length:
                pos = (pos // 2048 + 1) * 2048
                continue
            row = directory[pos:pos + length]
            name = row[33:33 + row[32]].decode("ascii", errors="replace").split(";")[0]
            if name == "DATA1.CAB":
                f.seek(struct.unpack_from("<I", row, 2)[0] * 2048)
                remaining = struct.unpack_from("<I", row, 10)[0]
                digest = hashlib.sha256()
                with destination.open("xb") as out:
                    while remaining:
                        chunk = f.read(min(remaining, 1048576))
                        if not chunk:
                            raise EOFError("Truncated ISO.")
                        out.write(chunk)
                        digest.update(chunk)
                        remaining -= len(chunk)
                if digest.hexdigest() != CAB_SHA256:
                    raise ValueError("The cabinet does not match the inspected Polish release.")
                return
            pos += length
    raise ValueError("DATA1.CAB was not found.")


def fingerprint(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_cabinet(cab, root, files):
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
        if notification == 0x11:
            try:
                info = ctypes.cast(param1, ctypes.POINTER(Info)).contents
                if info.Name not in files:
                    return 2
                parts, size = files[info.Name]
                target = destinations[info.Name]
                if len(str(target)) >= 260 or info.Size != size:
                    raise ValueError("Cabinet size or target path is invalid.")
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iso", type=Path, required=True)
    parser.add_argument("--tables", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--extract", action="store_true", help="Create the output folder. Default is a plan.")
    args = parser.parse_args()
    tables = json.loads(args.tables.read_text(encoding="utf-8-sig"))
    files, skipped = file_map(tables)
    if not files or not any(parts == ("Bloodline.exe",) for parts, _ in files.values()):
        parser.error("The MSI metadata does not contain the expected game executable.")
    unique = {parts: size for parts, size in files.values()}
    print(f"{len(unique)} game files, {sum(unique.values())} bytes, "
          f"{len(files) - len(unique)} duplicate entries, {skipped} outside INSTALLDIR.")
    if not args.extract:
        print("Plan only. Use --extract and --output to create a new isolated folder.")
        return
    if sys.platform != "win32" or not args.output:
        parser.error("Extraction requires Windows and --output.")
    output = args.output.absolute()
    if output.exists() or output.is_symlink() or not output.parent.is_dir():
        parser.error("The output must be a new folder under an existing directory.")
    with tempfile.TemporaryDirectory(prefix="bloodline-", dir=output.parent) as temp:
        temp = Path(temp)
        cab, root = temp / "DATA1.CAB", temp / "game"
        root.mkdir()
        copy_cabinet(args.iso, cab)
        extract_cabinet(cab, root, files)
        if fingerprint(root / "Bloodline.exe") != EXE_SHA256:
            raise ValueError("The extracted executable does not match the inspected Polish build.")
        os.rename(root, output)
    print("Extracted game files. No installer or game executable was run.")


if __name__ == "__main__":
    main()
