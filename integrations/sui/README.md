# Sui compatibility source

This directory contains the source files and default configuration used by the launcher’s Windows compatibility layer. The initial code is from [SuiMachine’s Bloodline-Sui-Fix](https://github.com/SuiMachine/Bloodline-Sui-Fix), revision `cff765d67da3bcd66254a170c711d49001eb1fd7`. Credit and the MIT notice are retained in `LICENSE.md`.

Only the source, project definition, default INI and license are included. Upstream images, release binaries, debug symbols and personal Visual Studio settings are excluded. IniReader and Microsoft Detours remain separately pinned build dependencies with their own notices.

`source-manifest.json` records the imported files with line-ending-normalized SHA-256 hashes. The build stages these files into a pinned checkout, applies `tools/portable-sui.patch`, and builds the x86 proxy. Changes to the imported files require updating the manifest and recording the reason and attribution here. Keep launcher-specific changes in the patch or separate modules where practical.

The initial hooks target the verified Polish executable. The launcher gates installation by executable hash. Other editions and operating systems require separate validation.

The launcher adds a Polish-build-specific guard before the camera traversal. Local Windows debugging showed that a nested child can supply entity index `-1` to `std::vector::at`, which throws `std::out_of_range` before the game reaches its own bounds handling. The guard skips that traversal for the invalid entity and preserves the remaining upstream hooks and defaults. It is installed only when the executable has the verified Polish image base and expected instruction bytes.

The launcher also checks for the exact verified Polish executable's Exit callback. Windows Error Reporting captured an access violation at `Bloodline+0x12174` in its `WM_CLOSE` cleanup routine. The narrow Exit hook ends the process when that exact callback posts `WM_CLOSE`, avoiding the faulty virtual cleanup call. Other `WM_CLOSE` messages continue through the original API. The hook is enabled only when both the executable image base and the callback instruction bytes match the verified build.
