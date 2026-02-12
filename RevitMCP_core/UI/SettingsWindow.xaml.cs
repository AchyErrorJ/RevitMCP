using System;
using System.IO;
using System.Windows;
using System.Windows.Media;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using System.Net.Http;
using System.Threading.Tasks;
using System.Diagnostics;
using System.Timers;
using MessageBox = System.Windows.MessageBox;

namespace RevitMCP
{
    public partial class SettingsWindow : Window
    {
        private string configFilePath;
        private string installDir = @"C:\RevitMCP";
        private Process brainProcess;
        private Process enhancerProcess;
        private System.Timers.Timer statusTimer;

        public SettingsWindow()
        {
            InitializeComponent();

            // Get path to same directory as the DLL
            string dllPath = System.Reflection.Assembly.GetExecutingAssembly().Location;
            string dllDir = Path.GetDirectoryName(dllPath);

            // Use AppData path - same as Python server
            configFilePath = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData),
                "RevitMCP",
                "llm_config.json"
            );

            Debug.WriteLine($"Config file path: {configFilePath}");

            LoadSettings();
            LoadLLMConfig();

            // Start status monitoring timer
            statusTimer = new System.Timers.Timer(2000);
            statusTimer.Elapsed += (s, e) => CheckServerStatus();
            statusTimer.Start();
            CheckServerStatus();
        }

        private void LoadSettings()
        {
            try
            {
                if (File.Exists(configFilePath))
                {
                    string json = File.ReadAllText(configFilePath);
                    var config = JObject.Parse(json);

                    // Load server port
                    if (config["server"]?["port"] != null)
                    {
                        txtPort.Text = config["server"]["port"].ToString();
                    }
                }
                else
                {
                    // Set defaults
                    txtPort.Text = "8001";
                }
            }
            catch (Exception ex)
            {
                Debug.WriteLine($"Error loading settings: {ex.Message}");
                txtPort.Text = "8001";
            }
        }

        private void LoadLLMConfig()
        {
            try
            {
                if (!File.Exists(configFilePath))
                {
                    cmbLLMProvider.SelectedIndex = 0;
                    UpdateProviderPanelVisibility();
                    return;
                }

                string json = File.ReadAllText(configFilePath);
                var config = JObject.Parse(json);

                // Load provider selection
                string provider = config["llm_provider"]?.ToString() ?? "claude";

                switch (provider.ToLower())
                {
                    case "claude":
                        cmbLLMProvider.SelectedIndex = 0;
                        break;
                    case "lmstudio":
                        cmbLLMProvider.SelectedIndex = 1;
                        break;
                    case "gemini":
                        cmbLLMProvider.SelectedIndex = 2;
                        break;
                    default:
                        cmbLLMProvider.SelectedIndex = 0;
                        break;
                }

                // Load LM Studio URL
                if (config["lmstudio"]?["base_url"] != null)
                {
                    txtLMStudioURL.Text = config["lmstudio"]["base_url"].ToString();
                }

                // Load Gemini model
                if (config["gemini"]?["model"] != null)
                {
                    string model = config["gemini"]["model"].ToString();
                    for (int i = 0; i < cmbGeminiModel.Items.Count; i++)
                    {
                        var item = cmbGeminiModel.Items[i] as System.Windows.Controls.ComboBoxItem;
                        if (item?.Content?.ToString() == model)
                        {
                            cmbGeminiModel.SelectedIndex = i;
                            break;
                        }
                    }
                }

                UpdateProviderPanelVisibility();

                Debug.WriteLine($"Loaded LLM provider: {provider}");
            }
            catch (Exception ex)
            {
                Debug.WriteLine($"Error loading LLM config: {ex.Message}");
            }
        }

        private void LLMProvider_SelectionChanged(object sender, System.Windows.Controls.SelectionChangedEventArgs e)
        {
            UpdateProviderPanelVisibility();
        }

        private void UpdateProviderPanelVisibility()
        {
            if (cmbLLMProvider == null) return;

            var selectedItem = cmbLLMProvider.SelectedItem as System.Windows.Controls.ComboBoxItem;
            string selected = selectedItem?.Tag?.ToString() ?? "claude";

            Debug.WriteLine($"Updating UI for provider: {selected}");

            // Hide all panels first
            if (pnlClaudeSettings != null) pnlClaudeSettings.Visibility = Visibility.Collapsed;
            if (pnlLMStudioSettings != null) pnlLMStudioSettings.Visibility = Visibility.Collapsed;
            if (pnlGeminiSettings != null) pnlGeminiSettings.Visibility = Visibility.Collapsed;

            // Hide/show API key section based on provider
            if (pnlApiKey != null)
            {
                pnlApiKey.Visibility = (selected == "lmstudio") ? Visibility.Collapsed : Visibility.Visible;
            }

            // Show selected panel
            switch (selected)
            {
                case "claude":
                    if (pnlClaudeSettings != null) pnlClaudeSettings.Visibility = Visibility.Visible;
                    break;
                case "lmstudio":
                    if (pnlLMStudioSettings != null) pnlLMStudioSettings.Visibility = Visibility.Visible;
                    break;
                case "gemini":
                    if (pnlGeminiSettings != null) pnlGeminiSettings.Visibility = Visibility.Visible;
                    break;
            }
        }

        private void SaveSettings_Click(object sender, RoutedEventArgs e)
        {
            try
            {
                SaveLLMConfig();

                MessageBox.Show(
                    "Settings saved successfully!\n\nPlease restart the Python server for changes to take effect.",
                    "Success",
                    MessageBoxButton.OK,
                    MessageBoxImage.Information
                );

                this.Close();
            }
            catch (Exception ex)
            {
                MessageBox.Show(
                    $"Failed to save settings:\n{ex.Message}",
                    "Error",
                    MessageBoxButton.OK,
                    MessageBoxImage.Error
                );
                Debug.WriteLine($"Save error: {ex}");
            }
        }

        private void SaveLLMConfig()
        {
            try
            {
                JObject config;

                // Create directory if it doesn't exist
                string directory = Path.GetDirectoryName(configFilePath);
                if (!Directory.Exists(directory))
                {
                    Directory.CreateDirectory(directory);
                }

                // Try to load existing config, but if it's broken, start fresh
                try
                {
                    if (File.Exists(configFilePath))
                    {
                        string existingJson = File.ReadAllText(configFilePath);
                        config = JObject.Parse(existingJson);
                    }
                    else
                    {
                        config = new JObject();
                    }
                }
                catch (JsonException)
                {
                    Debug.WriteLine("⚠️ Corrupted config file, creating new one");
                    config = new JObject();
                }

                // Get selected provider
                var selectedItem = cmbLLMProvider.SelectedItem as System.Windows.Controls.ComboBoxItem;
                string provider = selectedItem?.Tag?.ToString() ?? "claude";

                // DEBUG
                MessageBox.Show($"Saving provider: {provider}", "DEBUG");

                config["llm_provider"] = provider;

                // Ensure all provider sections exist with defaults
                if (config["claude"] == null)
                {
                    config["claude"] = new JObject
                    {
                        ["api_key_env"] = "ANTHROPIC_API_KEY",
                        ["model_sonnet"] = "claude-sonnet-4-20250514",
                        ["model_haiku"] = "claude-haiku-4-5-20251001"
                    };
                }

                if (config["lmstudio"] == null)
                {
                    config["lmstudio"] = new JObject
                    {
                        ["base_url"] = "http://localhost:1234/v1",
                        ["model"] = "local-model"
                    };
                }

                if (config["gemini"] == null)
                {
                    config["gemini"] = new JObject
                    {
                        ["api_key_env"] = "GOOGLE_API_KEY",
                        ["model"] = "gemini-2.5-flash",
                        ["base_url"] = "https://generativelanguage.googleapis.com/v1"
                    };
                }

                if (config["server"] == null)
                {
                    config["server"] = new JObject
                    {
                        ["host"] = "0.0.0.0",
                        ["port"] = 8001,
                        ["revit_port"] = 48884
                    };
                }

                // Update provider-specific settings
                switch (provider)
                {
                    case "claude":
                        {
                            if (!string.IsNullOrWhiteSpace(txtApiKey.Password))
                            {
                                Environment.SetEnvironmentVariable("ANTHROPIC_API_KEY",
                                    txtApiKey.Password,
                                    EnvironmentVariableTarget.User);
                            }
                            break;
                        }

                    case "lmstudio":
                        {
                            if (!string.IsNullOrWhiteSpace(txtLMStudioURL.Text))
                            {
                                config["lmstudio"]["base_url"] = txtLMStudioURL.Text;
                            }
                            break;
                        }

                    case "gemini":
                        {
                            MessageBox.Show("Entering GEMINI case", "DEBUG");

                            var modelItem = cmbGeminiModel.SelectedItem as System.Windows.Controls.ComboBoxItem;
                            string modelName = modelItem?.Content?.ToString();

                            MessageBox.Show($"Selected model: '{modelName}'\nSelectedIndex: {cmbGeminiModel.SelectedIndex}", "DEBUG");

                            if (!string.IsNullOrEmpty(modelName))
                            {
                                string oldModel = config["gemini"]["model"]?.ToString();
                                config["gemini"]["model"] = modelName;

                                MessageBox.Show($"Changed from '{oldModel}' to '{modelName}'", "DEBUG");
                            }

                            if (!string.IsNullOrWhiteSpace(txtGeminiApiKey.Password))
                            {
                                Environment.SetEnvironmentVariable("GOOGLE_API_KEY",
                                    txtGeminiApiKey.Password,
                                    EnvironmentVariableTarget.User);
                            }
                            break;
                        }
                }

                // Update server port
                if (int.TryParse(txtPort.Text, out int port))
                {
                    config["server"]["port"] = port;
                }

                // Save to file
                string outputJson = config.ToString(Formatting.Indented);

                // SHOW WHAT WE'RE SAVING
                MessageBox.Show($"About to save:\n{outputJson.Substring(0, Math.Min(200, outputJson.Length))}...", "DEBUG");

                File.WriteAllText(configFilePath, outputJson, new System.Text.UTF8Encoding(false));

                Debug.WriteLine($"✅ Config saved to: {configFilePath}");

                // VERIFY IT WAS SAVED
                string saved = File.ReadAllText(configFilePath);
                var verify = JObject.Parse(saved);
                MessageBox.Show($"Verified saved file:\nProvider: {verify["llm_provider"]}\nGemini Model: {verify["gemini"]?["model"]}", "DEBUG");
            }
            catch (Exception ex)
            {
                Debug.WriteLine($"SaveLLMConfig error: {ex}");
                throw new Exception($"Failed to save LLM config: {ex.Message}");
            }
        }

        private async void TestApiKey_Click(object sender, RoutedEventArgs e)
        {
            var button = sender as System.Windows.Controls.Button;
            if (button == null) return;

            string originalContent = button.Content.ToString();
            button.Content = "Testing...";
            button.IsEnabled = false;

            try
            {
                var selectedItem = cmbLLMProvider.SelectedItem as System.Windows.Controls.ComboBoxItem;
                string provider = selectedItem?.Tag?.ToString() ?? "claude";

                if (provider == "claude")
                {
                    await TestClaudeApiKey();
                }
                else if (provider == "gemini")
                {
                    await TestGeminiApiKey();
                }
                else
                {
                    MessageBox.Show("API key testing is only available for Claude and Gemini.", "Info");
                }
            }
            catch (Exception ex)
            {
                MessageBox.Show($"Test failed:\n{ex.Message}", "Error");
                Debug.WriteLine($"Test API key error: {ex}");
            }
            finally
            {
                button.Content = originalContent;
                button.IsEnabled = true;
            }
        }

        private async Task TestClaudeApiKey()
        {
            string apiKey = txtApiKey.Password;

            if (string.IsNullOrWhiteSpace(apiKey))
            {
                MessageBox.Show("Please enter an API key first.", "Error");
                return;
            }

            try
            {
                using (var client = new HttpClient())
                {
                    client.DefaultRequestHeaders.Add("x-api-key", apiKey);
                    client.DefaultRequestHeaders.Add("anthropic-version", "2023-06-01");

                    var content = new StringContent(
                        "{\"model\":\"claude-3-haiku-20240307\",\"max_tokens\":10,\"messages\":[{\"role\":\"user\",\"content\":\"Hi\"}]}",
                        System.Text.Encoding.UTF8,
                        "application/json"
                    );

                    var response = await client.PostAsync("https://api.anthropic.com/v1/messages", content);

                    if (response.IsSuccessStatusCode)
                    {
                        MessageBox.Show("✅ Claude API key is valid!", "Success");
                    }
                    else
                    {
                        string error = await response.Content.ReadAsStringAsync();
                        MessageBox.Show($"❌ API key test failed:\n{response.StatusCode}\n\n{error}", "Error");
                    }
                }
            }
            catch (Exception ex)
            {
                MessageBox.Show($"Failed to test API key:\n{ex.Message}", "Error");
            }
        }

        private async Task TestGeminiApiKey()
        {
            string apiKey = txtGeminiApiKey.Password;

            if (string.IsNullOrWhiteSpace(apiKey))
            {
                MessageBox.Show("Please enter an API key first.", "Error");
                return;
            }

            try
            {
                using (var client = new HttpClient())
                {
                    string url = $"https://generativelanguage.googleapis.com/v1beta/models?key={apiKey}";
                    var response = await client.GetAsync(url);

                    if (response.IsSuccessStatusCode)
                    {
                        MessageBox.Show("✅ Gemini API key is valid!", "Success");
                    }
                    else
                    {
                        string error = await response.Content.ReadAsStringAsync();
                        MessageBox.Show($"❌ API key test failed:\n{response.StatusCode}\n\n{error}", "Error");
                    }
                }
            }
            catch (Exception ex)
            {
                MessageBox.Show($"Failed to test API key:\n{ex.Message}", "Error");
            }
        }

        private void Hyperlink_RequestNavigate(object sender, System.Windows.Navigation.RequestNavigateEventArgs e)
        {
            Process.Start(new ProcessStartInfo(e.Uri.AbsoluteUri) { UseShellExecute = true });
            e.Handled = true;
        }

        private void Cancel_Click(object sender, RoutedEventArgs e)
        {
            statusTimer?.Stop();
            statusTimer?.Dispose();
            this.Close();
        }

        #region Server Control

        private void CheckServerStatus()
        {
            bool brainRunning = IsProcessRunning("python", "server.py") || IsProcessRunning("RevitAI_Brain");
            bool enhancerRunning = IsProcessRunning("python", "enhancer_server.py") || IsProcessRunning("enhancer");

            Dispatcher.Invoke(() =>
            {
                // Brain status
                if (brainRunning)
                {
                    brainStatusDot.Fill = new SolidColorBrush((System.Windows.Media.Color)System.Windows.Media.ColorConverter.ConvertFromString("#27AE60"));
                    brainStatusText.Text = "Running";
                    btnStartBrain.IsEnabled = false;
                    btnStopBrain.IsEnabled = true;
                }
                else
                {
                    brainStatusDot.Fill = new SolidColorBrush((System.Windows.Media.Color)System.Windows.Media.ColorConverter.ConvertFromString("#E74C3C"));
                    brainStatusText.Text = "Stopped";
                    btnStartBrain.IsEnabled = true;
                    btnStopBrain.IsEnabled = false;
                }

                // Enhancer status
                if (enhancerRunning)
                {
                    enhancerStatusDot.Fill = new SolidColorBrush((System.Windows.Media.Color)System.Windows.Media.ColorConverter.ConvertFromString("#27AE60"));
                    enhancerStatusText.Text = "Running";
                    btnStartEnhancer.IsEnabled = false;
                    btnStopEnhancer.IsEnabled = true;
                }
                else
                {
                    enhancerStatusDot.Fill = new SolidColorBrush((System.Windows.Media.Color)System.Windows.Media.ColorConverter.ConvertFromString("#E74C3C"));
                    enhancerStatusText.Text = "Stopped";
                    btnStartEnhancer.IsEnabled = true;
                    btnStopEnhancer.IsEnabled = false;
                }
            });
        }

        private bool IsProcessRunning(string processName, string argument = null)
        {
            try
            {
                var processes = Process.GetProcessesByName(processName);
                if (argument == null)
                    return processes.Length > 0;

                foreach (var proc in processes)
                {
                    try
                    {
                        string cmdLine = GetCommandLine(proc);
                        if (cmdLine != null && cmdLine.Contains(argument))
                            return true;
                    }
                    catch { }
                }
                return false;
            }
            catch
            {
                return false;
            }
        }

        private string GetCommandLine(Process process)
        {
            try
            {
                using (var searcher = new System.Management.ManagementObjectSearcher(
                    $"SELECT CommandLine FROM Win32_Process WHERE ProcessId = {process.Id}"))
                {
                    foreach (var obj in searcher.Get())
                    {
                        return obj["CommandLine"]?.ToString();
                    }
                }
            }
            catch { }
            return null;
        }

        private void StartBrain_Click(object sender, RoutedEventArgs e)
        {
            try
            {
                string batPath = Path.Combine(installDir, "start_brain.bat");
                if (!File.Exists(batPath))
                {
                    MessageBox.Show($"Brain startup script not found at:\n{batPath}\n\nPlease run the installer.", "Error");
                    return;
                }

                var psi = new ProcessStartInfo
                {
                    FileName = batPath,
                    WorkingDirectory = installDir,
                    UseShellExecute = true,
                    WindowStyle = ProcessWindowStyle.Minimized
                };

                brainProcess = Process.Start(psi);
                Debug.WriteLine("Brain server started");

                // Update status after a short delay
                Task.Delay(1500).ContinueWith(_ => CheckServerStatus());
            }
            catch (Exception ex)
            {
                MessageBox.Show($"Failed to start Brain server:\n{ex.Message}", "Error");
            }
        }

        private void StopBrain_Click(object sender, RoutedEventArgs e)
        {
            try
            {
                // Kill all python processes running server.py
                foreach (var proc in Process.GetProcessesByName("python"))
                {
                    try
                    {
                        string cmdLine = GetCommandLine(proc);
                        if (cmdLine != null && cmdLine.Contains("server.py"))
                        {
                            proc.Kill();
                            Debug.WriteLine($"Killed brain process: {proc.Id}");
                        }
                    }
                    catch { }
                }

                // Also try RevitAI_Brain.exe
                foreach (var proc in Process.GetProcessesByName("RevitAI_Brain"))
                {
                    try
                    {
                        proc.Kill();
                    }
                    catch { }
                }

                Task.Delay(500).ContinueWith(_ => CheckServerStatus());
            }
            catch (Exception ex)
            {
                MessageBox.Show($"Failed to stop Brain server:\n{ex.Message}", "Error");
            }
        }

        private void StartEnhancer_Click(object sender, RoutedEventArgs e)
        {
            try
            {
                string batPath = Path.Combine(installDir, "start_enhancer.bat");
                if (!File.Exists(batPath))
                {
                    MessageBox.Show($"Enhancer startup script not found at:\n{batPath}\n\nPlease run the installer.", "Error");
                    return;
                }

                var psi = new ProcessStartInfo
                {
                    FileName = batPath,
                    WorkingDirectory = installDir,
                    UseShellExecute = true,
                    WindowStyle = ProcessWindowStyle.Normal  // Show window for model loading progress
                };

                enhancerProcess = Process.Start(psi);
                Debug.WriteLine("Enhancer server started");

                MessageBox.Show(
                    "AI Enhancer is starting...\n\nFirst launch may take several minutes to download AI models (~4GB).\nThe window will show loading progress.",
                    "Starting Enhancer",
                    MessageBoxButton.OK,
                    MessageBoxImage.Information);

                Task.Delay(2000).ContinueWith(_ => CheckServerStatus());
            }
            catch (Exception ex)
            {
                MessageBox.Show($"Failed to start Enhancer:\n{ex.Message}", "Error");
            }
        }

        private void StopEnhancer_Click(object sender, RoutedEventArgs e)
        {
            try
            {
                // Kill all python processes running enhancer_server.py
                foreach (var proc in Process.GetProcessesByName("python"))
                {
                    try
                    {
                        string cmdLine = GetCommandLine(proc);
                        if (cmdLine != null && cmdLine.Contains("enhancer_server.py"))
                        {
                            proc.Kill();
                            Debug.WriteLine($"Killed enhancer process: {proc.Id}");
                        }
                    }
                    catch { }
                }

                // Also try enhancer.exe
                foreach (var proc in Process.GetProcessesByName("enhancer"))
                {
                    try
                    {
                        proc.Kill();
                    }
                    catch { }
                }

                Task.Delay(500).ContinueWith(_ => CheckServerStatus());
            }
            catch (Exception ex)
            {
                MessageBox.Show($"Failed to stop Enhancer:\n{ex.Message}", "Error");
            }
        }

        #endregion
    }
}