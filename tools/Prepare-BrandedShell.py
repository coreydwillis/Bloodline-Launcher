"""Stage the small Bloodline-specific changes to the pinned Psylaunch shell."""
import argparse
import json
from pathlib import Path


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Psylaunch source changed; expected one occurrence of {old!r}")
    return text.replace(old, new, 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("framework", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    core = args.framework / "platforms/windows/Core"
    args.output.mkdir(parents=True, exist_ok=True)
    version = json.loads(args.manifest.read_text(encoding="utf-8"))["product"]["version"]
    import re
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:-(?:alpha|beta|rc)\.\d+)?", version):
        raise ValueError("Unsupported product version")
    updater = (core / "SelfUpdater.cs").read_text(encoding="utf-8-sig")
    updater = replace_once(updater,
        'string dl = ad.TryGetValue("browser_download_url", out dlObj) && dlObj is string ? (string)dlObj : "";',
        'string dl = ad.TryGetValue("browser_download_url", out dlObj) && dlObj is string ? (string)dlObj : "";\n'
        '                        object apiObj;\n'
        '                        if (ad.TryGetValue("url", out apiObj) && apiObj is string && BloodlineGitHubAuth.IsAssetUrl((string)apiObj)) dl = (string)apiObj;')
    updater = replace_once(updater, 'for (int hop = 0; hop < 6; hop++)\n            {',
        'for (int hop = 0; hop < 6; hop++)\n            {\n'
        '                var effectiveHeaders = BloodlineGitHubAuth.HeadersFor(current, headers);')
    if updater.count("foreach (var kv in headers)") != 2:
        raise ValueError("Unexpected Psylaunch header handling")
    updater = updater.replace("foreach (var kv in headers)", "foreach (var kv in effectiveHeaders)")
    (args.output / "SelfUpdater.cs").write_text(updater, encoding="utf-8")
    drivers = (core / "Drivers.cs").read_text(encoding="utf-8-sig")
    if "-" in version:
        drivers = replace_once(drivers, 'UpdateChannel = "stable";\n            CheckUpdatesOnStart = true;',
                               'UpdateChannel = "prerelease";\n            CheckUpdatesOnStart = true;')
    (args.output / "Drivers.cs").write_text(drivers, encoding="utf-8")
    form = (args.framework / "platforms/windows/Shell/LauncherForm.cs").read_text(encoding="utf-8-sig")
    start = form.index('else if (!string.IsNullOrEmpty(binding.ActionId) && _runner != null)')
    end = form.index('        void GenerateProblemReport()', start)
    action = form[start:end]
    action = replace_once(action, '                    object msg, refObj;', '''                    object selected;
                    if (res.Result.TryGetValue("selectedGameDir", out selected) && selected is string)
                    {
                        string path = (string)selected;
                        List<string> missing;
                        if (Path.IsPathRooted(path) && GameInstaller.HasFileMarkers(path, _manifest, out missing))
                        {
                            _session.SetGameDir(path);
                            RefreshAll();
                        }
                    }
                    object msg, refObj;''')
    form = form[:start] + action + form[end:]
    (args.output / "LauncherForm.cs").write_text(form, encoding="utf-8")
    numeric = version.split("-")[0] + ".0"
    (args.output / "AssemblyInfo.cs").write_text(
        'using System.Reflection;\n'
        '[assembly: AssemblyTitle("Bloodline Launcher")]\n'
        '[assembly: AssemblyProduct("Bloodline Launcher")]\n'
        '[assembly: AssemblyDescription("Bloodline game launcher")]\n'
        f'[assembly: AssemblyVersion("{numeric}")]\n'
        f'[assembly: AssemblyFileVersion("{numeric}")]\n'
        f'[assembly: AssemblyInformationalVersion("{version}")]\n', encoding="utf-8")


if __name__ == "__main__":
    main()
