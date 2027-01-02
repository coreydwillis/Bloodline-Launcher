# Bloodline Launcher 0.1.0-beta.11

This release expands **Check installation** crash diagnostics with the Windows event record number, process ID and creation time, Windows Error Reporting ID, and application and module timestamps. Local paths remain excluded from the report.

The added fields were verified against a real local Windows Application Error record. The crash-event parser tests and all 70 launcher tests pass. The local Polish game copy reached gameplay in the preceding playtest, though this diagnostics update does not change game runtime behavior.

Full gameplay, other game editions and the reported menu Exit behavior remain unverified.
