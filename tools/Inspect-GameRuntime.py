"""Inspect Bloodline's static PE imports without executing the game."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from launcher import runtime_inspect

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("game", type=Path)
args = parser.parse_args()
try:
    print(json.dumps(runtime_inspect.inspect(args.game), indent=2))
except (OSError, ValueError) as exc:
    parser.error(str(exc))
