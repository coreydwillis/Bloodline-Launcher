# Local diagnostics

Select the game folder in Game and choose **Check installation**. The launcher writes a JSON report under the `diagnostics` directory in its data folder. The status message gives the report path. Reports are created locally and are never uploaded.

The report includes the executable fingerprint, recognized edition, managed fix status, presence of known save and configuration paths, static PE import names and locations, redacted compatibility settings, and the latest matching Windows Application Error entry when available. Crash details include the event time and record number, game version and timestamp, faulting module and timestamp, exception code, fault offset, process ID and creation time, and Windows Error Reporting ID. When a matching Windows Error Reporting event is present, the report also includes its event name, bucket identifiers, status and event record number. It omits local file paths, attached dump-file paths and user data contents. Review a report before sharing it.

The report also lists x86 Visual C++ runtime imports absent from the game and Windows system folders. Launch preflight warns about these imports when a verified Sui proxy is present. A DLL may still be available through another Windows loader search location.

The report checks the game folder and the appropriate Windows system folder. Windows crash details depend on the local Application event log and may be unavailable after log rotation or when Windows has not recorded an application error. It cannot establish whether every DLL will load, detect all runtime dependencies, or validate gameplay. The same read-only inspection is available from the command line.

```powershell
py -3 tools/Inspect-GameRuntime.py 'C:\path\to\Bloodline'
```
# Windows crash event selection

When several recent Bloodline crashes are present, diagnostics prefer the newest Application Error event that has a matching Windows Error Reporting record. If no crash has a matching WER record yet, the newest Application Error event is reported. This accounts for WER details arriving after the initial crash event.
