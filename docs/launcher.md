# Launcher integration

Psylaunch owns native shells and the game definition specifies settings, strings, capabilities and a JSON-over-stdio adapter. The public [Starlight Odyssey example](https://github.com/coreydwillis/Psylaunch/tree/main/examples/starlight-odyssey) demonstrates schema version 1 and protocol version 1. Brain Tumbler provides a related consumer reference.

## Proposed responsibilities

- Game definition: Home, Display, Input, Audio, Language, Fixes and Diagnostics pages. Multiplayer remains disabled because the original game is single-player.
- Adapter: detect user-selected installations, verify known hashes, report unknown editions, prepare reversible fixes and produce a launch plan with executable, argument list, working directory and environment.
- Compatibility layer: integrate Sui's fix only after verifying its configuration and redistribution terms. Resolve proxy conflicts explicitly. Store backups and a manifest outside the game folder.
- Localization: separate text, map and texture components from audio. Never copy the English dubbing folder. Record provenance and credits for each component.
- PsyUI: verify its actual API and ownership with the maintainer's local sources before choosing components. Avoid duplicating UI already provided by Psylaunch.

## Open decisions

Pin a real Psylaunch release with its commit and archive checksum after confirming the build contract. No fake lockfile or unverified edition hashes are supplied. Windows is the first target. Cross-platform native launcher support alone does not establish game compatibility on macOS or Linux.

## Prototype

`launcher/adapter.py` implements a small read-only subset of the protocol. It accepts a selected folder, looks for the provisional Bloodline.exe marker and produces a Windows launch plan. It reports every edition as unknown, performs no installation or patching, and has no automatic discovery yet. The executable name is a candidate pending installation inspection. The adapter has not been validated against a running Psylaunch shell.

Run the fixture tests with `py -3 -m unittest discover -s tests`.
