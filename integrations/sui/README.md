# Sui compatibility source

This directory contains the source files and default configuration used by the launcher’s Windows compatibility layer. The initial code is from [SuiMachine’s Bloodline-Sui-Fix](https://github.com/SuiMachine/Bloodline-Sui-Fix), revision `cff765d67da3bcd66254a170c711d49001eb1fd7`. Credit and the MIT notice are retained in `LICENSE.md`.

Only the source, project definition, default INI and license are included. Upstream images, release binaries, debug symbols and personal Visual Studio settings are excluded. IniReader and Microsoft Detours remain separately pinned build dependencies with their own notices.

`source-manifest.json` records the imported files with line-ending-normalized SHA-256 hashes. The build stages these files into a pinned checkout, applies `tools/portable-sui.patch`, and builds the x86 proxy. Changes to the imported files require updating the manifest and recording the reason and attribution here. Keep launcher-specific changes in the patch or separate modules where practical.

The initial hooks target the verified Polish executable. The launcher gates installation by executable hash. Other editions and operating systems require separate validation.
