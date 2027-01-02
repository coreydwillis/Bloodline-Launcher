# Bloodline Launcher 0.1.0-beta.10

This release fixes Windows crash-event collection in Check installation. `wevtutil` returns separate XML documents for each Event 1000 record, and the launcher now parses those records together. Results are matched to the selected Bloodline installation when Windows provides the executable path, preventing unrelated Bloodline crashes from being reported.

The parser was tested against concatenated Windows event records and against the local Windows event feed. The local managed beta 9 game copy reached playable gameplay with the English text overlay enabled. The menu Exit action was not verified during this test.

Full gameplay, other game editions and the reported menu Exit behavior remain unverified.
