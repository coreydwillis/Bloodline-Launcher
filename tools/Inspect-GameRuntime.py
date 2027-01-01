"""Inspect PE imports without executing the selected game or proxy."""
import argparse
import os
from pathlib import Path
import struct


def imports(path):
    data = path.read_bytes()
    if len(data) < 64 or data[:2] != b"MZ":
        raise ValueError("Not a PE executable.")
    pe = struct.unpack_from("<I", data, 0x3c)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        raise ValueError("Invalid PE signature.")
    machine, count = struct.unpack_from("<HH", data, pe + 4)
    optional_size = struct.unpack_from("<H", data, pe + 20)[0]
    optional = pe + 24
    magic = struct.unpack_from("<H", data, optional)[0]
    directory = optional + ({0x10b: 96, 0x20b: 112}.get(magic, 0))
    if directory == optional or optional_size < directory - optional + 16:
        raise ValueError("Unsupported PE optional header.")
    import_rva, import_size = struct.unpack_from("<II", data, directory + 8)
    sections = []
    for i in range(count):
        entry = optional + optional_size + 40 * i
        virtual_size, rva, raw_size, raw = struct.unpack_from("<IIII", data, entry + 8)
        sections.append((rva, max(virtual_size, raw_size), raw, raw_size))

    def offset(rva):
        for start, span, raw, raw_size in sections:
            if start <= rva < start + span and rva - start < raw_size:
                result = raw + rva - start
                if result < len(data):
                    return result
        raise ValueError("Import RVA is outside the file sections.")

    names = []
    if import_rva:
        start = offset(import_rva)
        for i in range(min(import_size // 20, 4096)):
            descriptor = struct.unpack_from("<IIIII", data, start + i * 20)
            if not any(descriptor):
                break
            name_start = offset(descriptor[3])
            end = data.find(b"\0", name_start, name_start + 512)
            if end < 0:
                raise ValueError("Invalid import name.")
            names.append(data[name_start:end].decode("ascii", errors="replace"))
    return machine, names


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    args = parser.parse_args()
    system = Path(os.environ.get("SystemRoot", r"C:\Windows"))
    system32 = system / "SysWOW64"
    if not system32.is_dir():
        system32 = system / "System32"
    for name in ("Bloodline.exe", "dinput8.dll"):
        file = args.game / name
        if not file.is_file():
            print(name, "not present")
            continue
        machine, dependencies = imports(file)
        print(f"{name}: machine {machine:#06x}")
        for dependency in dependencies:
            if dependency.lower().startswith(("api-ms-win-", "ext-ms-")):
                location = "Windows API set"
            elif (args.game / dependency).is_file():
                location = "game folder"
            elif (system32 / dependency).is_file():
                location = "Windows system folder"
            else:
                location = "not found in checked folders"
            print(f"  {dependency}: {location}")
    print("Static imports only. Runtime-loaded DLLs and search-path changes are not covered.")


if __name__ == "__main__":
    main()
