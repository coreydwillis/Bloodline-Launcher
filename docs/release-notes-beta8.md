# Bloodline Launcher 0.1.0-beta.8

This release adds a build-specific startup guard for the verified Polish executable. It skips one camera traversal when the game's nested entity index is `-1`, preventing the observed unhandled `std::out_of_range` during startup. The original compatibility settings remain available.

**Check installation** now includes the latest matching Windows Application Error details when the local event log has them. The report includes the event time, game version, faulting module, exception code and fault offset. It does not include local file paths.

The updated bundled proxy was locally tested with the upstream compatibility hooks enabled and remained running for 30 seconds without reproducing the exception. Full gameplay and other game editions remain unverified.
