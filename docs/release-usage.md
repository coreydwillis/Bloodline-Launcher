# Bloodline Launcher

This unofficial launcher requires your own copy of Bloodline. No game, translation or music patch is included. Beta builds bundle the integrated compatibility proxy under `resources/portable-sui`.

Open `BloodlineLauncher.exe`. A single detected installation is selected at startup. Use **Game → Installed game** to select a different folder containing `Bloodline.exe`. The bundled fixes are on by default for the verified Polish executable and are applied before its first launch if needed. The toggle under **Compatibility** remembers your choice for each installation and restores your settings when re-enabled. Close the game before changing files. The proxy requires the Microsoft Visual C++ x86 runtime.

When Home shows **Install Bloodline**, select it to open the disc and ISO setup. **Choose Game** lets you browse to an existing installation. If a game is already selected, use **Game setup** to reach the installer. The launcher searches common local folders and mounted optical drives. Use **Scan again** or Browse to select another source. The progress dialog shows verification, extraction and compatibility setup. The launcher verifies the Polish MSI and cabinet, installs to `%LOCALAPPDATA%\Programs\Bloodline`, enables the bundled fixes and selects the game automatically. Existing files are never overwritten. The installer supports 2048-byte ISO 9660 images and mounted discs with the verified payload. Czech, Russian, BIN/CUE and MDF/MDS media remain unverified.

Choose a size from the **Display size** dropdown or select **Custom** to enter dimensions. This sets the aspect ratio and window dimensions used by the compatibility fix. Bloodline controls its render resolution. Display and Controls also contain gamma, mouse and focus settings.

Extras accepts separately supplied text and quieter-music patches. Back up or restore saves from **Game**.

To share logs, go to **Launcher → Troubleshooting → Open launcher data folder**. Send `launcher.log` for launcher activity and install stages, and `crash.log` if present for failures, exception details and abnormal game exit codes. Review both before sharing. The launcher records game process exits while it is open.

The launcher checks for updates on startup when enabled. Use **Launcher** to check manually or choose the stable or pre-release channel. Fresh beta installations select the pre-release channel. Updates are offered for installation after verification. The public repository supports anonymous checks. See [update details](updates.md) for optional authentication.

Keep the entire release folder together. Launcher settings and backups are stored under `%LOCALAPPDATA%\Psylaunch\bloodline` by default. Gameplay, playback and other editions still require testing.
