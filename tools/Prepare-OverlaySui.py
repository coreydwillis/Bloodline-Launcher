"""Add the opt-in callback to a separate, already portable-patched Sui checkout."""
from pathlib import Path
import subprocess
import sys

source = Path(sys.argv[1]).resolve()
patch = Path(__file__).with_name("portable-sui.patch").resolve()
head = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
if head != "cff765d67da3bcd66254a170c711d49001eb1fd7":
    raise SystemExit("Unexpected Sui revision.")
subprocess.run(["git", "-C", str(source), "apply", "--reverse", "--check", str(patch)], check=True)
path = source / "dinput8/FixGamma.cpp"
text = path.read_text(encoding="utf-8-sig")
anchor = "        return TrueSwapBuffers(hdc);"
if text.count(anchor) != 1 or "BloodlineOverlayRender" in text:
    raise SystemExit("Unexpected SwapBuffers implementation.")
callback = """        // Experimental opt-in overlay. The plugin stays loaded for the process lifetime.
        using OverlayRender = void (WINAPI*)(HDC, double*);
        static OverlayRender overlay = nullptr;
        if (!overlay) {
            HMODULE module = GetModuleHandleA("BloodlineOverlay.dll");
            if (module) overlay = reinterpret_cast<OverlayRender>(GetProcAddress(module, "BloodlineOverlayRender"));
        }
        if (overlay) {
            const double previous = g_gamma;
            overlay(hdc, &g_gamma);
            if (g_gamma != previous) PersistGamma();
        }
"""
path.write_text(text.replace(anchor, callback + anchor), encoding="utf-8")
