using System;
using System.Diagnostics;
using System.IO;
using System.Net.Http;
using System.Reflection;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using Autodesk.Revit.UI;
using Microsoft.Web.WebView2.Core;

using MessageBox = System.Windows.MessageBox;
using UserControl = System.Windows.Controls.UserControl;

namespace RevitMCP.UI
{
    public partial class EnhancerPanel : UserControl, IDockablePaneProvider
    {
        private const string RENDER_SERVER_URL = "http://localhost:5000";
        private static Process _serverProcess;
        private bool _initialized = false;

        public EnhancerPanel()
        {
            InitializeComponent();
            this.Loaded += EnhancerPanel_Loaded;
        }

        private async void EnhancerPanel_Loaded(object sender, RoutedEventArgs e)
        {
            if (_initialized) return;
            _initialized = true;

            await InitializeAsync();
        }

        private async Task InitializeAsync()
        {
            try
            {
                // Initialize WebView2
                string userDataFolder = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData),
                    "RevitMCP_EnhancerData"
                );
                var env = await CoreWebView2Environment.CreateAsync(null, userDataFolder);
                await Browser.EnsureCoreWebView2Async(env);

                // Set up navigation events
                Browser.CoreWebView2.NavigationCompleted += CoreWebView2_NavigationCompleted;

                // Start server and navigate
                await StartServerAndNavigate();
            }
            catch (Exception ex)
            {
                LoadingOverlay.Visibility = Visibility.Collapsed;
                MessageBox.Show($"Failed to initialize browser: {ex.Message}", "Enhancer Error");
            }
        }

        private async Task StartServerAndNavigate()
        {
            StatusText.Text = "Checking server...";

            // Check if server is running
            if (!await IsServerRunning())
            {
                StatusText.Text = "Starting server...";

                if (!StartRenderServer())
                {
                    StatusText.Text = "Server failed to start";
                    LoadingOverlay.Visibility = Visibility.Collapsed;
                    MessageBox.Show(
                        "Could not start AI Enhancer Server.\n\n" +
                        "Please ensure RevitMCP_Enhancer.exe is installed at:\n" +
                        @"C:\RevitMCP\Enhancer\RevitMCP_Enhancer.exe",
                        "Server Error"
                    );
                    return;
                }

                // Wait for server to be ready (up to 30 seconds)
                StatusText.Text = "Waiting for server...";
                for (int i = 0; i < 30; i++)
                {
                    await Task.Delay(1000);
                    if (await IsServerRunning())
                    {
                        break;
                    }
                    StatusText.Text = $"Waiting for server... ({i + 1}s)";
                }
            }

            // Navigate to the server
            if (await IsServerRunning())
            {
                StatusText.Text = "Loading UI...";
                Browser.Source = new Uri(RENDER_SERVER_URL);
            }
            else
            {
                StatusText.Text = "Server not responding";
                LoadingOverlay.Visibility = Visibility.Collapsed;
            }
        }

        private void CoreWebView2_NavigationCompleted(object sender, CoreWebView2NavigationCompletedEventArgs e)
        {
            LoadingOverlay.Visibility = Visibility.Collapsed;

            if (e.IsSuccess)
            {
                StatusText.Text = "AI Render Enhancer - Ready";
            }
            else
            {
                StatusText.Text = $"Navigation failed: {e.WebErrorStatus}";
            }
        }

        private async Task<bool> IsServerRunning()
        {
            try
            {
                using (var client = new HttpClient())
                {
                    client.Timeout = TimeSpan.FromSeconds(2);
                    var response = await client.GetAsync(RENDER_SERVER_URL);
                    return response.IsSuccessStatusCode;
                }
            }
            catch
            {
                return false;
            }
        }

        private bool StartRenderServer()
        {
            try
            {
                // Look for the packaged exe first, then fall back to bat files for development
                string[] possiblePaths = new string[]
                {
                    // Installed location
                    @"C:\RevitMCP\Enhancer\RevitMCP_Enhancer.exe",
                    // Development build location
                    @"X:\ARCH\Software\RevitMCP\server\dist\RevitMCP_Enhancer\RevitMCP_Enhancer.exe",
                    // Relative to assembly
                    Path.Combine(Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location), "Enhancer", "RevitMCP_Enhancer.exe"),
                    // Fallback: bat files for dev when exe not built
                    @"X:\ARCH\Software\RevitMCP-rendering\server\start_enhancer.bat",
                    @"C:\RevitMCP\server\start_enhancer.bat",
                };

                string serverPath = null;
                foreach (string path in possiblePaths)
                {
                    if (File.Exists(path))
                    {
                        serverPath = path;
                        break;
                    }
                }

                if (serverPath == null) return false;

                _serverProcess = Process.Start(new ProcessStartInfo
                {
                    FileName = serverPath,
                    UseShellExecute = true,
                    WindowStyle = ProcessWindowStyle.Minimized
                });

                return true;
            }
            catch
            {
                return false;
            }
        }

        private void RefreshBtn_Click(object sender, RoutedEventArgs e)
        {
            if (Browser.CoreWebView2 != null)
            {
                Browser.Reload();
                StatusText.Text = "Refreshing...";
            }
        }

        private void OpenExternalBtn_Click(object sender, RoutedEventArgs e)
        {
            try
            {
                Process.Start(new ProcessStartInfo
                {
                    FileName = RENDER_SERVER_URL,
                    UseShellExecute = true
                });
            }
            catch (Exception ex)
            {
                MessageBox.Show($"Could not open browser: {ex.Message}", "Error");
            }
        }

        public void SetupDockablePane(DockablePaneProviderData data)
        {
            data.FrameworkElement = this as FrameworkElement;
            data.InitialState = new DockablePaneState
            {
                DockPosition = DockPosition.Floating
            };
            data.InitialState.SetFloatingRectangle(new Autodesk.Revit.DB.Rectangle(100, 100, 1500, 1000));
        }
    }
}
