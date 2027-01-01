# Experimental Sui overlay

The separate overlay build connects the [PsyNet UI renderer and menu](psynet-ui.md) to a modified Sui `SwapBuffers` detour. It remains experimental. No in-game startup, input isolation, rendering or exit test has been completed for this build.

## Build

Build the [portable Sui prerequisites](playtest.md) first, then run:

```powershell
.\tools\Build-OverlaySui.ps1
```

The script builds and tests the x86 PsyNet UI components, clones a separate Sui checkout, and produces `local-build/overlay-experiment`. The standard portable fix is unchanged. The output contains `dinput8.dll`, `dinput8.ini`, `BloodlineOverlay.dll` and a hash record. The launcher does not install this experimental variant. The script refuses to overwrite existing build directories.

## Prepare a test copy

```powershell
py -3 tools/overlay_playtest.py --iso 'C:\path\spx-blpl.iso' --tables 'C:\path\msi-tables.json' --experiment .\local-build\overlay-experiment --output .\local-playtest-overlay
```

The tool extracts the inspected Polish ISO into a new directory, checks the executable and build hashes, and stages the proxy, plugin and game-local `Bloodline.ini`. It never starts the game or changes an existing installation. Allow roughly 2 GB of temporary space plus the extracted copy. Keep the test folder separate from any primary installation.

Create a Windows shortcut from the command line with the required working directory:

```powershell
.\tools\New-GameShortcut.ps1 -GameDir .\local-playtest-overlay
```

The shortcut is saved under `local-build`. Use `-ShortcutPath` to choose a different new `.lnk` file. Creating it does not launch the game.

## Test plan

Start only the isolated copy with its own directory as the working directory. The Visual C++ x86 runtime is required. Check startup and the original game menu first. The prototype uses F2 to toggle the overlay, Up and Down to select a gamma action, Enter to apply it, and Escape to close it. Gamma changes are passed to Sui and written to the test copy's `dinput8.ini` by Sui.

The prototype currently polls keys while its game window is foreground. The game can also receive those keys. Check for conflicting game actions and menus before continuing. The plugin skips rendering when the viewport, backbuffer or framebuffer does not match its expectations. Verify focus loss, resizing, alt-tab, save/load and desktop restoration on exit. Stop testing if input or display behavior is disrupted.

The build has no verified game input capture or pause detection. If the current OpenGL context changes, the plugin stops responding for the rest of the process to avoid using stale resources. Context handle reuse cannot be detected by this check. Its hash record checks integrity of local build files. It does not authenticate third-party binaries. Build from the pinned sources yourself and review upstream notices before redistribution.
