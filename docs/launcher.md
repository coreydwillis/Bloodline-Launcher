# Launcher development

The Windows prototype uses Psylaunch's native shell, declarative controls and JSON-over-stdio adapter. The checked-in manifest and strings live in `launcher/`. The [PsyNet UI preview](psynet-ui.md) exercises the separate in-game UI framework in a headless build. The launcher shell provides the pre-game controls.

## Build and inspect

Install Python 3 with the Windows `py` launcher, Git, and Visual Studio with the .NET Framework build tools required by Psylaunch. Check out the tested framework revision in an ignored directory:

```powershell
git clone https://github.com/coreydwillis/Psylaunch.git local-psylaunch
git -C local-psylaunch checkout 951c461bf25f576f5d6a892ae25ee70efa3417fc
.\tools\Build-Launcher.ps1
.\tools\Build-Launcher.ps1 -Run
```

The build validates the manifest, builds the framework's Windows shell and checks its UI tree. `-Run` opens the launcher. Use `-FrameworkPath` for an existing checkout. The developer adapter requires Python.

Settings search includes keywords for compatibility, display, input, language, audio and save actions. After building the shell, run `.\tools\Test-LauncherSearch.ps1` to check searches against the real Psylaunch search engine.

## Build a release folder

```powershell
.\tools\Build-Release.ps1
```

The release build uses the pinned Psylaunch revision and an isolated Python environment with the versions in `tools/packaging-requirements.txt`. It builds a Windows onedir adapter, assembles a new folder under `local-build`, and checks the adapter protocol and shell UI tree. Use `-OutputDir` to choose a new output directory. The output includes the runtime and can run without a separate Python installation. Keep the entire folder together. The release manifest records the build versions and SHA-256 hashes of the packaged files. Run `py -3 tools/Verify-Release.py <release-folder>` to recheck the inventory and shell integration.

The build requires the same Visual Studio tools as the developer build, plus internet access to install the pinned packaging dependencies. Build on Windows with the architecture intended for distribution. The package includes framework, Python and PyInstaller notices. Review all applicable third-party notices and redistribution terms before publishing. Game and translation assets are excluded. See [release usage](release-usage.md).

The release build includes the integrated compatibility layer by default. To use an existing local build, follow the [build guide](playtest.md), then run `.\tools\Build-Release.ps1 -PortableSuiDir .\local-build\portable-release`. The packager checks the local source revisions, patch, x86 architecture and recorded hashes, and includes the Sui, IniReader and Detours notices. The local build record provides integrity information and cannot authenticate an arbitrary DLL. Build from the pinned sources yourself. The proxy still requires the Visual C++ x86 runtime. Leave the Sui source picker empty to use the bundled build.

## Compatibility controls

Select an installed game folder in Game. Compatibility enables the integrated Windows layer for the verified Polish executable. The Home page links to its controls. Close the game before making changes.

Windows discovery checks Bloodline uninstall registrations and the `Bloodline.exe` App Paths entry in both registry views. It returns existing folders containing the executable. Portable copies can be selected manually.

The layer incorporates [SuiMachine’s source](../integrations/sui/README.md) with a game-local path configuration. The launcher manages installation and removal, preserves backups and refuses existing proxy files. Recover interrupted operations from Compatibility. Settings and presets require a verified managed installation. The Visual C++ x86 runtime is required.

For development, build the [integrated compatibility layer](playtest.md) before running the launcher. Release builds include it by default. The launcher recognizes only the inspected Polish executable for managed installation. Other builds can launch without the managed layer. Full gameplay and cross-edition testing remain open.

The settings editor supports aspect dimensions, display mode suppression, folder creation fixes, mouse timing, sensitivity, Alt+Tab, caching and gamma. The game-local path fix must remain enabled. Changes preserve comments and back up the previous configuration.

On Windows, file-changing actions and save snapshots check for a running `Bloodline.exe`. The check covers any copy of Bloodline. Read-only diagnostics and previews remain available. The check cannot prevent the game from starting during an operation.

## Verification

Run the consumer contract check against any local Psylaunch checkout before upgrading. The integration review is tracked in [Psylaunch #65](https://github.com/coreydwillis/Psylaunch/issues/65).

```powershell
py -3 tools/Check-PsylaunchConsumer.py --framework .\local-psylaunch-current
```

This checks the manifest and safe, headless adapter requests. It does not validate native UI rendering or game startup. The release build remains pinned to its tested framework until the new packaging and platform checks pass.

```powershell
py -3 -m unittest discover -s tests -v
py -3 local-psylaunch/tools/lint_manifest.py launcher --schemas-dir local-psylaunch/schemas --std-catalog local-psylaunch/core/std_controls.json
```

Tests cover adapter responses, configuration preservation, backup, fix conflicts, interrupted operations and text overlay restoration. The Windows shell builds and produces a UI tree with the tested framework revision. The [localization integration test](localization.md) also passed against the supplied Polish CAB.

## Remaining work

- Test real installations and gameplay, including the Explorer issue, loading times and final-level aspect ratio.
- Playtest the [text-only overlay](localization.md) on a clean Polish installation. Review permissions before redistributing any translation.
- Add executable fingerprints and edition-specific tests after inspecting installed copies.
- Exercise recovery on real Windows installations and investigate interrupted writes under disk-full conditions.
- Locate the PsyUI contract and assess integration with the existing native shell.
