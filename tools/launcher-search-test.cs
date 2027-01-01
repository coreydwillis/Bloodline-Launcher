using System;
using System.Linq;
using Psylaunch;

internal static class LauncherSearchTest
{
    static int Main(string[] args)
    {
        var manifest = ManifestLoader.Load(args[0], "windows", null, args[1]);
        string[,] cases = {
            { "brightness", "gamma" }, { "mouse speed", "sensitivity" },
            { "widescreen", "display_size" }, { "resolution", "display_size" },
            { "alt tab", "alt_tab" }, { "English subtitles", "text_source" },
            { "quieter music", "music_source" }, { "save backup", "backup_saves" },
            { "dll", "diagnose_game" }, { "portable", "compat_enabled" }
        };
        for (int i = 0; i < cases.GetLength(0); i++)
        {
            var hits = SettingsSearch.Search(manifest, cases[i, 0], 100);
            if (!hits.Any(hit => hit.ControlId == cases[i, 1]))
            {
                Console.Error.WriteLine("Missing search result: " + cases[i, 0] + " -> " + cases[i, 1]);
                return 1;
            }
        }
        Console.WriteLine("Launcher search checks passed.");
        return 0;
    }
}
