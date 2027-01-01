# Launcher updates

Bloodline Launcher uses Psylaunch's GitHub Releases updater. The **Launcher** page provides startup checks, a stable or pre-release channel, a manual check and a redacted problem report. Startup checks are rate-limited to once per 24 hours. The launcher offers an update for installation after checking its SHA-256. The user chooses when to install it.

Fresh beta builds default to the pre-release channel. Existing launcher state keeps its previous selection. Beta 1 and beta 2 did not include the updater, so moving from either requires a manual installation.

## Private repository access

The repository is currently private. The Windows shell can use an existing authenticated GitHub CLI session or the `BLOODLINE_GITHUB_TOKEN` environment variable. The account or token needs read access to this repository's releases. A fine-grained token with repository Contents read access is sufficient. The launcher never includes a token in its package. Prefer a credential-manager-backed `gh` session. Set an environment token only for the launcher process when needed.

The Bloodline-specific authentication helper sends credentials only to the repository's HTTPS GitHub API endpoints. It removes authorization on redirects to asset hosts. The updater retains Psylaunch's trusted-host checks and verifies release asset hashes. A private repository requires authenticated access on every installation. Use the manual check to diagnose access failures. Once the repository is public, anonymous checks can work without credentials.

## Build update assets

Run `./tools/Build-Release.ps1` on Windows with Inno Setup 6 installed. The script produces the portable release directory and a sibling directory ending in `-updater` containing the installer and `SHA256SUMS`. The installer is built with the same packaged files and launches without administrator rights. Installers support the silent arguments used by Psylaunch. An existing writable portable folder can also receive an update.

For an already verified release directory, run `./tools/Build-UpdaterInstaller.ps1 -ReleaseDir <release-folder> -OutputDir <new-output-folder>`. Use `-Compiler` to specify `ISCC.exe` when it is installed elsewhere. Review Inno Setup's license for your distribution use.

Publish the installer named `bloodline-<version>-windows-x64.exe` and its `SHA256SUMS` together on the matching GitHub release tag. Use the corresponding architecture for other builds. Mark beta releases as pre-releases. The updater uses the asset prefix, platform and architecture to select the installer. Keep portable archives under a different prefix so they cannot be selected as installers.

Psylaunch stages a backup before running the installer and checks startup health after restarting. Automatic checks require access to GitHub. Self-installation also requires write access to the launcher directory. If that directory is read-only, the launcher opens the release page instead. Release installers are unsigned until a signing certificate is configured.

## Verification

`./tools/Test-BrandedUpdater.ps1` checks version ordering, channel filtering, installer selection, hash verification and credential scope without network access. Add `-Live` to check release metadata and a small asset in the private repository. The test does not install an update.
