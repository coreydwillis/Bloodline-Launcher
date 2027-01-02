#!/usr/bin/env python3
"""Psylaunch protocol adapter for Bloodline."""
import argparse
import json
import os
from pathlib import Path
import sys
import traceback
if __package__:
    from . import sui_config, fix_manager, text_overlay, save_backup, runtime_inspect, music_overlay, game_discovery, game_process, iso_install, media_discovery
else:
    import sui_config
    import fix_manager
    import text_overlay
    import save_backup
    import runtime_inspect
    import music_overlay
    import game_discovery
    import game_process
    import iso_install
    import media_discovery


def media_selection_path(data_dir):
    if not data_dir:
        raise ValueError("Missing launcher data directory.")
    return Path(data_dir) / "media-selection.json"


def standard_install_parent():
    """The per-user Windows Programs directory, created only on installation."""
    local = os.environ.get("LOCALAPPDATA")
    if os.name != "nt" or not local or not Path(local).is_absolute():
        raise ValueError("The Windows per-user Programs folder is unavailable.")
    return Path(local) / "Programs"


def selected_media(data_dir):
    path = media_selection_path(data_dir)
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
        source = record.get("path")
        if isinstance(source, str) and (not source or Path(source).is_file()):
            return source
    except (OSError, ValueError, AttributeError):
        pass
    candidates = media_discovery.discover()
    return candidates[0] if len(candidates) == 1 else ""


def installed_locations(data_dir):
    locations = game_discovery.registered_locations()
    try:
        locations.append((str(standard_install_parent() / "Bloodline"), "standard-location"))
    except ValueError:
        pass
    if data_dir:
        try:
            record = json.loads((Path(data_dir) / "installed-game.json").read_text(encoding="utf-8"))
            locations.append((record.get("path"), "launcher-install"))
        except (OSError, ValueError, AttributeError):
            pass
    return locations


def response(result):
    return {"protocolVersion": 1, "ok": True, "result": result}


def error(code, message):
    return {"protocolVersion": 1, "ok": False,
            "error": {"code": code, "fallbackMessage": message, "recoverable": True}}


def find_executable(folder):
    if not folder:
        return None
    root = Path(folder)
    if not root.is_dir():
        return None
    return next((p for p in root.iterdir()
                 if p.is_file() and p.name.casefold() == "bloodline.exe"), None)


def require_verified_sui(request):
    if fix_manager.status(request.get("gameDir"), request.get("dataDir")) not in ("pinned", "portable"):
        raise ValueError("Install verified compatibility files before changing these settings. Existing proxy files are left untouched.")


def bundled_portable_source():
    if getattr(sys, "frozen", False):
        folder = Path(sys.executable).resolve().parent / "resources" / "portable-sui"
    else:
        folder = Path(__file__).resolve().parents[1] / "local-build" / "portable-release"
    return str(folder) if (folder / "portable-build.json").is_file() else None


def compatibility_preference(request):
    game, data = request.get("gameDir"), request.get("dataDir")
    if game and data:
        return fix_manager.record_path(Path(game), data).with_suffix(".disabled.json")


OPTIONAL_COMPATIBILITY_FIXES = (
    "sui.suppress_resolution", "sui.fix_mouse", "sui.alt_tab", "sui.cache",
) + ("sui.fix_paths",) + tuple(sorted(sui_config.PORTABLE_OPTIONS))


def available_fixes(status):
    return tuple(key for key in OPTIONAL_COMPATIBILITY_FIXES
                 if status != "pinned" or key not in sui_config.PORTABLE_OPTIONS | {"sui.fix_paths"})


def compatibility_mode_path(request):
    game, data = request.get("gameDir"), request.get("dataDir")
    if game and data:
        return fix_manager.record_path(Path(game), data).with_suffix(".mode.json")


def apply_all_fixes(request):
    path = compatibility_mode_path(request)
    if path and path.is_file() and not path.is_symlink():
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(value, dict) and isinstance(value.get("applyAll"), bool):
                return value["applyAll"]
        except (OSError, ValueError):
            pass
    game = request.get("gameDir")
    status = fix_manager.status(game, request.get("dataDir"))
    if status == "unverified":
        return False
    if status in ("pinned", "portable"):
        try:
            _, _, values, _ = sui_config.load(game)
            return all(values[key] for key in available_fixes(status))
        except (ValueError, OSError, TypeError):
            return False
    return True


def save_apply_all_fixes(request, enabled):
    path = compatibility_mode_path(request)
    if path is None:
        raise ValueError("Select a game folder first.")
    fix_manager.write_record(path, {"applyAll": enabled})


