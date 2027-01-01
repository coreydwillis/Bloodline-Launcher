using System;
using System.IO;
using Psylaunch;

namespace Psylaunch.Shell
{
    static class BloodlineLog
    {
        static readonly object Gate = new object();

        public static void Write(string dataDir, string message, bool failure = false, string gameDir = null)
        {
            if (string.IsNullOrWhiteSpace(dataDir) || string.IsNullOrWhiteSpace(message)) return;
            try
            {
                string safe = ProblemReportGenerator.Redact(message,
                    Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), gameDir, dataDir,
                    ProblemReportGenerator.CollectEnvSecrets());
                lock (Gate)
                {
                    Directory.CreateDirectory(dataDir);
                    Append(dataDir, "launcher.log", safe);
                    if (failure) Append(dataDir, "crash.log", safe);
                }
            }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }

        static void Append(string dataDir, string name, string message)
        {
            string path = Path.Combine(dataDir, name);
            var existing = new FileInfo(path);
            if (existing.Exists && existing.Length >= 1024 * 1024)
            {
                File.Copy(path, path + ".previous", true);
                File.WriteAllText(path, "");
            }
            File.AppendAllText(path, DateTime.UtcNow.ToString("O") + " " + message + Environment.NewLine);
        }
    }
}
