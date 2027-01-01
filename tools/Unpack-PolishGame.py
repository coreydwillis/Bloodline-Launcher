"""Extract the inspected Polish MSI cabinet to a new isolated game folder.

This does not run Windows Installer or any extracted program.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from launcher.iso_install import long_name, safe_name, file_map, fingerprint, extract_cabinet

from launcher.iso_install import CAB_SHA256, EXE_SHA256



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
