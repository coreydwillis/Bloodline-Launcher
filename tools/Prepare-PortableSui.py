"""Adapt the pinned upstream Visual Studio project for a local x86 build."""
from pathlib import Path
import re
import sys

project = Path(sys.argv[1]) / "dinput8" / "dinput8.vcxproj"
text = project.read_text(encoding="utf-8-sig")
replacements = {
    r"E:\Projekty\__liberies\Detours-4.0.1\include": r"$(ProjectDir)..\..\local-detours-src\include",
    r"E:\Projekty\__liberies\Detours-4.0.1\lib.X86": r"$(ProjectDir)..\..\local-detours-src\lib.X86",
    "<PlatformToolset>v145</PlatformToolset>": "<PlatformToolset>v143</PlatformToolset>",
}
for old, new in replacements.items():
    if old not in text:
        raise SystemExit(f"Expected project setting missing: {old}")
    text = text.replace(old, new)
text, count = re.subn(r"<PostBuildEvent>.*?</PostBuildEvent>", "", text, flags=re.S)
if not count:
    raise SystemExit("Expected upstream post-build event missing")
project.write_text(text, encoding="utf-8")
