"""Bounded discovery of candidate Bloodline media. Installation verifies hashes."""
import ctypes
import os
from pathlib import Path
import sys

if __package__:
    from . import iso_install
else:
    import iso_install


def optical_roots():
    if os.name != "nt":
        return []
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetLogicalDrives.restype = ctypes.c_uint32
    kernel.GetDriveTypeW.argtypes = [ctypes.c_wchar_p]
    kernel.GetDriveTypeW.restype = ctypes.c_uint32
    mask = kernel.GetLogicalDrives()
    return [Path(f"{chr(65 + i)}:\\") for i in range(26)
            if mask & (1 << i) and kernel.GetDriveTypeW(f"{chr(65 + i)}:\\") == 5]


def search_roots():
    home = Path.home()
    roots = [Path.cwd(), Path(sys.executable).resolve().parent if getattr(sys, "frozen", False)
             else Path(__file__).resolve().parents[1]]
    roots.extend(home / name for name in ("Downloads", "Desktop", "Documents"))
    one_drive = os.environ.get("OneDrive")
    if one_drive:
        roots.extend(Path(one_drive) / name for name in ("Desktop", "Documents"))
    return roots


def discover(roots=None, discs=None):
    """Find likely sources without recursively scanning drives or reading game payloads."""
    found, seen = [], set()

    def add(path):
        key = str(path.absolute()).casefold()
        if key not in seen:
            seen.add(key)
            found.append(str(path.absolute()))

    for root in optical_roots() if discs is None else discs:
        try:
            root = Path(root)
            if (root / "BLOODLIN.MSI").is_file() and (root / "DATA1.CAB").is_file():
                add(root / "BLOODLIN.MSI")
        except OSError:
            continue
    inspected = 0
    for root in search_roots() if roots is None else roots:
        try:
            for index, path in enumerate(Path(root).iterdir()):
                if index >= 500 or inspected >= 64:
                    break
                if path.suffix.casefold() != ".iso" or not path.is_file():
                    continue
                inspected += 1
                try:
                    members = iso_install.iso_root_files(path)
                    if "BLOODLIN.MSI" in members and "DATA1.CAB" in members:
                        add(path)
                except (OSError, ValueError, UnicodeError):
                    continue
        except OSError:
            continue
    return found
