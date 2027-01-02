"""Read-only PE inspection and local diagnostics for Bloodline."""
import json
import os
from pathlib import Path
import re
import subprocess
import struct
import tempfile
import xml.etree.ElementTree as ET

if __package__:
    from . import fix_manager, save_backup, sui_config
else:
    import fix_manager
    import save_backup
    import sui_config


def imports(path):
    if path.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("PE file exceeds the inspection limit.")
    data = path.read_bytes()
    def unpack(fmt, offset):
        if offset < 0 or offset + struct.calcsize(fmt) > len(data):
            raise ValueError("Truncated PE file.")
        return struct.unpack_from(fmt, data, offset)
    if len(data) < 64 or data[:2] != b"MZ":
        raise ValueError("Not a PE executable.")
    pe, = unpack("<I", 0x3c)
    if data[pe:pe + 4] != b"PE\0\0":
        raise ValueError("Invalid PE signature.")
    machine, count = unpack("<HH", pe + 4)
    optional_size, = unpack("<H", pe + 20)
    optional = pe + 24
    magic, = unpack("<H", optional)
    directory_offset = {0x10b: 96, 0x20b: 112}.get(magic)
    if directory_offset is None or optional_size < directory_offset + 16 or count > 96:
        raise ValueError("Unsupported PE optional header.")
    import_rva, import_size = unpack("<II", optional + directory_offset + 8)
    sections = []
    for i in range(count):
        entry = optional + optional_size + 40 * i
        virtual_size, rva, raw_size, raw = unpack("<IIII", entry + 8)
        sections.append((rva, max(virtual_size, raw_size), raw, raw_size))
    def offset(rva, size=1):
        for start, span, raw, raw_size in sections:
            delta = rva - start
            if 0 <= delta and delta + size <= span and delta + size <= raw_size:
                result = raw + delta
                if result + size <= len(data):
                    return result
        raise ValueError("Import RVA is outside the file sections.")
    names = []
    if import_rva:
        for i in range(min(import_size // 20, 4096)):
            descriptor = unpack("<IIIII", offset(import_rva + i * 20, 20))
            if not any(descriptor):
                break
            start = offset(descriptor[3])
            end = data.find(b"\0", start, start + 512)
            if end < 0:
                raise ValueError("Invalid import name.")
            name = data[start:end].decode("ascii", errors="strict")
            if not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
                raise ValueError("Unsupported import name.")
            names.append(name)
    return machine, names


def missing_x86_vc_runtime(game_dir, windows_dir=None):
    """Find missing VC runtime imports in the game and Windows system folders."""
    root = Path(game_dir)
    dll = root / "dinput8.dll"
    if not dll.is_file() or save_backup.linked(dll):
        return []
    try:
        machine, names = imports(dll)
    except (ValueError, OSError, UnicodeError):
        return []
    if machine != 0x14c:
        return []
    windows = Path(windows_dir or os.environ.get("SystemRoot", r"C:\Windows"))
    system = windows / "SysWOW64"
    if not system.is_dir():
        system = windows / "System32"
    return [name for name in names if re.fullmatch(r"(?:msvcp|vcruntime|concrt)\d+[a-z0-9_]*\.dll", name, re.I)
            and not (root / name).is_file() and not (system / name).is_file()]


def inspect_path_config(game_dir):
    """Inspect game-local Bloodline.ini without exposing raw local paths."""
    root = Path(game_dir)
    ini = root / "Bloodline.ini"
    if not ini.is_file() or save_backup.linked(ini):
        return {"present": False}
    try:
        raw = ini.read_bytes()
        if len(raw) > 65536:
            return {"present": True, "valid": False, "reason": "oversized"}
        text = raw.decode("mbcs" if os.name == "nt" else "latin-1", errors="replace")
    except OSError:
        return {"present": True, "valid": False, "reason": "unreadable"}
    section = re.search(r"(?im)^\[PATHS\][^\r\n]*\r?\n(?P<body>.*?)(?=^\[|\Z)", text, re.S)
    if not section:
        return {"present": True, "valid": False, "reason": "missing_paths_section"}
    body = section.group("body")
    resolved_root = root.resolve()
    info = {"present": True, "valid": True}
    for key in ("WORK_DIR", "RUN_DIR"):
        m = re.search(r"(?im)^[ \t]*" + key + r"[ \t]*=[ \t]*([^\r\n]*?)\r?$", body)
        if not m:
            info[key] = "missing"
            info["valid"] = False
        else:
            try:
                matches = Path(m.group(1).strip()).resolve() == resolved_root
            except (OSError, RuntimeError):
                matches = False
            info[key] = "matches_game_dir" if matches else "mismatch"
    return info


def inspect_sui_config(game_dir):
    """Inspect dinput8.ini keys independently of dinput8.dll without exposing local paths."""
    root = Path(game_dir)
    ini = root / "dinput8.ini"
    dll = root / "dinput8.dll"
    dll_present = dll.is_file() and not save_backup.linked(dll)
    if not ini.is_file() or save_backup.linked(ini):
        return {"present": False, "dllPresent": dll_present}
    try:
        data = ini.read_bytes()
        if len(data) > 65536:
            return {"present": True, "valid": False, "dllPresent": dll_present}
        section = re.search(rb"(?im)^\[MAIN\][^\r\n]*\r?\n(?P<body>.*?)(?=^\[|\Z)", data, re.S)
        if not section:
            return {"present": True, "valid": False, "dllPresent": dll_present}
        body = section.group("body")
        values = {}
        for key, (name, kind, _default) in sui_config.SETTINGS.items():
            pattern = rb"(?im)^[ \t]*" + name.encode() + rb"[ \t]*=[ \t]*([^;\r\n]*?)[ \t]*(?:;[^\r\n]*)?\r?$"
            matches = list(re.finditer(pattern, body))
            if not matches and key in sui_config.PORTABLE_OPTIONS:
                values[key] = bool(_default)
                continue
            if len(matches) != 1:
                return {"present": True, "valid": False, "dllPresent": dll_present}
            raw = matches[0].group(1).strip()
            value = int(raw) if kind in ("bool", "int") else float(raw)
            if kind == "bool" and value not in (0, 1):
                return {"present": True, "valid": False, "dllPresent": dll_present}
            if kind == "int" and not 320 <= value <= 16384:
                return {"present": True, "valid": False, "dllPresent": dll_present}
            if kind == "float" and not (0 < value <= 10):
                return {"present": True, "valid": False, "dllPresent": dll_present}
            values[key] = bool(value) if kind == "bool" else value
        return {"present": True, "valid": True, "dllPresent": dll_present, "settings": values}
    except (ValueError, OSError, TypeError):
        return {"present": True, "valid": False, "dllPresent": dll_present}


def inspect_windows_crash(game_dir):
    """Read recent Application Error entries for Bloodline without returning local paths."""
    if os.name != "nt":
        return {"available": False, "reason": "windows_only"}
    system_root = Path(os.environ.get("SystemRoot", r"C:\Windows"))
    wevtutil = system_root / "System32" / "wevtutil.exe"
    if not wevtutil.is_file():
        return {"available": False, "reason": "event_log_unavailable"}
    try:
        result = subprocess.run(
            [str(wevtutil), "qe", "Application",
             "/q:*[System[(EventID=1000 or EventID=1001)]]", "/c:256", "/rd:true", "/f:xml"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=False)
        if result.returncode or len(result.stdout) > 2_000_000:
            return {"available": False, "reason": "event_log_unavailable"}
    except (OSError, subprocess.SubprocessError, ET.ParseError):
        return {"available": False, "reason": "event_log_unavailable"}

    return parse_windows_crash_events(result.stdout, game_dir)


def parse_windows_crash_events(xml_text, game_dir):
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        # wevtutil emits one XML document per event with no enclosing root.
        namespace_uri = "http://schemas.microsoft.com/win/2004/08/events/event"
        try:
            root = ET.fromstring(f'<Events xmlns="{namespace_uri}">' + xml_text + "</Events>")
        except ET.ParseError:
            return {"available": False, "reason": "event_log_unavailable"}
    namespace = root.tag.partition("}")[0] + "}" if "}" in root.tag else ""
    executable = (Path(game_dir) / "Bloodline.exe").name.casefold()
    events = [root] if root.tag == f"{namespace}Event" else root.findall(f"{namespace}Event")
    expected_path = str((Path(game_dir) / "Bloodline.exe").resolve()).casefold()
    wer_records = {}
    crash_records = []
    for event in events:
        values = {node.get("Name"): node.text or ""
                  for node in event.findall(f"./{namespace}EventData/{namespace}Data") if node.get("Name")}
        system = event.find(f"./{namespace}System")
        event_id_node = event.find(f"./{namespace}System/{namespace}EventID")
        event_id = event_id_node.text if event_id_node is not None else None
        provider = system.find(f"{namespace}Provider") if system is not None else None
        provider_name = provider.get("Name", "") if provider is not None else ""
        if (event_id == "1001" and provider_name.casefold() == "windows error reporting"
                and values.get("ReportId")):
            wer_records[values["ReportId"].casefold()] = (event, values)
            continue
        if event_id not in (None, "1000"):
            continue
        if Path(values.get("AppName", "")).name.casefold() != executable:
            continue
        app_path = values.get("AppPath")
        if app_path and str(Path(app_path).resolve()).casefold() != expected_path:
            continue
        created = event.find(f"./{namespace}System/{namespace}TimeCreated")
        result = {"available": True}
        if created is not None and created.get("SystemTime"):
            result["timeUtc"] = created.get("SystemTime")
        record_id = event.find(f"./{namespace}System/{namespace}EventRecordID")
        if record_id is not None and record_id.text and re.fullmatch(r"[0-9]{1,20}", record_id.text):
            result["eventRecordId"] = int(record_id.text)
        for key in ("AppVersion", "ModuleName", "ModuleVersion", "ExceptionCode", "FaultingOffset",
                    "ProcessId", "ProcessCreationTime", "IntegratorReportId", "AppTimeStamp",
                    "ModuleTimeStamp"):
            value = values.get(key)
            if value and re.fullmatch(r"[A-Za-z0-9_.+-]{1,80}", value):
                result[key[0].lower() + key[1:]] = value
        crash_records.append((result, values))
    latest_result = None
    for result, values in crash_records:
        if latest_result is None:
            latest_result = result
        report_id = values.get("IntegratorReportId", "")
        wer_record = wer_records.get(report_id.casefold()) if report_id else None
        if wer_record:
            wer_event, wer_values = wer_record
            wer_id = wer_event.find(f"./{namespace}System/{namespace}EventRecordID")
            if wer_id is not None and wer_id.text and re.fullmatch(r"[0-9]{1,20}", wer_id.text):
                result["werEventRecordId"] = int(wer_id.text)
            for key in ("EventName", "Bucket", "HashedBucket", "BucketType", "ReportStatus"):
                value = wer_values.get(key)
                if value and re.fullmatch(r"[A-Za-z0-9_.+-]{1,80}", value):
                    result["wer" + key] = value
            return result
    if latest_result is not None:
        return latest_result
    return {"available": True, "found": False}


def inspect(game_dir):
    root = save_backup.game_root(game_dir)
    windows = Path(os.environ.get("SystemRoot", r"C:\Windows"))
    files = {}
    for name in ("Bloodline.exe", "dinput8.dll"):
        path = root / name
        if not path.is_file() or save_backup.linked(path):
            files[name] = {"present": False}
            continue
        try:
            machine, dependencies = imports(path)
            system = windows / "SysWOW64" if machine == 0x14c else windows / "System32"
            if not system.is_dir():
                system = windows / "System32"
            resolved = {}
            for dep in dependencies:
                if dep.lower().startswith(("api-ms-win-", "ext-ms-")):
                    location = "windows-api-set"
                elif (root / dep).is_file():
                    location = "game-folder"
                elif (system / dep).is_file():
                    location = "windows-system-folder"
                else:
                    location = "not-found-in-checked-folders"
                resolved[dep] = location
            files[name] = {"present": True, "machine": hex(machine), "imports": resolved}
        except (ValueError, OSError, UnicodeError):
            files[name] = {"present": True, "inspection": "unavailable"}
    return {"version": 1, "edition": fix_manager.edition(root / "Bloodline.exe"),
            "exeSha256": save_backup.file_hash(root / "Bloodline.exe"),
            "files": files, "visualCppX86Missing": missing_x86_vc_runtime(root),
            "pathConfig": inspect_path_config(root),
            "suiConfig": inspect_sui_config(root),
            "windowsCrash": inspect_windows_crash(root),
            "gameData": {
                name: (root / name).exists() for name in ("Save", "Default.cfe", "system.cfg")
            }, "limitations": "Static imports only. Runtime DLL loads and other search paths are not checked."}


def write_report(game_dir, data_dir):
    if not data_dir:
        raise ValueError("Missing launcher data directory.")
    report = inspect(game_dir)
    report["fixStatus"] = fix_manager.status(game_dir, data_dir)
    folder = Path(data_dir) / "diagnostics"
    folder.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix="bloodline-", suffix=".json", dir=folder)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
    return Path(name)
