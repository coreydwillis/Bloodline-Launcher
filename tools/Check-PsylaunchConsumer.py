"""Check the Bloodline manifest and adapter against a local Psylaunch checkout."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--framework", type=Path, required=True)
    args = parser.parse_args()
    framework = args.framework.resolve()
    revision = subprocess.check_output(["git", "-C", str(framework), "rev-parse", "HEAD"], text=True).strip()
    print(f"Checking Psylaunch {revision}", flush=True)
    subprocess.run([sys.executable, str(framework / "tools/lint_manifest.py"), str(ROOT / "launcher"),
                    "--schemas-dir", str(framework / "schemas"),
                    "--std-catalog", str(framework / "core/std_controls.json")], check=True)
    cases = (("verify_edition", {}, True), ("read_settings", {}, True),
             ("build_launch_plan", {"platform": "windows"}, False),
             ("run_action", {"payload": {"actionId": "unknown"}}, False))
    for hook, fields, expected in cases:
        request = {"protocolVersion": 1, "hook": hook, **fields}
        result = subprocess.run([sys.executable, str(ROOT / "launcher/adapter.py"), "--json", hook],
                                input=json.dumps(request), text=True, capture_output=True, check=True)
        response = json.loads(result.stdout)
        if response.get("protocolVersion") != 1 or response.get("ok") is not expected:
            raise RuntimeError(f"Unexpected adapter response for {hook}")
        print(f"Adapter {hook}: OK")
    print("Consumer checks passed. Native UI and platform behavior still require separate tests.")


if __name__ == "__main__":
    main()
