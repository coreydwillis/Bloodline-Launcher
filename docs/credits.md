# Credits

The Windows compatibility layer starts with [SuiMachine’s Bloodline-Sui-Fix](https://github.com/SuiMachine/Bloodline-Sui-Fix). SuiMachine’s work includes the window handling, aspect ratio, path initialization and caching, mouse timing, Alt+Tab and gamma hooks. The imported source is MIT-licensed. Its notice lives in `integrations/sui/LICENSE.md` and is included in packaged compatibility builds.

The launcher adds game-local path configuration, installation and recovery, settings integration, and test tooling. These additions have their own validation requirements. The original hooks have only been verified against the inspected Polish executable.

The compatibility build also uses [IniReader](https://github.com/ThirteenAG/IniReader) and [Microsoft Detours](https://github.com/microsoft/Detours). Their notices are included with the release. Bloodline and its game assets belong to their respective rights holders.
