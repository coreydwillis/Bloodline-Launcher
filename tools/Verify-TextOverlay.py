"""Test the overlay against a disposable extraction of the inspected Polish CAB."""
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from launcher import text_overlay

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--iso", type=Path, required=True)
parser.add_argument("--tables", type=Path, required=True)
parser.add_argument("--subtitles", type=Path, required=True)
parser.add_argument("--work-dir", type=Path)
args = parser.parse_args()
if sys.platform != "win32":
    parser.error("This test requires Windows SetupAPI.")
source = args.subtitles
names = text_overlay.source_files(source)
tables = json.loads(args.tables.read_text(encoding="utf-8-sig"))
dirs = {r["Directory"]: r for r in tables["Directory"]}
components = {r["Component"]: r["Directory_"] for r in tables["Component"]}

def long_name(name):
    return name.split(":")[0].split("|")[-1]

def relative(directory, seen=None):
    if directory == "INSTALLDIR":
        return Path()
    seen = set() if seen is None else seen
    if directory in seen or directory not in dirs:
        return None
    seen.add(directory)
    row = dirs[directory]
    parent = relative(row["Directory_Parent"], seen)
    if parent is None:
        return None
    name = long_name(row["DefaultDir"])
    return parent if name in (".", "") else parent / name

selected = {}
for row in tables["File"]:
    folder = relative(components.get(row["Component_"], ""))
    name = long_name(row["FileName"])
    if folder is not None and str(folder).casefold() == "czech" and name.casefold() in names:
        selected[row["File"]] = Path("Czech") / name
if len(selected) != len(names):
    raise ValueError("MSI paths do not cover the selected text files.")
executables = [row["File"] for row in tables["File"]
               if relative(components.get(row["Component_"], "")) == Path()
               and long_name(row["FileName"]).casefold() == "bloodline.exe"]
if len(executables) != 1:
    raise ValueError("The MSI must contain one game executable at INSTALLDIR.")
selected[executables[0]] = Path("Bloodline.exe")

class FileInCabinet(ctypes.Structure):
    _fields_ = [("NameInCabinet", wintypes.LPCWSTR), ("FileSize", wintypes.DWORD),
                ("Win32Error", wintypes.DWORD), ("DosDate", wintypes.WORD),
                ("DosTime", wintypes.WORD), ("DosAttribs", wintypes.WORD),
                ("FullTargetName", wintypes.WCHAR * 260)]

CALLBACK = ctypes.WINFUNCTYPE(wintypes.UINT, ctypes.c_void_p, wintypes.UINT,
                              ctypes.c_size_t, ctypes.c_size_t)
api = ctypes.WinDLL("setupapi", use_last_error=True).SetupIterateCabinetW
api.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, CALLBACK, ctypes.c_void_p]
api.restype = wintypes.BOOL

with tempfile.TemporaryDirectory(dir=args.work_dir) as temp:
    temp = Path(temp)
    game = temp / "game"
    target = game / "Czech"
    target.mkdir(parents=True)
    image = args.iso
    cab = temp / "DATA1.CAB"
    with image.open("rb") as f:
        f.seek(16 * 2048)
        pvd = f.read(2048)
        if pvd[:7] != b"\x01CD001\x01":
            raise ValueError("Expected a 2048-byte ISO 9660 primary volume descriptor.")
        block = struct.unpack_from("<I", pvd, 158)[0]
        size = struct.unpack_from("<I", pvd, 166)[0]
        f.seek(block * 2048)
        directory = f.read(size)
        pos = 0
        while pos < len(directory):
            length = directory[pos]
            if not length:
                pos = (pos // 2048 + 1) * 2048
                continue
            row = directory[pos:pos + length]
            name = row[33:33 + row[32]].decode("ascii", errors="replace").split(";")[0]
            if name == "DATA1.CAB":
                block = struct.unpack_from("<I", row, 2)[0]
                size = struct.unpack_from("<I", row, 10)[0]
                f.seek(block * 2048)
                with cab.open("xb") as out:
                    while size:
                        chunk = f.read(min(size, 1048576))
                        if not chunk:
                            raise EOFError()
                        out.write(chunk)
                        size -= len(chunk)
                break
            pos += length
    digest = hashlib.sha256()
    with cab.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            digest.update(chunk)
    if digest.hexdigest() != "9b0965226b68e9d0217b5cf2ee7fe55cf4c1f4e01ccd9a50afc99da7a121b016":
        raise ValueError("The CAB does not match the inspected Polish release.")
    errors, extracted = [], set()
    @CALLBACK
    def callback(context, notification, param1, param2):
        if notification == 0x11:
            try:
                info = ctypes.cast(param1, ctypes.POINTER(FileInCabinet)).contents
                key = info.NameInCabinet
                if key not in selected:
                    return 2
                path = str(game / selected[key])
                if len(path) >= 260:
                    raise ValueError("Target path exceeds Windows cabinet limit")
                info.FullTargetName = path
                extracted.add(key)
                return 1
            except Exception as exc:
                errors.append(str(exc))
                return 0
        return 0
    if not api(str(cab), 0, callback, None):
        raise ctypes.WinError(ctypes.get_last_error())
    if errors or len(extracted) != len(selected):
        raise ValueError(f"Cabinet extraction incomplete: {len(extracted)} of {len(selected)}. {errors}")
    originals = {p.name: p.read_bytes() for p in target.iterdir()}
    if text_overlay.install(game, source, temp / "data") != len(names):
        raise ValueError("Unexpected installation count.")
    if text_overlay.remove(game, temp / "data") != len(names):
        raise ValueError("Unexpected restoration count.")
    if originals != {p.name: p.read_bytes() for p in target.iterdir()}:
        raise ValueError("Restoration did not match the original text.")
    print("Verified install and byte-for-byte restore against", len(names), "original Polish text files.")
