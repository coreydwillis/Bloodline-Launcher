"""Read-only discovery of registered Bloodline installations on Windows."""
import os
from pathlib import Path


def registered_locations():
    if os.name != "nt":
        return []
    import winreg

    result = []
    uninstall = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    app_paths = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\Bloodline.exe"
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_32KEY, winreg.KEY_WOW64_64KEY):
            access = winreg.KEY_READ | view
            try:
                with winreg.OpenKey(hive, uninstall, 0, access) as key:
                    for index in range(min(winreg.QueryInfoKey(key)[0], 10000)):
                        try:
                            name = winreg.EnumKey(key, index)
                            with winreg.OpenKey(key, name, 0, access) as entry:
                                title = winreg.QueryValueEx(entry, "DisplayName")[0]
                                if not isinstance(title, str) or title.strip().casefold() != "bloodline":
                                    continue
                                location = winreg.QueryValueEx(entry, "InstallLocation")[0]
                                if isinstance(location, str):
                                    result.append((os.path.expandvars(location), "windows-uninstall"))
                        except OSError:
                            continue
            except OSError:
                pass
            try:
                with winreg.OpenKey(hive, app_paths, 0, access) as key:
                    value = winreg.QueryValueEx(key, "")[0]
                    if isinstance(value, str):
                        value = os.path.expandvars(value.strip().strip('"'))
                        if Path(value).name.casefold() == "bloodline.exe":
                            result.append((str(Path(value).parent), "windows-app-path"))
            except OSError:
                pass
    return result


def candidates(locations):
    found, seen = [], set()
    for raw, source in locations:
        if not isinstance(raw, str) or not raw.strip():
            continue
        raw = raw.strip().strip('"')
        # Avoid probing network shares or relative registry values.
        if raw.startswith(("\\\\", "//")):
            continue
        path = Path(raw)
        if not path.is_absolute():
            continue
        try:
            if not path.is_dir() or not any(p.name.casefold() == "bloodline.exe" and p.is_file()
                                            for p in path.iterdir()):
                continue
            resolved = str(path.resolve())
        except OSError:
            continue
        key = resolved.casefold()
        if key not in seen:
            seen.add(key)
            found.append({"path": resolved, "source": source, "label": "Bloodline"})
    return found
