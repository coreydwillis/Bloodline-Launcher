# Bloodline Launcher 0.1.0-beta.17

The Compatibility page now lists the bundled fixes and their current states. **Apply all bundled fixes** is enabled by default for a clean supported installation. Turn it off to select optional fixes individually. Required fixes remain visible with an explanation of why they stay enabled. Existing individual settings are preserved when upgrading.

Mouse timing and Alt+Tab can now be selected independently. The compatibility layer retains the focus handling needed for Alt+Tab when mouse timing correction is off.

Compatibility verification preserves valid user settings in `dinput8.ini`. The launcher requires the verified Polish 1.0.0.0 executable, the exact current bundled proxy, and the exact generated `Bloodline.ini` path shim. It validates the recognized settings and records the existing configuration bytes without rewriting them.

Modified or unknown proxy and path files are never adopted or changed. An invalid or unrecognized INI also remains unverified and requires review.

The signature-checked safe Exit callback for the verified Polish executable remains included. The unexplained `0x487A` run is still tracked separately.

All launcher tests and packaged-release checks passed locally.
