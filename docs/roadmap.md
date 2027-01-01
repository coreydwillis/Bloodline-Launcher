# Implementation roadmap

## Direction

Integrate the useful, credited compatibility code into the launcher and maintain a professional, minimal source distribution. Preserve original behavior by default. Keep gameplay changes optional, reversible and separately tested.

Prioritize Windows compatibility and edition verification first. Investigate Wine/Proton with the original executable and the integrated proxy, recording results per version. Evaluate native Linux and macOS paths only after assessing engine dependencies and whether source recovery or a compatible reimplementation is feasible. No native port is currently available.

For gameplay enhancements, identify reproducible issues and establish baseline behavior before adding opt-in fixes. Potential areas include subtitle timing, input options, loading behavior and accessibility. Track each change by edition, evidence, default behavior and rollback procedure. Avoid promising gameplay options that have not been validated.

## Current progress

The [Windows beta](windows-beta.md) packages the basic launcher and integrated compatibility layer. Verified Polish ISO extraction and automatic fix setup passed an isolated frozen-adapter test. Additional media formats, full gameplay and native platform builds remain open.

The Windows Psylaunch manifest, adapter, Sui configuration editor and fix manager are implemented. The framework build, manifest lint, UI tree and fixture tests pass. An isolated Polish extraction reached the installation check with upstream Sui and reached the main menu with the [portable Sui experiment](playtest.md). The [headless PsyNet UI preview](psynet-ui.md) passes its contract test. See [development notes](launcher.md) for limitations and build instructions.

The [English text overlay](localization.md) now supports preview, backup, restore and interrupted-operation recovery. Its selected files match paths in the Polish MSI. In-game translation coverage remains untested.

Local [save snapshots](saves.md) cover the reported save folder and configuration files. Restore preserves a backup of existing files. In-game save and reload testing remains open.

The optional [quieter-music patch](audio.md) has a verified Polish file set and reversible installation. In-game playback still needs testing.

The Windows [release build](launcher.md#build-a-release-folder) packages the adapter runtime and verifies its protocol and the shell UI tree. Distribution review and real installation testing remain open.

The [PsyNet UI renderer and menu bridge](psynet-ui.md) pass isolated tests. A separate [experimental Sui overlay](overlay-experiment.md) builds and has a prepared Polish test copy. Game rendering, input routing and gamma application remain to be validated.

## 1. Establish a clean baseline

1. Inspect disc trees and install each edition into a separate user-writable test directory. Record installer requirements, executable names, versions, hashes and file layout.
2. Run the unmodified game without elevation. Record startup, menu, first level, save/load, alt-tab, exit, loading times and any Explorer effects. Stop a test if it affects the desktop.
3. Compare Polish, Czech and Russian files and identify the English-patched set's changes. Keep a clean copy and document all writes.

## 2. Compatibility

Review Sui's source and license, including x86 dependencies and proxy loading. Test an independently built or verified release on a disposable Polish install first. Check window selection, aspect ratio, resolution, input, gamma, save paths and loading. Test other editions separately. Do not overwrite an existing dinput8.dll or silently stack hooks. Use backups, hashes, atomic replacement and rollback.

## 3. Launcher

Implement Psylaunch game definition and adapter after checking the pinned framework schema. Integrate PsyUI according to its available local contract. Detect or browse to an installed copy, verify editions, preview changes, launch with an explicit working directory and capture redacted diagnostics. Default to the original game with only validated compatibility fixes. Disable unsupported controls.

## 4. Optional settings

Investigate resolution, aspect ratio, gamma, input sensitivity, window behavior, volume, subtitles and save backups. Expose only settings backed by confirmed game or fix behavior. Add presets and per-setting reset. Frame limiting, FOV, controller support and accessibility options require separate validation. Keep gameplay changes opt-in.

## 5. Text localization

Use the English subtitles and relevant text/texture changes only after reviewing their provenance and permissions. Never install generated dubbing. Preserve original voices. Compare map changes against clean Polish and Czech files, test missing subtitles and cutoffs, and verify fonts and save compatibility. Track translation credits and obtain redistribution permission before bundling.

## 6. Release gates

Test clean and modified editions, install/uninstall/rollback, paths with spaces and non-ASCII characters, non-admin operation, existing mods, corrupted files, interrupted writes, save/load and full-game progression. Test Windows first. Evaluate Wine/Proton later using a tested compatibility matrix. Ship no proprietary game files. Publish only verified fixes and clear limitations.
