using System;
using System.IO;
using Newtonsoft.Json;

namespace RevitMCP
{
    public class Settings
    {
        public string AnthropicApiKey { get; set; } = "Enter your Anthropic API Key here";
        public string LibraryPath { get; set; } = @"C:\Your\Family\Library";
    }

    public static class SettingsManager
    {
        private static readonly string SettingsFilePath;

        static SettingsManager()
        {
            // Store settings file in the user's local AppData folder
            string appData = Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData);
            string mcpFolder = Path.Combine(appData, "RevitMCP");
            if (!Directory.Exists(mcpFolder))
            {
                Directory.CreateDirectory(mcpFolder);
            }
            SettingsFilePath = Path.Combine(mcpFolder, "settings.json");
        }

        public static Settings LoadSettings()
        {
            if (File.Exists(SettingsFilePath))
            {
                try
                {
                    string json = File.ReadAllText(SettingsFilePath);
                    return JsonConvert.DeserializeObject<Settings>(json);
                }
                catch
                {
                    // Fallback if file is corrupt
                    return new Settings();
                }
            }
            return new Settings();
        }

        public static void SaveSettings(Settings settings)
        {
            try
            {
                string json = JsonConvert.SerializeObject(settings, Formatting.Indented);
                File.WriteAllText(SettingsFilePath, json);
            }
            catch (Exception ex)
            {
                // In a real app, log this error to a file.
                System.Windows.MessageBox.Show($"Could not save settings: {ex.Message}", "Settings Error");
            }
        }
    }
}