def compatibility_state(request):
    game, data = request.get("gameDir"), request.get("dataDir")
    preference = compatibility_preference(request)
    status = fix_manager.status(game, data)
    supported = bool(preference and bundled_portable_source() and fix_manager.edition(find_executable(game)))
    enabled = status in ("pinned", "portable") or (supported and status == "missing" and not preference.exists())
    return supported, status, enabled


def activate_compatibility(request):
    preference = compatibility_preference(request)
    game, data = request.get("gameDir"), request.get("dataDir")
    saved = {}
    if preference and preference.is_file():
        saved = json.loads(preference.read_text(encoding="utf-8"))
        if not isinstance(saved, dict):
            raise ValueError("The saved compatibility settings are invalid.")
        for key, value in saved.items():
            sui_config.encode_value(key, value)
    if fix_manager.status(game, data) == "missing":
        fix_manager.install(game, bundled_portable_source(), data, portable=True)
    require_verified_sui(request)
    if saved:
        sui_config.update_many(game, data, saved)
    if apply_all_fixes(request):
        sui_config.update_many(game, data,
                               {key: True for key in available_fixes(fix_manager.status(game, data))}
                               | {"sui.fix_paths": True})
    if preference:
        preference.unlink(missing_ok=True)


def install_from_media(request, progress=None):
    settings = request.get("settings") or {}
    if not settings.get("iso_source"):
        raise ValueError("Select an ISO or mounted BLOODLIN.MSI first.")
    parent = standard_install_parent()
    parent.mkdir(parents=True, exist_ok=True)
    destination = iso_install.install_iso(settings["iso_source"], parent, progress) if progress else iso_install.install_iso(settings["iso_source"], parent)
    if request.get("dataDir"):
        try:
            fix_manager.write_record(Path(request["dataDir"]) / "installed-game.json",
                                     {"path": str(destination.resolve())})
        except OSError:
            pass
    if progress:
        progress(0.96, "Applying the bundled compatibility fixes.", "Compatibility fixes")
    source = bundled_portable_source()
    message = f"Game installed and selected at {destination}."
    if source:
        try:
            fix_manager.install(destination, source, request.get("dataDir"), portable=True)
            message += " Compatibility fixes were enabled."
        except (ValueError, OSError, TypeError):
            if progress:
                traceback.print_exc()
            message += " Compatibility setup failed. Enable fixes in Compatibility."
    else:
        message += " Build or install the bundled compatibility layer before enabling fixes."
    return response({"message": message, "refreshSettings": True,
                     "selectedGameDir": str(destination.resolve())})


