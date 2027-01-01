# Bloodline Launcher

This unofficial launcher requires your own copy of Bloodline. No game, translation or music patch is included. Beta builds bundle the integrated compatibility proxy under `resources/portable-sui`.

Open `BloodlineLauncher.exe`. A single detected installation is selected at startup. Use **Game location** to select a different folder containing `Bloodline.exe`. On Compatibility, choose **Enable compatibility fixes** to use the bundled layer. The Polish executable is the only verified edition for managed fixes. Close the game before changing files. The proxy requires the Microsoft Visual C++ x86 runtime.

Use **Install game** to select an image or mounted `BLOODLIN.MSI` and an existing destination parent. The launcher searches common local folders and mounted optical drives. Use **Scan again** or Browse to select another source. The launcher verifies the Polish MSI and cabinet, creates a new `Bloodline` folder and enables the bundled fixes. Select that folder on **Game location** afterward. The installer supports 2048-byte ISO 9660 images and mounted discs with the verified payload. Czech, Russian, BIN/CUE and MDF/MDS media remain unverified.

Display and Controls contain aspect, gamma, mouse and focus settings. Aspect dimensions influence the compatibility fix and do not guarantee a rendering resolution.

The Language and Audio pages accept separately supplied, verified text and quieter-music patches. Voices are left unchanged. Saves can be backed up locally from the Saves page.

The launcher checks for updates on startup when enabled. Use **Launcher** to check manually or choose the stable or pre-release channel. Fresh beta installations select the pre-release channel. Updates are offered for installation after verification. While the project repository is private, checks require GitHub access through an authenticated `gh` CLI or the `BLOODLINE_GITHUB_TOKEN` environment variable. See [update details](updates.md).

Keep the entire release folder together. Launcher settings and backups are stored under `%LOCALAPPDATA%\Psylaunch\bloodline` by default. Gameplay, playback and other editions still require testing.
