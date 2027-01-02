# Bloodline Launcher

Unofficial preservation and launcher research for Zima Software's Windows survival horror game *Bloodline* (2004–2005). The goal is to retain the original game and presentation, fix compatibility issues, and offer optional enhancements through Psylaunch and PsyUI conventions.

## Status

The [Windows beta](docs/windows-beta.md) provides the basic Psylaunch launcher, integrated compatibility controls and verified Polish ISO extraction. Native macOS and Linux builds depend on the [Bloodline-Decomp](https://github.com/coreydwillis/Bloodline-Decomp) research project.

Windows launcher prototype with a Psylaunch manifest, a tested adapter and an integrated compatibility layer based on SuiMachine’s work. Gameplay and cross-edition compatibility remain untested. Start with the [research index](docs/research.md), [disc inventory](docs/discs.md), and [implementation plan](docs/roadmap.md).

## Build the launcher

Follow the [development guide](docs/launcher.md) to check out Psylaunch and run `.\tools\Build-Launcher.ps1 -Run`. Select your installed game folder in Game. Use Compatibility to enable the integrated fixes and adjust settings. Close the game before making changes.

The [Ollama workflow](docs/ollama-workflow.md) provides an optional local code-review worker for development.

The integrated compatibility layer builds on [SuiMachine’s Bloodline-Sui-Fix](https://github.com/SuiMachine/Bloodline-Sui-Fix). It addresses the reported Explorer/taskbar issue and several path, display and input problems. The launcher verifies the Polish executable before enabling the fixes. Other editions remain unverified. See [credits](docs/credits.md).

Project discussion is tracked in [roadmap issue #1](https://github.com/coreydwillis/coreydwillis.github.io/issues/1).

The Language page previews and installs the supplied [English text overlay](docs/localization.md) with backup and recovery. It leaves voices, maps and textures untouched.

See the [English patch inventory](docs/english-patch-inventory.md) for per-file details and the [multi-edition profile investigation](docs/multi-edition-profiles.md) for the proposed way to combine assets from different releases while preserving a restorable base install.

The Saves page supports local [save and configuration snapshots](docs/saves.md).

The Audio page can install the supplied [quieter-music patch](docs/audio.md) with backup and recovery. It excludes the separate dubbing files.

Use **Check installation** on the Game page for [local diagnostics](docs/diagnostics.md).

See the [beta 10 release notes](docs/release-notes-beta10.md) for the Windows crash-event parser fix and test scope.

An isolated Polish test copy has been prepared locally. A [portable Sui build](docs/playtest.md) provides game-local path configuration for extracted copies. Its runtime behavior remains under test.

The repository contains no game assets or fix binaries. The [curated compatibility source](integrations/sui/README.md) excludes upstream images and release artifacts. The [release build](docs/launcher.md#build-a-release-folder) produces `BloodlineLauncher.exe`, bundles the adapter runtime and includes the portable Sui proxy with its notices. [Update packaging](docs/updates.md) produces a Windows installer for the launcher’s update flow. The [PsyNet UI preview](docs/psynet-ui.md) includes a tested OpenGL renderer and a single-player menu bridge. An [experimental Sui overlay](docs/overlay-experiment.md) is built separately and awaits in-game testing.

## Local research

Disc images and extracted community patches belong outside version control. The workspace may contain them alongside this repository. Use your own legally obtained game copy. The inventory tool reads ISO 9660 and MODE1/2352 BIN images without modifying them:

```powershell
.\tools\Get-DiscInventory.ps1 -Path 'C:\path\to\disc.iso'
.\tools\Get-DiscInventory.ps1 -Path 'C:\path\to\disc.bin' -Sha256
```

MDF/MDS support is not implemented. The tool does not mount, install or patch anything. See the plan for isolated installation and compatibility tests.

## Direction

Use the original Windows executable first. Validate the integrated fixes against clean installs, keep original files backed up, and make optional changes reversible. Investigate Wine and Proton, then assess native ports and opt-in gameplay enhancements as evidence permits. English support should use text and subtitles with original voices. No AI-generated voiceovers are included or planned.

The framework integration is described in [launcher notes](docs/launcher.md). This project is unofficial and contains no game assets.
