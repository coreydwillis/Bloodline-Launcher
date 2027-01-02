"""Conservative editor for an existing Sui's Fix configuration."""
import hashlib
import os
from pathlib import Path
import re
import tempfile

SETTINGS = {
    "sui.width": ("Width", "int", 1920),
    "sui.height": ("Height", "int", 1080),
    "sui.suppress_resolution": ("SuppressChangeDisplaySettings", "bool", 1),
    "sui.fix_paths": ("TryFixGarbageFolderCreation", "bool", 1),
    "sui.fix_mouse": ("FixCameraRotationSpeed", "bool", 1),
    "sui.alt_tab": ("AllowAltTab", "bool", 1),
    "sui.cache": ("CacheResourceLoading", "bool", 1),
    "sui.gamma": ("Gamma", "float", 1.0),
    "sui.sensitivity": ("MouseSensitivity", "float", 1.0),
    "sui.safe_exit": ("BloodlineSafeExit", "bool", 1),
    "sui.camera_guard": ("BloodlineCameraGuard", "bool", 1),
    "sui.window_fix": ("BloodlineWindowFix", "bool", 1),
    "sui.aspect_fix": ("BloodlineAspectFix", "bool", 1),
    "sui.gamma_fix": ("BloodlineGammaFix", "bool", 1),
}

PORTABLE_OPTIONS = {"sui.safe_exit", "sui.camera_guard", "sui.window_fix", "sui.aspect_fix", "sui.gamma_fix"}


def load(game_dir):
    if not game_dir:
        raise ValueError("Select a game folder first.")
    root = Path(game_dir)
    ini, dll = root / "dinput8.ini", root / "dinput8.dll"
    if not ini.is_file() or not dll.is_file() or ini.is_symlink() or dll.is_symlink():
        raise ValueError("An existing compatibility installation is required.")
    data = ini.read_bytes()
    if len(data) > 65536:
        raise ValueError("Configuration file is unexpectedly large.")
    # Identify the MAIN section and require the distinctive Sui keys.
    section = re.search(rb"(?im)^\[MAIN\][^\r\n]*\r?\n(?P<body>.*?)(?=^\[|\Z)", data, re.S)
    if not section:
        raise ValueError("Unrecognized dinput8.ini format.")
    body = section.group("body")
    values = {}
    spans = {}
    for key, (name, kind, default) in SETTINGS.items():
        pattern = rb"(?im)^[ \t]*" + name.encode() + rb"[ \t]*=[ \t]*([^;\r\n]*?)[ \t]*(?:;[^\r\n]*)?\r?$"
        matches = list(re.finditer(pattern, body))
        if not matches and key in PORTABLE_OPTIONS:
            values[key] = bool(default)
            continue
        if len(matches) != 1:
            raise ValueError("Configuration does not match the expected compatibility settings.")
        m = matches[0]
        raw = m.group(1).strip()
        try:
            value = int(raw) if kind in ("bool", "int") else float(raw)
        except ValueError as exc:
            raise ValueError("Invalid compatibility setting.") from exc
        if kind == "bool" and value not in (0, 1):
            raise ValueError("Invalid compatibility toggle.")
        if kind == "int" and not 320 <= value <= 16384:
            raise ValueError("Invalid compatibility dimension.")
        if kind == "float" and not (0 < value <= 10):
            raise ValueError("Invalid compatibility numeric setting.")
        values[key] = bool(value) if kind == "bool" else value
        spans[key] = (section.start("body") + m.start(1), section.start("body") + m.end(1))
    return ini, data, values, spans


def encode_value(key, value):
    if key not in SETTINGS:
        raise ValueError("Unknown setting.")
    kind = SETTINGS[key][1]
    if kind == "bool":
        if not isinstance(value, bool):
            raise ValueError("Expected a toggle value.")
        encoded = b"1" if value else b"0"
    elif kind == "int":
        if isinstance(value, bool) or not isinstance(value, (float, int)) or not 320 <= value <= 16384 or int(value) != value:
            raise ValueError("Dimension must be a whole number between 320 and 16384.")
        encoded = str(int(value)).encode("ascii")
    else:
        if isinstance(value, bool) or not isinstance(value, (float, int)) or not 0.1 <= value <= 10:
            raise ValueError("Numeric setting must be between 0.1 and 10.")
        encoded = format(value, ".4g").encode("ascii")
    return encoded


PRESETS = {
    "widescreen": {"sui.width": 1920, "sui.height": 1080},
    "wide_16_10": {"sui.width": 1920, "sui.height": 1200},
    "ultrawide": {"sui.width": 2560, "sui.height": 1080},
    "classic": {"sui.width": 1024, "sui.height": 768},
    "defaults": {key: bool(default) if kind == "bool" else default
                 for key, (_, kind, default) in SETTINGS.items()},
}

DISPLAY_SIZES = {(1024, 768), (1280, 720), (1280, 800), (1600, 1200), (1920, 1080),
                 (1920, 1200), (2560, 1080), (2560, 1440), (3440, 1440), (3840, 2160)}


def update(game_dir, data_dir, key, value):
    update_many(game_dir, data_dir, {key: value})


def apply_preset(game_dir, data_dir, preset):
    if preset not in PRESETS:
        raise ValueError("Unknown preset.")
    update_many(game_dir, data_dir, PRESETS[preset])


def update_many(game_dir, data_dir, changes):
    if not data_dir:
        raise ValueError("Missing launcher data directory.")
    encoded = {key: encode_value(key, value) for key, value in changes.items()}
    ini, original, _, spans = load(game_dir)
    changed = original
    missing = {key: value for key, value in encoded.items() if key not in spans}
    for key in sorted((key for key in encoded if key in spans), key=lambda k: spans[k][0], reverse=True):
        start, end = spans[key]
        changed = changed[:start] + encoded[key] + changed[end:]
    if missing:
        section = re.search(rb"(?im)^\[MAIN\][^\r\n]*\r?\n(?P<body>.*?)(?=^\[|\Z)", changed, re.S)
        if not section or not set(missing) <= PORTABLE_OPTIONS:
            raise ValueError("Cannot add compatibility settings to this configuration.")
        end = section.end("body")
        newline = b"\r\n" if b"\r\n" in changed else b"\n"
        lines = b"" if changed[:end].endswith(b"\n") else newline
        for key, value in missing.items():
            lines += SETTINGS[key][0].encode("ascii") + b" = " + value + newline
        changed = changed[:end] + lines + changed[end:]
    if changed == original:
        return
    backup_dir = Path(data_dir) / "sui-config-backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / (hashlib.sha256(original).hexdigest() + ".ini")
    try:
        with backup.open("xb") as f:
            f.write(original)
    except FileExistsError:
        if backup.read_bytes() != original:
            raise ValueError("Existing backup failed verification.")
    # Stage beside the target for an atomic replace on the same volume.
    fd, temp = tempfile.mkstemp(prefix=".bloodline-", dir=ini.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(changed)
            f.flush()
            os.fsync(f.fileno())
        if ini.read_bytes() != original:
            raise ValueError("Configuration changed during the edit. Retry.")
        os.replace(temp, ini)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
