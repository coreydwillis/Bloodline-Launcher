# Bloodline Launcher 0.1.0-beta.14

Beta 14 keeps a clean Alt+F4 exit status out of `crash.log`. The verified game can return `0x80000006` (`STATUS_NO_MORE_FILES`) after a clean Alt+F4 close. The launcher still records that status in `launcher.log`.

When Bloodline exits with another nonzero code, the launcher now automatically saves a local diagnostics JSON under the launcher's `diagnostics` folder. It includes the matching Windows Error Reporting exception code, module, fault offset, process ID and report ID when Windows has recorded them. Nothing is uploaded automatically.

The settings pages were checked against the isolated Polish install. Display, input, compatibility and resource-cache values matched `dinput8.ini`, and the adapter launch plan used the selected game folder without preflight warnings. The game reached its English main menu in supervised launcher runs and remained there for more than two minutes.

The reported game crash remains open. In a later run, closing the game from the main menu reproduced an access violation (`0xC0000005`) followed by `0xC000041D`, both at fault offset `0x00012174`. The address lies in the game's window-close cleanup routine in the local decompilation. The launcher captured the matching Windows Error Reporting data automatically. A no-proxy control copy did not initialize, so the proxy has not been isolated as the cause.

All 72 launcher tests passed. The pinned Psylaunch consumer check, manifest lint and packaged release verification passed.
