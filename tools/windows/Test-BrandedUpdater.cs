using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using System.Text.RegularExpressions;
using System.Text;
using Psylaunch;

static class TestBrandedUpdater
{
    static void Check(bool condition, string message)
    {
        if (!condition) throw new Exception(message);
    }

    static int Main(string[] args)
    {
        if (args.Length > 0 && args[0] == "--live")
        {
            var bytes = SelfUpdater.FetchTrustedBytes("https://api.github.com/repos/coreydwillis/Bloodline-Launcher/releases?per_page=1");
            Check(Encoding.UTF8.GetString(bytes).Contains("\"tag_name\""), "Private release metadata unavailable");
            var release = SelfUpdater.CheckForUpdates("coreydwillis/Bloodline-Launcher", "v0.0.0", "", true);
            Check(release != null, "No release available for live check");
            foreach (var asset in release.Assets)
            {
                if (!asset.Name.EndsWith(".sha256", StringComparison.OrdinalIgnoreCase)) continue;
                Check(BloodlineGitHubAuth.IsAssetUrl(asset.Url), "Private asset API URL unavailable");
                Check(Regex.IsMatch(Encoding.UTF8.GetString(SelfUpdater.FetchTrustedBytes(asset.Url)), @"[0-9a-fA-F]{64}"), "Private asset download failed");
                Console.WriteLine("Live private release metadata and asset checks passed.");
                return 0;
            }
            Console.WriteLine("Live release metadata passed; no .sha256 test asset available.");
            return 0;
        }
        Environment.SetEnvironmentVariable("BLOODLINE_GITHUB_TOKEN", "test-token");
        var original = new Dictionary<string, string> { { "User-Agent", "test" } };
        string api = "https://api.github.com/repos/coreydwillis/Bloodline-Launcher/releases/assets/123";
        var headers = BloodlineGitHubAuth.HeadersFor(api, original);
        Check(headers["Authorization"] == "Bearer test-token", "Missing scoped authorization");
        Check(headers["Accept"] == "application/octet-stream", "Missing binary accept header");
        Check(!BloodlineGitHubAuth.HeadersFor("https://release-assets.githubusercontent.com/file", original).ContainsKey("Authorization"), "Token leaked to asset host");
        Check(!BloodlineGitHubAuth.HeadersFor("https://api.github.com/repos/other/repo/releases", original).ContainsKey("Authorization"), "Token leaked to another repository");
        Check(!BloodlineGitHubAuth.IsAssetUrl(api + "?redirect=1"), "Accepted unexpected asset URL");
        Check(SelfUpdater.CompareSemver("v0.1.0-beta.3", "v0.1.0-beta.2") > 0, "Version ordering failed");
        var payload = Encoding.UTF8.GetBytes("installer fixture");
        string hash;
        using (var sha = SHA256.Create()) hash = BitConverter.ToString(sha.ComputeHash(payload)).Replace("-", "").ToLowerInvariant();
        var mockAsset = new Dictionary<string, object> {
            { "name", "bloodline-0.1.0-beta.3-windows-x64.exe" }, { "url", api },
            { "browser_download_url", "https://github.com/coreydwillis/Bloodline-Launcher/releases/download/test/setup.exe" },
            { "digest", "sha256:" + hash }
        };
        var mockRelease = new Dictionary<string, object> {
            { "tag_name", "v0.1.0-beta.3" }, { "prerelease", true }, { "assets", new List<object> { mockAsset } }
        };
        var releases = new List<object> { mockRelease };
        Check(SelfUpdater.SelectLatestRelease(releases, "v0.1.0-beta.2", "bloodline-", false) == null, "Stable channel accepted beta");
        var update = SelfUpdater.SelectLatestRelease(releases, "v0.1.0-beta.2", "bloodline-", true);
        var selected = SelfUpdater.SelectPlatformAsset(update, "windows", "bloodline-", "x64");
        Check(selected != null && selected.Url == api && selected.Name.EndsWith(".exe"), "Installer selection failed");
        string temp = Path.Combine(Path.GetTempPath(), Guid.NewGuid().ToString("N") + ".exe");
        try
        {
            SelfUpdater.VerifyAndDownloadAsset(update, selected, temp, null,
                (url, requestHeaders) => new FetchResponse { Body = payload, FinalUrl = url });
            Check(File.ReadAllBytes(temp).Length == payload.Length, "Verified download failed");
        }
        finally { if (File.Exists(temp)) File.Delete(temp); }
        Console.WriteLine("Updater scope and version checks passed.");
        return 0;
    }
}
