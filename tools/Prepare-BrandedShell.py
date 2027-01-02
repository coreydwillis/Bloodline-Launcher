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
    shell = args.framework / "platforms/windows/Shell"
    form = (shell / "LauncherForm.cs").read_text(encoding="utf-8-sig")
    form = replace_once(form, '_manifest.UiStrings, SetStatus);\n            _activePrepDialog',
        '_manifest.UiStrings, SetStatus, OnInstallFinished);\n            _activePrepDialog')
    form = replace_once(form, '            dlg.Show(this);\n        }\n\n        void ShowOverflowMenu',
        """            BloodlineLog.Write(_session.DataDir, "Installation started.");
            dlg.ShowDialog(this);
        }

        void OnInstallFinished(PreparationResult result)
        {
            BloodlineLog.Write(_session.DataDir, result.LogText, !result.Ok, EffectiveGameDir());
            if (!result.Ok) return;
            object selected, message;
            List<string> missing;
            if (result.Result.TryGetValue("selectedGameDir", out selected) && selected is string &&
                Path.IsPathRooted((string)selected) && GameInstaller.HasFileMarkers((string)selected, _manifest, out missing))
                _session.SetGameDir((string)selected);
            RefreshAll();
            ShowPage("home");
            if (result.Result.TryGetValue("message", out message) && message is string)
                SetStatus((string)message);
        }

        void ShowOverflowMenu""")
    form = replace_once(form, '            _statusLabel.Text = message ?? "";',
        '            BloodlineLog.Write(_session.DataDir, message, false, EffectiveGameDir());\n            _statusLabel.Text = message ?? "";')
    form = replace_once(form, '            _homePanel.UpdateStatus(statusTitle, statusSub,',
        '            if (statusSub == "<GAME_DIR>") statusSub = "Game installation selected";\n'
        '            _homePanel.UpdateStatus(statusTitle, statusSub,')
    form = replace_once(form, '_homePanel.LaunchClicked += () => StartGame();',
        '''_homePanel.LaunchClicked += () =>
            {
                if (GameReady()) StartGame();
                else ShowPage("game");
            };''')
    form = replace_once(form, '_updateMessage, _session.IsVisible);', '_updateMessage, _session.IsVisible, ready);')
    form = replace_once(form, '                if (launchDict != null)\n                    launchDict["tabOrder"] = _homePanel.LaunchBtn.TabStop ? (long)_homePanel.LaunchBtn.TabIndex : -1L;',
        '''                if (launchDict != null)
                {
                    launchDict["title"] = _homePanel.LaunchBtn.TitleText;
                    launchDict["subtitle"] = _homePanel.LaunchBtn.SubtitleText;
                    launchDict["accessibleLabel"] = _homePanel.LaunchBtn.AccessibleName;
                    launchDict["accessibleDescription"] = _homePanel.LaunchBtn.AccessibleDescription;
                    launchDict["tabOrder"] = _homePanel.LaunchBtn.TabStop ? (long)_homePanel.LaunchBtn.TabIndex : -1L;
                }''')
    form = replace_once(form, '                                rd["tabOrder"] = (card.DesiredVisible',
        '                                rd["visible"] = card.DesiredVisible;\n'
        '                                rd["tabOrder"] = (card.DesiredVisible')
    form = replace_once(form, '            LaunchPlan plan;\n            try { plan = _session.AssembleLaunchPlan',
        '''            if (_runner != null) RunAdapterAction("ensure_compatibility");
            LaunchPlan plan;
            try { plan = _session.AssembleLaunchPlan''')
    form = replace_once(form, '                _gameProc = Process.Start(psi);',
        '                BloodlineLog.Write(_session.DataDir, "Starting Bloodline.");\n                _gameProc = Process.Start(psi);')
    form = replace_once(form, '            _procTimer.Stop();\n            _gameProc = null;',
        """            _procTimer.Stop();
            if (_gameProc != null)
            {
                int exitCode = _gameProc.ExitCode;
                // The verified game returns STATUS_NO_MORE_FILES after a clean Alt+F4 close.
                bool failure = exitCode != 0 && exitCode != unchecked((int)0x80000006);
                BloodlineLog.Write(_session.DataDir, "Bloodline exited with code " + exitCode +
                    " (0x" + exitCode.ToString("X8") + ").", failure);
                if (failure)
                {
                    // Capture the matching Windows Error Reporting details while they are recent.
                    RunAdapterAction("diagnose_game");
                }
            }
            _gameProc = null;""")
    # WinForms child bounds are viewport-relative after scrolling. Keep the
    # layout cursor in content coordinates and translate each placed control.
    start = form.index("        void LayoutPage(Panel page, string tabId)")
    end = form.index("        public void ShowPage(string pageId)", start)
    layout = form[start:end]
    layout = replace_once(layout, "            int y = Theme.S(16);",
                          "            int scrollY = page.AutoScrollPosition.Y;\n            int y = Theme.S(16);")
    layout = replace_once(layout, "sec.Key.SetBounds(pad, y, contentW, Theme.S(24));",
                          "sec.Key.SetBounds(pad, y + scrollY, contentW, Theme.S(24));")
    layout = replace_once(layout, "card.Location = new Point(pad, y);",
                          "card.Location = new Point(pad, y + scrollY);")
    layout = layout.replace(", y,", ", y + scrollY,")
    form = form[:start] + layout + form[end:]
    form = replace_once(form,
        "                        if (!_tabSections.TryGetValue(pageId, out sections)) continue;\n                        foreach (var sec in sections)",
        """                        if (!_tabSections.TryGetValue(pageId, out sections)) continue;
                        Panel scrollPage;
                        if (_tabPages.TryGetValue(pageId, out scrollPage))
                        {
                            scrollPage.AutoScrollPosition = new Point(0, scrollPage.DisplayRectangle.Height);
                            LayoutPage(scrollPage, pageId);
                            LayoutPage(scrollPage, pageId);
                            scrollPage.AutoScrollPosition = Point.Empty;
                            foreach (var section in sections)
                            {
                                if (!section.Key.Visible) continue;
                                if (Math.Abs(section.Key.Top - Theme.S(16)) > 2)
                                    problems.Add(pageId + " at " + testSize + ": first section displaced after scrolling");
                                break;
                            }
                            LayoutPage(scrollPage, pageId);
                        }
                        foreach (var sec in sections)""")
    (args.output / "LauncherForm.cs").write_text(form, encoding="utf-8")

    home = (shell / "HomePanel.cs").read_text(encoding="utf-8-sig")
    home = replace_once(home, 'Func<IDictionary<string, object>, bool> isVisible)',
                        'Func<IDictionary<string, object>, bool> isVisible, bool gameReady)')
    home = replace_once(home, '            LaunchBtn.AccessibleName = LaunchBtn.TitleText;',
        '''            if (!gameReady && launchState == "idle") LaunchBtn.TitleText = "Install Bloodline";
            LaunchBtn.SubtitleText = gameReady ? _manifest.Home.LaunchSubtitle : "Install from disc or ISO";
            LaunchBtn.AccessibleName = LaunchBtn.TitleText;
            LaunchBtn.AccessibleDescription = LaunchBtn.SubtitleText;
            LaunchBtn.Invalidate();''')
    home = replace_once(home, 'bool vis = isVisible(card.Spec.VisibleWhen);',
                        'bool vis = isVisible(card.Spec.VisibleWhen) && (gameReady || card.Spec.Id != "install_game");')
    (args.output / "HomePanel.cs").write_text(home, encoding="utf-8")

    dialog = (shell / "LifecycleDialogs.cs").read_text(encoding="utf-8-sig")
    dialog = replace_once(dialog, 'Action<string> onStatus)', 'Action<string> onStatus, Action<PreparationResult> onFinished)')
    dialog = replace_once(dialog, 'Text = Ui("ui.prep.title");', 'Text = "Install Bloodline";')
    dialog = replace_once(dialog, 'Text = Ui("ui.prep.starting"),', 'Text = "Checking installation media...",')
    dialog = replace_once(dialog, 'Text = Ui("ui.prep.failed");', 'Text = "Installation failed";')
    dialog = replace_once(dialog, 'FormClosing += (s, e) => { if (!_finished) _coord.Cancel(); };',
                          'FormClosing += (s, e) => { if (!_finished) e.Cancel = true; };')
    dialog = replace_once(dialog, 'Text = Ui("ui.prep.cancel"), Accent = true', 'Text = Ui("ui.prep.close"), Accent = true, Enabled = false')
    dialog = replace_once(dialog, 'Text = Ui("ui.prep.hide")', 'Text = Ui("ui.prep.hide"), Visible = false')
    dialog = replace_once(dialog, '                            _finished = true;',
        '                            _finished = true;\n                            _btnCancel.Enabled = true;\n                            onFinished(res);')
    dialog = replace_once(dialog, '                                if (_onStatus != null) _onStatus(Ui("ui.home.status.ready"));\n', '')
    (args.output / "LifecycleDialogs.cs").write_text(dialog, encoding="utf-8")

    program = (shell / "Program.cs").read_text(encoding="utf-8-sig")
    program = replace_once(program, '            string tempToClean = null;', """            string tempToClean = null;
            string logDir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Psylaunch", "bloodline");""")
    program = replace_once(program, '                Directory.CreateDirectory(dataDir);', """                Directory.CreateDirectory(dataDir);
                logDir = dataDir;
                if (!isDemo && !play && string.IsNullOrEmpty(dumpPath) && string.IsNullOrEmpty(snapDir))
                {
                    BloodlineLog.Write(logDir, "Bloodline Launcher " + manifest.ProductVersion + " started.");
                    Application.ThreadException += (s, e) => BloodlineLog.Write(logDir, e.Exception.ToString(), true);
                    AppDomain.CurrentDomain.UnhandledException += (s, e) =>
                        BloodlineLog.Write(logDir, Convert.ToString(e.ExceptionObject), true);
                }""")
    program = replace_once(program, '                Console.Error.WriteLine(ex.Message);',
                           '                BloodlineLog.Write(logDir, ex.ToString(), true);\n                Console.Error.WriteLine(ex.Message);')
    (args.output / "Program.cs").write_text(program, encoding="utf-8")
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
