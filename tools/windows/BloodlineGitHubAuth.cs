// Bloodline's optional private-repository authentication for the Psylaunch updater.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Text.RegularExpressions;

namespace Psylaunch
{
    static class BloodlineGitHubAuth
    {
        const string Repo = "coreydwillis/Bloodline-Launcher";
        static readonly Lazy<string> Token = new Lazy<string>(ReadToken);

        static string ReadToken()
        {
            string token = Environment.GetEnvironmentVariable("BLOODLINE_GITHUB_TOKEN");
            if (!string.IsNullOrWhiteSpace(token)) return token.Trim();
            try
            {
                var info = new ProcessStartInfo("gh", "auth token")
                {
                    UseShellExecute = false, CreateNoWindow = true,
                    RedirectStandardOutput = true, RedirectStandardError = true,
                };
                using (var process = Process.Start(info))
                {
                    var output = process.StandardOutput.ReadToEndAsync();
                    var errors = process.StandardError.ReadToEndAsync();
                    if (!process.WaitForExit(5000))
                    {
                        try { process.Kill(); } catch { }
                        return "";
                    }
                    if (process.ExitCode == 0 && output.Wait(1000) && errors.Wait(1000))
                        return output.Result.Trim();
                }
            }
            catch (Exception) { }
            return "";
        }

        static bool IsRepoApi(string url)
        {
            Uri uri;
            return Uri.TryCreate(url, UriKind.Absolute, out uri) && uri.Scheme == "https" &&
                uri.Host.Equals("api.github.com", StringComparison.OrdinalIgnoreCase) &&
                string.IsNullOrEmpty(uri.UserInfo) && uri.IsDefaultPort &&
                uri.AbsolutePath.StartsWith("/repos/" + Repo + "/", StringComparison.OrdinalIgnoreCase);
        }

        public static bool IsAssetUrl(string url)
        {
            if (!IsRepoApi(url)) return false;
            var uri = new Uri(url);
            return Regex.IsMatch(uri.AbsolutePath, @"^/repos/coreydwillis/Bloodline-Launcher/releases/assets/[0-9]+$", RegexOptions.IgnoreCase) &&
                string.IsNullOrEmpty(uri.Query) && string.IsNullOrEmpty(uri.Fragment);
        }

        public static IDictionary<string, string> HeadersFor(string url, IDictionary<string, string> headers)
        {
            var result = new Dictionary<string, string>(headers, StringComparer.OrdinalIgnoreCase);
            result.Remove("Authorization");
            if (IsRepoApi(url))
            {
                string token = Token.Value;
                if (!string.IsNullOrWhiteSpace(token)) result["Authorization"] = "Bearer " + token;
                if (IsAssetUrl(url)) result["Accept"] = "application/octet-stream";
            }
            return result;
        }
    }
}
