# Bloodline Launcher 0.1.0-beta.9

This release updates previously launcher-managed portable compatibility fixes before game launch. Beta.8 installations that retained the earlier proxy now receive the corrected startup guard automatically. The upgrade verifies the recorded managed files and bundled build, replaces only the proxy DLL, and preserves the existing `dinput8.ini` and `Bloodline.ini`.

The startup guard checks the nested entity index that reached `std::vector::at` as `-1` during the observed crash. Installation diagnostics continue to include matching Windows Application Error details when available, without local file paths.

The upgrade path was tested against the local beta.8 managed installation. The game stayed running for 30 seconds after migration with the existing camera setting and configuration preserved. Full gameplay and other game editions remain unverified.