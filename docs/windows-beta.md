# Windows beta

The initial beta targets Windows and the inspected Polish release. It provides the Psylaunch shell, a game folder selector, compatibility settings, backups and diagnostics. The integrated compatibility layer credits [SuiMachine](credits.md). The package contains no game files or translations.

## Install from a user-owned ISO

1. Open **Game setup**. A single candidate in common local folders or on a mounted optical drive is selected automatically. Use **Scan again** or Browse to choose a 2048-byte ISO 9660 image or mounted `BLOODLIN.MSI`.
2. Select **Install**. The launcher verifies the Polish MSI and cabinet hashes, extracts to a temporary directory and publishes the game to `%LOCALAPPDATA%\Programs\Bloodline`. An existing folder is never replaced. Allow several gigabytes of free space.
3. The bundled compatibility layer is enabled when available, and the game is selected automatically. Launch from Home. If compatibility setup fails, use **Enable compatibility fixes**.

Extraction can take several minutes. The progress dialog shows verification, the number of game files extracted and compatibility setup. It stays open during installation so the adapter can finish cleanup and publishing. The process does not run the disc installer, create system-wide registry entries or install runtimes. Installer custom actions are not reproduced. The Visual C++ x86 runtime may be needed.

The English-labelled disc inspected during research shared the Polish installer payload. Czech, Russian, raw BIN/CUE and MDF/MDS media are not supported by this beta installer. See [disc research](discs.md) for evidence.

## Settings

Display contains aspect dimensions, display-mode suppression, gamma and presets for 4:3, 16:9, 16:10 and an ultrawide example. Controls contains mouse timing, sensitivity and Alt+Tab. Compatibility contains path handling and resource caching. The aspect dimensions affect the camera calculation and window creation. They do not guarantee a particular rendering resolution. Changes back up the previous INI.

The launcher also supports local save snapshots and optional separately supplied text and music patches. Original voices remain untouched. Gameplay, full campaign progression and other editions still need testing.

## Future platforms

The [Bloodline-Decomp project](https://github.com/coreydwillis/Bloodline-Decomp) tracks source recovery. Investigate Wine and Proton separately. Native macOS and Linux builds depend on a viable recovered core and platform backends. No native game build is included in this beta.
