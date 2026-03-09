using System;
using System.IO;
using System.Text.Json;

namespace AriA
{
    /// <summary>
    /// AriA settings
    /// </summary>
    public class Settings
    {
        public string GatewayUrl { get; set; } = "ws://localhost:18789";
        public string GatewayToken { get; set; } = "";  // Auth token for gateway
        public string RevitMcpUrl { get; set; } = "http://localhost:8001";
        public string SessionId { get; set; } = "aria-revit";
        public string Model { get; set; } = "default";
        public string Language { get; set; } = "en";
        public bool AutoConnect { get; set; } = true;
        public bool ShowToolCalls { get; set; } = true;
        public bool SelectionAwareness { get; set; } = true;

        private static readonly string ConfigPath = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData),
            "AriA",
            "config.json");

        public static Settings Load()
        {
            try
            {
                if (File.Exists(ConfigPath))
                {
                    string json = File.ReadAllText(ConfigPath);
                    return JsonSerializer.Deserialize<Settings>(json) ?? new Settings();
                }
            }
            catch { }

            return new Settings();
        }

        public void Save()
        {
            try
            {
                Directory.CreateDirectory(Path.GetDirectoryName(ConfigPath));
                string json = JsonSerializer.Serialize(this, new JsonSerializerOptions { WriteIndented = true });
                File.WriteAllText(ConfigPath, json);
            }
            catch { }
        }
    }
}
