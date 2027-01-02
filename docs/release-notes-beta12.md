# Bloodline Launcher 0.1.0-beta.12

This release correlates Windows Error Reporting Event 1001 records with the matching Application Error Event 1000 report ID. **Check installation** now includes path-free WER classification and bucket identifiers when available. Dump attachments and WER store paths are excluded.

The parser was tested against the local Windows event log and confirmed to return the paired APPCRASH details without exposing local paths. All 71 launcher tests pass. A debugger-launched isolated Polish game copy reached its English main menu and gameplay without reproducing the reported startup crash.

The user-reported logo-screen crash remains unverified on the affected installation. Full gameplay, other game editions and the reported menu Exit behavior remain unverified.
