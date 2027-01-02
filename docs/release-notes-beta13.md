# Bloodline Launcher 0.1.0-beta.13

Windows crash diagnostics now continue through recent Bloodline Application Error events until they find one with matching Windows Error Reporting details. If Windows has not written a matching WER record yet, the latest application error remains available as a fallback.

Added a regression test for delayed WER records. All 72 launcher tests pass.

The user's original logo-screen crash still cannot be confirmed from the current local Windows event history. A local debug-harness exit test reached the English main menu, though its instrumented process returned `0xFFFFFFFF` on closure, so it does not establish normal launcher exit behavior.
