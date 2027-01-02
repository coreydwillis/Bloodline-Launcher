# Bloodline Launcher 0.1.0-beta.18

The Compatibility page now exposes individual switches for parent-folder creation, safe Exit, the camera guard, window handling, aspect correction, and gamma. Turn off **Apply all bundled fixes** to edit them. All remain enabled by default.

The bundled layer still reads `Bloodline.ini` beside the game. The folder fix corrects directory-name termination and can create missing parent folders. It does not sandbox the game or grant access outside Windows permissions. With parent creation off, the parent folders must already exist.

Disabling the safe Exit or camera guard can bring back the original freezes or crashes. The launcher preserves existing settings when upgrading the managed proxy. The new switches require the bundled compatibility layer for the verified Polish build.

The native proxy was compiled locally and launcher tests passed. In-game behavior for every combination still needs playtesting.
