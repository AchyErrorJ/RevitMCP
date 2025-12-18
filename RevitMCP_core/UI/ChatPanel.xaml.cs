using System;
using System.Windows.Controls;
using Autodesk.Revit.UI;
using Microsoft.Web.WebView2.Core;
using System.IO;
using System.Windows;
using TaskDialog = Autodesk.Revit.UI.TaskDialog; // Add alias here
using System.Reflection;
using System.Threading.Tasks;

using MessageBox = System.Windows.MessageBox;
// CRITICAL FIX: Resolve ambiguity between WPF and WinForms UserControl
using UserControl = System.Windows.Controls.UserControl;

namespace RevitMCP.UI
{
    public partial class ChatPanel : UserControl, IDockablePaneProvider
    {
        public ChatPanel()
        {
            InitializeComponent();
            this.Loaded += ChatPanel_Loaded;
        }

        private async void ChatPanel_Loaded(object sender, RoutedEventArgs e)
        {
            if (Browser != null && Browser.CoreWebView2 != null) return;

            await InitializeAsync();

            // NEW: Set up the handler for messages coming FROM JavaScript
            if (Browser.CoreWebView2 != null)
            {
                Browser.CoreWebView2.WebMessageReceived += CoreWebView2_WebMessageReceived;
            }
        }

        async System.Threading.Tasks.Task InitializeAsync()
        {
            try
            {
                string userDataFolder = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "RevitMCP_BrowserData");
                var env = await CoreWebView2Environment.CreateAsync(null, userDataFolder);
                await Browser.EnsureCoreWebView2Async(env);

                string assemblyDir = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);

                // Try multiple possible locations for the UI file
                string[] possiblePaths = new[]
                {
                    Path.Combine(assemblyDir, @"ui\index.html"),                           // bin\ui\
                    Path.Combine(assemblyDir, @"..\RevitMCP_core\UI\index.html"),          // ..\RevitMCP_core\UI\
                    Path.Combine(assemblyDir, @"..\UI\index.html"),                        // ..\UI\
                    @"C:\RevitMCP\ui\index.html"                                           // Legacy location
                };

                string uiPath = possiblePaths.FirstOrDefault(p => File.Exists(p));

                if (uiPath != null)
                {
                    // Navigate to the local file using a Uri
                    Browser.Source = new Uri(Path.GetFullPath(uiPath));
                }
                else
                {
                    Browser.NavigateToString($"<h1>UI Not Found</h1><p>Searched: {string.Join(", ", possiblePaths)}</p>");
                }
            }
            catch (Exception ex)
            {
                MessageBox.Show($"Failed to load browser: {ex.Message}", "RevitMCP UI Error");
            }
        }

        // NEW: Handles messages sent from JavaScript (like status requests or tool calls)
        private void CoreWebView2_WebMessageReceived(object sender, CoreWebView2WebMessageReceivedEventArgs e)
        {
            string jsonMessage = e.WebMessageAsJson;
            // In a full application, you would parse the JSON and decide what C# action to take.
            // For now, we will use this to show the system is receiving input.

            if (jsonMessage.Contains("GET_STATUS"))
            {
                // Send a message back to JavaScript immediately
                ExecuteScript("updateStatus('C# Backend Loaded. Ready to process commands.');");
            }
        }

        // Public method to send messages to JavaScript
        public void ExecuteScript(string script)
        {
            if (Browser.CoreWebView2 != null)
            {
                Browser.CoreWebView2.ExecuteScriptAsync(script);
            }
        }

        public void SetupDockablePane(DockablePaneProviderData data)
        {
            data.FrameworkElement = this as System.Windows.FrameworkElement;
            data.InitialState = new DockablePaneState
            {
                DockPosition = DockPosition.Tabbed,
                TabBehind = DockablePanes.BuiltInDockablePanes.ProjectBrowser
            };
        }
    }
}