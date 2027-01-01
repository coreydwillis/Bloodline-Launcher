#!/usr/bin/env python3
"""Experimental read-only Psylaunch protocol adapter for Bloodline."""
import argparse
import json
from pathlib import Path
import sys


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


def handle(hook, request):
    if not isinstance(request, dict) or request.get("protocolVersion") != 1:
        return error("unsupported_protocol", "Expected protocol version 1.")
    if request.get("hook") != hook:
        return error("hook_mismatch", "The requested hook does not match.")
    if hook == "detect_game":
        # No reliable registry or installation paths have been established.
        return response({"candidates": []})
    if hook == "verify_edition":
        exe = find_executable(request.get("gameDir"))
        return response({
            "status": "unknown" if exe else "unsupported",
            "editionId": None,
            "summary": ("Executable found. Edition has not been verified."
                        if exe else "Select an installed Bloodline game folder."),
            "missingFiles": [] if exe else ["Bloodline.exe"],
        })
    if hook == "build_launch_plan":
        if request.get("platform") != "windows":
            return error("unsupported_platform", "Windows testing is required first.")
        exe = find_executable(request.get("gameDir"))
        if not exe:
            return error("missing_executable", "Bloodline.exe was not found.")
        return response({"executable": str(exe.resolve()), "args": [],
                         "cwd": str(exe.parent.resolve()), "env": {},
                         "preflightWarnings": ["Edition is unverified."]})
    return error("unknown_hook", "This hook is not implemented.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", required=True)
    args = parser.parse_args()
    try:
        request = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
        result = handle(args.json, request)
    except (ValueError, OSError, TypeError) as exc:
        result = error("invalid_request", "Could not read the selected game folder or request.")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
