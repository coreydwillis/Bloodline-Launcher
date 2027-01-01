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

To include the experimental portable Sui build, first follow the [portable Sui build guide](playtest.md), then run `.\tools\Build-Release.ps1 -PortableSuiDir .\local-build\portable-release`. The packager checks the local source revisions, patch, x86 architecture and recorded hashes, and includes the Sui, IniReader and Detours notices. The local build record provides integrity information and cannot authenticate an arbitrary DLL. Build from the pinned sources yourself. The proxy still requires the Visual C++ x86 runtime. Leave the Sui source picker empty to use the bundled build.

## Compatibility controls

Select an installed game folder in Game. The Home page recommends Sui's Fix and links directly to Compatibility. It addresses the reported desktop/taskbar disruption and path issues.

Windows discovery also checks Bloodline uninstall registrations and the `Bloodline.exe` App Paths entry in both registry views. It only returns existing folders containing the executable. Portable copies can be selected manually. Discovery reads the registry without changing it.

The Compatibility page accepts the Release directory from [Sui's Fix](https://github.com/SuiMachine/Bloodline-Sui-Fix) at commit `cff765d67da3bcd66254a170c711d49001eb1fd7`. The installer checks both files against pinned SHA-256 hashes, normalizing INI line endings for Git checkouts, and refuses existing `dinput8` files. It also requires the inspected Polish executable fingerprint because the upstream hooks use build-specific addresses. It never downloads or executes the proxy during installation.

To obtain the pinned source checkout for local development:

```powershell
git clone https://github.com/SuiMachine/Bloodline-Sui-Fix.git local-sui-fix
git -C local-sui-fix checkout cff765d67da3bcd66254a170c711d49001eb1fd7
```

Choose `local-sui-fix/Release` in the source folder picker. Sui's README lists the Visual C++ 2017 x86 redistributable as a requirement. The launcher does not install that runtime.

For an extracted Polish copy, follow the [portable Sui build](playtest.md). Select `local-build/portable-release` and choose **Install experimental portable fix**. The game must launch with its own folder as the working directory. The adapter supplies this directory to Psylaunch.

The launcher can remove its own installation when the proxy still matches the recorded hash. The current INI is backed up in launcher data before removal. Installation and removal leave unmanaged proxy files alone. Recover interrupted fix removes verified files from an interrupted installation or completes an interrupted removal. Unexpected file changes stop recovery. The settings editor supports aspect dimensions, display mode suppression, folder creation fixes, mouse timing, sensitivity, alt-tab, caching and gamma. It preserves comments and backs up each previous configuration before an atomic replacement.

Settings and presets require a verified pinned or managed portable proxy. An unrecognized `dinput8.dll` leaves its configuration untouched.

On Windows, file-changing actions and save snapshots check for a running `Bloodline.exe` and ask you to close it first. The check covers any copy of Bloodline. Read-only diagnostics and previews remain available. The check cannot prevent the game from starting during an operation.

The upstream build reports Polish-only testing. The launcher recognizes the inspected Polish executable by hash and warns before launching without the fix or with unverified proxy files. Other executable builds can still launch without the managed fix. No full gameplay test has been performed. Close the game before editing settings or installing a fix. Installation requires write access to the selected game folder.

## Verification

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
