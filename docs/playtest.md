# Isolated Polish test copy

The supplied Polish ISO was unpacked into the ignored `local-playtest-polish` folder. Sui's pinned fix and the English text overlay were installed there with recovery data in `local-playtest-data`. The original ISO and supplied patch files were left untouched.

The launcher produced a successful headless launch plan for this folder with no preflight warnings. Static PE imports for the game and proxy were present in the checked game or Windows folders. A supervised startup with upstream Sui's Fix reached the “Application was not properly installed” dialog. No installer was run, and gameplay was not reached.

The extraction produced 4,668 unique files. Two MSI entries targeted the same file and were verified byte-for-byte identical. The extracted executable matched the pinned Polish fingerprint. The MSI has 24 InstallScript custom actions and no Registry table entries. Actions may perform additional work that extraction does not reproduce.

## Portable Sui experiment

The upstream path fix reads `%WINDIR%\Bloodline.ini`. An extracted copy lacks that installer-created file. An experimental source patch reads `Bloodline.ini` from the launch working directory instead. This keeps the path configuration inside the test folder. The game must start with its own directory as the working directory and the path fix must be enabled.

Build the x86 proxy with Visual Studio 2022 C++ tools and Windows SDK, Git and Python:

```powershell
.\tools\Build-PortableSui.ps1
```

The script clones pinned Sui, IniReader and Detours revisions into ignored local folders and builds `local-build/portable-release/dinput8.dll`. It applies [the source patch](../tools/portable-sui.patch), retargets the upstream project to the v143 toolset, and removes its machine-specific post-build steps. Existing build directories cause the script to stop. The output includes the upstream INI and a build manifest. Use **Enable compatibility fixes** in Compatibility. The development launcher reads this output automatically. The launcher creates a game-local `Bloodline.ini` and tracks all three files for removal. The folder creation fix must remain enabled.

The manifest checks the selected DLL against the locally generated build record. It provides integrity checking and records the intended source revision. It cannot authenticate an arbitrary third-party binary. Build from the documented sources and select only your own output. The release build bundles this layer by default. See the [SuiMachine license](SuiMachine-LICENSE.txt).

For the isolated experiment, `local-playtest-portable` is a separate copy of the Polish test installation with the locally compiled proxy and a game-local `Bloodline.ini`. It contains no system-wide configuration changes. Starting through a shortcut with the game folder as the working directory reached the English main menu. A direct launch from another working directory failed the installation check. Psylaunch's Windows shell uses the working directory from the adapter's launch plan.

The menu was visually verified. Gameplay, saving, loading, desktop restoration after exit, and subtitle coverage remain unverified. The game window did not expose an accessibility tree to the current automation interface, so further in-game interaction was not verified.

## Open the test copy in the launcher

```powershell
.\tools\Build-Launcher.ps1 -Run -GameDir .\local-playtest-polish -DataDir .\local-playtest-data
```

This opens the launcher with the same recovery data used to prepare the test copy. The copy now has the portable fix managed by the launcher and the English text overlay. Close the game before editing the copy. Keep the data directory with the test copy if you want to restore its text and remove the managed fix.

## Reproduce extraction

Export metadata from the Polish MSI using [the localization comparison tool](localization.md), then plan or extract:

```powershell
py -3 tools/Unpack-PolishGame.py --iso 'C:\path\spx-blpl.iso' --tables 'C:\path\msi-tables.json'
py -3 tools/Unpack-PolishGame.py --iso 'C:\path\spx-blpl.iso' --tables 'C:\path\msi-tables.json' --output .\local-another-test-copy --extract
py -3 tools/Inspect-GameRuntime.py .\local-another-test-copy
```

The output must be a new folder. Extraction checks the inspected CAB and executable hashes, verifies file sizes, and compares the duplicate MSI target before publishing the folder. Allow roughly 2 GB of temporary space plus the final copy. The tool skips installer actions and does not create registry entries, shortcuts or install runtimes. The MSI contains InstallScript custom actions, so a successful extraction cannot guarantee equivalence to a normal installation.

## Startup checklist

Check the main menu, desktop/taskbar after exit, alt-tab, loading, input and subtitle display. Record any missing dependencies or prompts. Test a new save and reload before assessing progression. No full-game playtest has been completed.
