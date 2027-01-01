# Save and configuration snapshots

[PCGamingWiki](https://www.pcgamingwiki.com/wiki/Bloodline) lists the game folder's `Save` directory, `Default.cfe`, and `system.cfg`. The Saves page copies these files into a new timestamped directory under the launcher's `save-snapshots` data folder. The snapshot includes a manifest and the game executable's SHA-256. No game files are included in the repository.

Close the game before creating or restoring a snapshot. Choose the directory containing `snapshot.json` in the Saves page to restore it. Restore verifies the executable fingerprint and each snapshot file, then backs up the current files before writing. Extra saves are retained. Linked paths and invalid filenames are rejected.

Each file is replaced individually. A failure can leave a partial restore. The pre-restore snapshot remains available for recovery. Saves made in the game have not yet been tested through a full save and reload cycle.

The current Psylaunch action interface waits for the adapter. Large snapshots or slow drives can make the launcher temporarily unresponsive. The adapter timeout is five minutes. An interrupted snapshot without `snapshot.json` is incomplete and cannot be restored.
