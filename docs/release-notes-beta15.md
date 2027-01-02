# Bloodline Launcher 0.1.0-beta.15

This beta adds a narrowly matched safe-exit path for the verified Polish 1.0.0.0 game executable. It intercepts the main-menu Exit callback only when the expected executable address and instruction signature match, then lets Windows reclaim the process instead of entering the game's crashing window-close teardown. Other game builds do not receive this exit hook.

Launcher diagnostics now record the game process exit code and preserve local launch diagnostics when a nonzero exit is observed. Diagnostics remain on the user's computer and are not uploaded automatically.

The isolated beta15 test build reached the main menu and exited with code 0 in a supervised run. A separate run returned code 0x487A without a Windows crash report, so that result remains under observation.

All 75 launcher tests passed. The packaged launcher and Windows installer were built and verified locally.
