# Bloodline Launcher 0.1.0-beta.16

This update addresses a launch warning that appeared when a new launcher data folder encountered compatibility files already installed in the selected game folder. Before launching, the launcher now verifies the game executable and compares the proxy, configuration and portable path file byte-for-byte with the current bundled build. It records ownership only when every check matches.

Modified, incomplete or unknown files are left untouched and remain unverified. The launcher will not bypass that warning automatically.

The beta15 safe-exit callback remains limited to the verified Polish 1.0.0.0 executable. A supervised test of that build closed cleanly with exit code 0. One separate test returned 0x487A without a Windows crash report, and remains under observation.

All launcher tests and packaged-release checks passed locally.
