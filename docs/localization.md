# English text overlay

The Language page can preview, install and restore the text files from the supplied English subtitles folder. Select the installed game and the supplied `English subtitles` directory or its `Czech` subdirectory. Preview checks the source fingerprint and verifies that every destination already exists. Install backs up original bytes before replacing files.

The overlay targets the Polish release for which the translation author reported playtesting. Czech and Russian compatibility is unverified. The launcher checks file names and the source fingerprint, but does not yet authenticate the installed edition. Use a disposable Polish installation for initial testing and close the game before changes.

## Evidence

The Polish MSI File, Component and Directory tables were compared with the supplied English subtitles tree. All 185 text files selected by the overlay match paths under INSTALLDIR. The remaining `DEBUG.TXT` did not match. The 42 TGA and 6 DDS files in the subtitles set also did not match MSI paths. The separate texture fixes and two map replacements are excluded. No WAV files are read or installed by the overlay.

The source fingerprint covers sorted case-folded filenames and SHA-256 digests of their contents. It identifies the locally inspected text set and prevents silently accepting a different translation. No game text or audio is included in Git.

To reproduce the read-only comparison on Windows, supply the MSI and subtitles directory:

```powershell
.\tools\Compare-TextOverlay.ps1 -MsiPath 'C:\path\BLOODLIN.MSI' -SubtitlesPath 'C:\path\English subtitles'
```

Use `-ListUnmatched` to list paths absent from the MSI. The script queries the MSI database read-only and does not run the installer.

For an integration test against the actual Polish payload, export the MSI metadata and use the matching Polish ISO:

```powershell
.\tools\Compare-TextOverlay.ps1 -MsiPath 'C:\path\BLOODLIN.MSI' -SubtitlesPath 'C:\path\English subtitles' -ExportTablesPath 'C:\path\msi-tables.json'
py -3 tools/Verify-TextOverlay.py --iso 'C:\path\spx-blpl.iso' --tables 'C:\path\msi-tables.json' --subtitles 'C:\path\English subtitles'
```

The test requires Windows and roughly 650 MB of temporary disk space. It checks the CAB hash, extracts only the 185 matching text files into a temporary folder, installs the overlay there, and verifies byte-for-byte restoration. It does not run the installer or modify the game. The test passed with the supplied files.

## Recovery

Restore original text checks every managed file against its original or installed digest before writing. If another tool or player changed a file, restoration stops. Keep the changed file separately and inspect the launcher journal and backups before resolving the conflict.

Recover interrupted translation restores originals when an install or removal was interrupted. Backups and the journal live under the launcher's data directory in `text-overlays`. The recovery action retains content-addressed backups. The overlay does not repair missing subtitles that require map changes or translate text embedded in textures. Playtesting is still needed to establish actual in-game coverage.