def handle(hook, request, progress=None):
    if not isinstance(request, dict) or request.get("protocolVersion") != 1:
        return error("unsupported_protocol", "Expected protocol version 1.")
    if request.get("hook") != hook:
        return error("hook_mismatch", "The requested hook does not match.")
    if any(request.get(key) is not None and not isinstance(request[key], dict)
           for key in ("settings", "payload")):
        return error("invalid_request", "Settings and payload must be objects.")
    if hook == "detect_game":
        return response({"candidates": game_discovery.candidates(installed_locations(request.get("dataDir")))})
    if hook == "verify_edition":
        exe = find_executable(request.get("gameDir"))
        edition = fix_manager.edition(exe)
        return response({
            "status": "unknown" if exe else "unsupported",
            "editionId": edition,
            "summary": ("Matches the Polish MSI executable. Gameplay remains untested."
                        if edition else "Executable found. Edition has not been verified."
                        if exe else "Select an installed Bloodline game folder."),
            "missingFiles": [] if exe else ["Bloodline.exe"],
        })
    if hook == "read_settings":
        keys = (request.get("payload") or {}).get("settingKeys") or []
        try:
            require_verified_sui(request)
            _, _, values, _ = sui_config.load(request.get("gameDir"))
        except (ValueError, OSError, TypeError):
            values = {key: value for key, value in sui_config.PRESETS["defaults"].items() if key in keys}
        if "install.iso_source" in keys:
            values["install.iso_source"] = selected_media(request.get("dataDir"))
        if "sui.enabled" in keys or any(key in keys for key in OPTIONAL_COMPATIBILITY_FIXES):
            _, _, layer_enabled = compatibility_state(request)
            if "sui.enabled" in keys:
                values["sui.enabled"] = layer_enabled
            if not layer_enabled:
                for key in OPTIONAL_COMPATIBILITY_FIXES:
                    if key in keys:
                        values[key] = False
            elif fix_manager.status(request.get("gameDir"), request.get("dataDir")) == "pinned":
                for key in sui_config.PORTABLE_OPTIONS.intersection(keys):
                    values[key] = False
        if "sui.apply_all" in keys:
            values["sui.apply_all"] = apply_all_fixes(request)
        if "sui.display_size" in keys:
            dims = values.get("sui.width", 1920), values.get("sui.height", 1080)
            values["sui.display_size"] = "{}x{}".format(*dims) if dims in sui_config.DISPLAY_SIZES else "custom"
        if "sui.sensitivity" in values:
            values["sui.mouse_percent"] = round(values["sui.sensitivity"] * 100)
        return response({"settings": values})
    if hook == "on_setting_changed":
        payload = request.get("payload") or {}
        try:
            key, value = payload.get("settingKey"), payload.get("value")
            if key == "install.iso_source":
                if not isinstance(value, str) or len(value) > 32767 or "\0" in value:
                    raise ValueError("Select a valid ISO or mounted installer file.")
                fix_manager.write_record(media_selection_path(request.get("dataDir")), {"path": value})
                return response({"applied": True, "needsRestart": False})
            game_process.require_stopped()
            if key == "sui.enabled":
                if not isinstance(value, bool):
                    raise ValueError("Expected an on or off value.")
                supported, status, _ = compatibility_state(request)
                if not supported:
                    raise ValueError("Bundled fixes require the verified Polish executable and the Windows compatibility package.")
                game, data = request.get("gameDir"), request.get("dataDir")
                if value:
                    activate_compatibility(request)
                else:
                    saved = {}
                    if status != "missing":
                        require_verified_sui(request)
                        _, _, saved, _ = sui_config.load(game)
                        fix_manager.uninstall(game, data)
                    fix_manager.write_record(compatibility_preference(request), saved)
                return response({"applied": True, "needsRestart": True, "refreshSettings": True})
            if key == "sui.apply_all":
                if not isinstance(value, bool):
                    raise ValueError("Expected an on or off value.")
                supported, status, _ = compatibility_state(request)
                if not supported:
                    raise ValueError("Apply all fixes requires the verified Polish executable and bundled compatibility package.")
                if value:
                    if status == "missing":
                        activate_compatibility(request)
                    require_verified_sui(request)
                    sui_config.update_many(request.get("gameDir"), request.get("dataDir"),
                                           {key: True for key in available_fixes(fix_manager.status(request.get("gameDir"), request.get("dataDir")))}
                                           | {"sui.fix_paths": True})
                save_apply_all_fixes(request, value)
                return response({"applied": True, "needsRestart": value, "refreshSettings": True})
            if key == "sui.display_size" and value == "custom":
                return response({"applied": True, "needsRestart": False})
            if key == "sui.display_size" and value not in {"{}x{}".format(*size) for size in sui_config.DISPLAY_SIZES}:
                raise ValueError("Select a supported display size.")
            if key in {*sui_config.SETTINGS, "sui.mouse_percent", "sui.display_size"}:
                supported, status, enabled = compatibility_state(request)
                if supported and enabled and status == "missing":
                    activate_compatibility(request)
            require_verified_sui(request)
            if key in sui_config.PORTABLE_OPTIONS | {"sui.fix_paths"} and fix_manager.status(request.get("gameDir"), request.get("dataDir")) != "portable":
                raise ValueError("This option requires the bundled compatibility layer.")
            if key in OPTIONAL_COMPATIBILITY_FIXES and apply_all_fixes(request):
                raise ValueError("Turn off Apply all bundled fixes before changing individual fixes.")
            if key == "sui.display_size":
                width, height = map(int, value.split("x"))
                sui_config.update_many(request.get("gameDir"), request.get("dataDir"),
                                       {"sui.width": width, "sui.height": height})
                return response({"applied": True, "needsRestart": True, "refreshSettings": True})
            if key == "sui.mouse_percent":
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not 10 <= value <= 1000:
                    raise ValueError("Mouse sensitivity must be between 10% and 1000%.")
                key, value = "sui.sensitivity", value / 100
            sui_config.update(request.get("gameDir"), request.get("dataDir"),
                              key, value)
        except (ValueError, OSError, TypeError) as exc:
            message = str(exc) if isinstance(exc, ValueError) else "Could not update the configuration."
            return error("configuration_unavailable", message)
        return response({"applied": True, "message": "Configuration updated.", "needsRestart": True})
    if hook == "prepare_install":
        game_process.require_stopped()
        return install_from_media(request, progress)
    if hook == "run_action":
        action = (request.get("payload") or {}).get("actionId")
        try:
            if action in {"install_iso", "install_sui", "install_portable_sui", "remove_sui", "recover_sui",
                          "preset_widescreen", "preset_wide_16_10", "preset_ultrawide", "preset_classic", "preset_defaults", "backup_saves",
                          "restore_saves", "install_music", "remove_music", "recover_music",
                          "install_text", "remove_text", "recover_text"}:
                game_process.require_stopped()
            if action == "rescan_media":
                candidates = media_discovery.discover()
                fix_manager.write_record(media_selection_path(request.get("dataDir")),
                                         {"path": candidates[0] if len(candidates) == 1 else ""})
                message = ("One candidate source selected. It will be verified during installation."
                           if len(candidates) == 1 else
                           f"Found {len(candidates)} candidate sources. Choose one with Browse."
                           if candidates else "No candidate sources found. Browse to an ISO or mounted BLOODLIN.MSI.")
            elif action == "ensure_compatibility":
                supported, status, enabled = compatibility_state(request)
                if supported and enabled and status == "missing":
                    game_process.require_stopped()
                    activate_compatibility(request)
                    return response({"message": "Bundled compatibility fixes enabled.", "refreshSettings": True})
                return response({})
            elif action == "install_iso":
                return install_from_media(request)
            elif action == "install_sui":
                source = (request.get("settings") or {}).get("fix_source")
                fix_manager.install(request.get("gameDir"), source, request.get("dataDir"))
                message = "Compatibility files installed. Restart the game to use them."
            elif action == "install_portable_sui":
                source = (request.get("settings") or {}).get("fix_source") or bundled_portable_source()
                fix_manager.install(request.get("gameDir"), source, request.get("dataDir"), portable=True)
                message = "Integrated compatibility fixes enabled. Restart the game to use them."
            elif action == "remove_sui":
                fix_manager.uninstall(request.get("gameDir"), request.get("dataDir"))
                message = "Managed fix removed. The configuration was backed up."
            elif action == "recover_sui":
                fix_manager.recover(request.get("gameDir"), request.get("dataDir"))
                message = "Interrupted fix operation recovered. Configuration was backed up."
            elif action in ("preset_widescreen", "preset_wide_16_10", "preset_ultrawide", "preset_classic", "preset_defaults"):
                require_verified_sui(request)
                if action == "preset_defaults" and apply_all_fixes(request):
                    raise ValueError("Turn off Apply all bundled fixes before applying individual defaults.")
                sui_config.apply_preset(request.get("gameDir"), request.get("dataDir"),
                                        action.removeprefix("preset_"))
                message = "Compatibility preset applied. The previous configuration was backed up."
            elif action == "backup_saves":
                folder = save_backup.backup(request.get("gameDir"), request.get("dataDir"))
                message = f"Save and configuration snapshot created at {folder}."
            elif action == "diagnose_game":
                report = runtime_inspect.write_report(request.get("gameDir"), request.get("dataDir"))
                message = f"Local diagnostics saved at {report}. No data was sent."
            elif action == "preview_music":
                source = (request.get("settings") or {}).get("music_source")
                _, _, entries = music_overlay.plan(request.get("gameDir"), source)
                message = f"Verified {len(entries)} quieter-music files. No files written."
            elif action == "install_music":
                source = (request.get("settings") or {}).get("music_source")
                count = music_overlay.install(request.get("gameDir"), source, request.get("dataDir"))
                message = f"Installed {count} quieter-music files. Originals are backed up."
            elif action == "remove_music":
                count = music_overlay.remove(request.get("gameDir"), request.get("dataDir"))
                message = f"Restored {count} original music files."
            elif action == "recover_music":
                count = music_overlay.recover(request.get("gameDir"), request.get("dataDir"))
                message = f"Recovered {count} original music files."
            elif action == "restore_saves":
                source = (request.get("settings") or {}).get("snapshot_source")
                recovery = save_backup.restore(request.get("gameDir"), source, request.get("dataDir"))
                message = ("Snapshot restored. Previous files were backed up." if recovery
                           else "Snapshot restored. No previous files were present.")
            elif action == "preview_text":
                source = (request.get("settings") or {}).get("text_source")
                _, entries = text_overlay.plan(request.get("gameDir"), source)
                changed = sum(original != translated for _, original, translated in entries)
                message = f"Text preview: {len(entries)} matching files, {changed} changes. No files written."
            elif action == "install_text":
                source = (request.get("settings") or {}).get("text_source")
                count = text_overlay.install(request.get("gameDir"), source, request.get("dataDir"))
                message = f"English text installed for {count} files. Originals are backed up."
            elif action == "remove_text":
                count = text_overlay.remove(request.get("gameDir"), request.get("dataDir"))
                message = f"Original text restored for {count} files."
            elif action == "recover_text":
                count = text_overlay.recover(request.get("gameDir"), request.get("dataDir"))
                message = f"Original text recovered for {count} files."
            else:
                return error("unknown_action", "Unknown launcher action.")
        except (ValueError, OSError, TypeError) as exc:
            message = str(exc) if isinstance(exc, ValueError) else "Could not complete the requested operation."
            return error("operation_unavailable", message)
        result = {"message": message, "refreshSettings": True}
        return response(result)
    if hook == "build_launch_plan":
        if request.get("platform") != "windows":
            return error("unsupported_platform", "Windows testing is required first.")
        exe = find_executable(request.get("gameDir"))
        if not exe:
            return error("missing_executable", "Bloodline.exe was not found.")
        warnings = []
        fix_status = fix_manager.status(exe.parent, request.get("dataDir"))
        if fix_status == "unverified":
            source = bundled_portable_source()
            if source and fix_manager.adopt_exact_portable(exe.parent, source, request.get("dataDir")):
                fix_status = "portable"
        if fix_status == "portable":
            try:
                _, _, metadata = fix_manager.read_record(exe.parent, request.get("dataDir"))
                patch_version = metadata.get("patchSha256")
                if patch_version in fix_manager.PORTABLE_PATCHES and patch_version != fix_manager.PORTABLE_PATCH:
                    game_process.require_stopped()
                    source = bundled_portable_source()
                    if not source:
                        raise ValueError("The updated compatibility files are unavailable. Reinstall the launcher update.")
                    fix_manager.upgrade_portable(exe.parent, source, request.get("dataDir"))
                    fix_status = fix_manager.status(exe.parent, request.get("dataDir"))
            except (ValueError, OSError, TypeError) as exc:
                message = str(exc) if isinstance(exc, ValueError) else "Could not update the managed compatibility files."
                return error("compatibility_upgrade_failed", message)
        if fix_status in ("pinned", "portable") and apply_all_fixes(request):
            try:
                _, _, values, _ = sui_config.load(exe.parent)
                wanted = {key: True for key in available_fixes(fix_status)}
                if any(values[key] != value for key, value in wanted.items()):
                    game_process.require_stopped()
                    sui_config.update_many(exe.parent, request.get("dataDir"), wanted)
            except (ValueError, OSError, TypeError) as exc:
                message = str(exc) if isinstance(exc, ValueError) else "Could not apply the selected compatibility fixes."
                return error("compatibility_update_failed", message)
        if fix_status == "missing" and not ((pref := compatibility_preference(request)) and pref.exists()):
            warnings.append("Compatibility fixes are disabled. Use Compatibility to enable them for the verified edition.")
        elif fix_status == "unverified":
            warnings.append("The existing dinput8 files could not be verified as launcher-managed compatibility files. Check Compatibility before launching.")
        if fix_status in ("pinned", "portable") and not fix_manager.edition(exe):
            warnings.append("Compatibility files are present with an unverified executable. Their hooks are specific to the supported game build.")
        if fix_status in ("pinned", "portable"):
            missing_runtime = runtime_inspect.missing_x86_vc_runtime(exe.parent)
            if missing_runtime:
                warnings.append("Visual C++ x86 runtime DLLs were not found in the game or Windows system folders: "
                                + ", ".join(missing_runtime) + ". Check the VC++ x86 redistributable.")
        if fix_status == "portable":
            try:
                _, _, settings, _ = sui_config.load(exe.parent)
            except (ValueError, OSError):
                warnings.append("The portable fix configuration could not be read.")
        return response({"executable": str(exe.resolve()), "args": [],
                         "cwd": str(exe.parent.resolve()), "env": {},
                         "preflightWarnings": warnings})
    return error("unknown_hook", "This hook is not implemented.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", required=True)
    args = parser.parse_args()
    streaming = args.json == "prepare_install"

    def progress(fraction, message, step):
        print(json.dumps({"protocolVersion": 1, "event": "progress", "fraction": fraction,
                          "message": message, "step": step}), flush=True)

    try:
        request = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
        result = handle(args.json, request, progress if streaming else None)
    except (ValueError, OSError, TypeError) as exc:
        if streaming and not isinstance(exc, ValueError):
            traceback.print_exc()
        message = str(exc) if isinstance(exc, ValueError) else "Could not read the selected game folder or request."
        result = error("operation_unavailable", message)
    if streaming:
        result["event"] = "done"
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
