using Autodesk.Revit.Attributes;
using Autodesk.Revit.DB;
using Autodesk.Revit.UI;
using RevitMCP.UI;
using System;
using System.Diagnostics;
using System.IO;
using System.Net.Http;
using System.Reflection;
using System.Threading.Tasks;
using System.Windows.Media.Imaging;

// Aliases to avoid conflicts
using TaskDialog = Autodesk.Revit.UI.TaskDialog;

namespace RevitMCP
{
    /// <summary>
    /// Central configuration for server ports. Change these for production.
    /// </summary>
    public static class ServerConfig
    {
        // === CHANGE THESE FOR PRODUCTION ===
        public const int RENDER_SERVER_PORT = 5000;  // AI Render Enhancer
        public const int AI_BRAIN_PORT = 8001;       // MCP AI Brain

        // Derived URLs
        public static string RenderServerUrl => $"http://localhost:{RENDER_SERVER_PORT}";
        public static string AiBrainUrl => $"http://localhost:{AI_BRAIN_PORT}";
    }

    public class App : IExternalApplication
    {
        private static McpServer _internalServer;
        public static Process PythonServerProcess;
        public static Process RenderServerProcess;  // Track render server (port 5000)

        // Unique GUID for the Dockable Panes
        public static DockablePaneId PaneId = new DockablePaneId(new Guid("9B0E3540-3C6F-4C43-868F-92F906703022"));
        public static DockablePaneId EnhancerPaneId = new DockablePaneId(new Guid("9B0E3540-3C6F-4C43-868F-92F906703023"));

        // Name of the EXE process (without .exe)
        private const string SERVER_PROCESS_NAME = "RevitAI_Brain";
        private const string RENDER_SERVER_PROCESS_NAME = "python";  // Python process for render server

        public Result OnStartup(UIControlledApplication application)
        {
            // 1. Start Internal C# Server (Port 48884)
            try
            {
                RequestHandler handler = new RequestHandler();
                ExternalEvent exEvent = ExternalEvent.Create(handler);
                _internalServer = new McpServer(handler, exEvent);
                Task.Run(() => _internalServer.Start());
            }
            catch { /* Log error */ }

            // 2. Register Dockable Panes
            try
            {
                ChatPanel panel = new ChatPanel();
                application.RegisterDockablePane(PaneId, "Revit AI Assistant", panel);
            }
            catch (Exception ex)
            {
                TaskDialog.Show("Error", "Failed to register chat pane: " + ex.Message);
            }

            try
            {
                EnhancerPanel enhancerPanel = new EnhancerPanel();
                application.RegisterDockablePane(EnhancerPaneId, "AI Render Enhancer", enhancerPanel);
            }
            catch (Exception ex)
            {
                // Silently fail - pane may already be registered from previous session
            }

            // 3. Create Ribbon Buttons
            CreateRibbonInterface(application);

            // 4. OPTIONAL: Auto-Start Python Server on Load
            // StartServerInternal(); 

            return Result.Succeeded;
        }

        // 🛑 KILL SWITCH: Ensures all servers die when Revit closes
        public Result OnShutdown(UIControlledApplication application)
        {
            if (_internalServer != null) _internalServer.Stop();

            // Aggressive Cleanup: Kill AI Brain (RevitAI_Brain.exe)
            try
            {
                // 1. Kill the specific instance we started
                if (PythonServerProcess != null && !PythonServerProcess.HasExited)
                {
                    PythonServerProcess.Kill();
                }

                // 2. Kill any orphan instances (Robust Kill Switch)
                Process[] orphans = Process.GetProcessesByName(SERVER_PROCESS_NAME);
                foreach (Process p in orphans)
                {
                    try { p.Kill(); } catch { }
                }
            }
            catch { }

            // 🛑 KILL RENDER SERVER (port 5000)
            KillRenderServer();

            return Result.Succeeded;
        }

        /// <summary>
        /// Kills the render server process (Python Flask on port 5000)
        /// </summary>
        public static void KillRenderServer()
        {
            try
            {
                // 1. Kill the specific instance we tracked
                if (RenderServerProcess != null && !RenderServerProcess.HasExited)
                {
                    RenderServerProcess.Kill();
                    RenderServerProcess = null;
                }

                // 2. Find and kill any Python process using the render server port
                // Use netstat to find the PID
                var netstatInfo = new ProcessStartInfo
                {
                    FileName = "cmd.exe",
                    Arguments = $"/c netstat -ano | findstr :{ServerConfig.RENDER_SERVER_PORT} | findstr LISTENING",
                    UseShellExecute = false,
                    RedirectStandardOutput = true,
                    CreateNoWindow = true
                };

                using (var netstat = Process.Start(netstatInfo))
                {
                    string output = netstat.StandardOutput.ReadToEnd();
                    netstat.WaitForExit();

                    // Parse PID from netstat output (last column)
                    // Format: TCP    0.0.0.0:5000    0.0.0.0:0    LISTENING    12345
                    if (!string.IsNullOrWhiteSpace(output))
                    {
                        var lines = output.Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries);
                        foreach (var line in lines)
                        {
                            var parts = line.Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries);
                            if (parts.Length >= 5)
                            {
                                if (int.TryParse(parts[parts.Length - 1], out int pid))
                                {
                                    try
                                    {
                                        var proc = Process.GetProcessById(pid);
                                        proc.Kill();
                                    }
                                    catch { }
                                }
                            }
                        }
                    }
                }
            }
            catch { }
        }

        // Helper to keep OnStartup clean
        private void CreateRibbonInterface(UIControlledApplication application)
        {
            try
            {
                string tabName = "Revit AI";
                try { application.CreateRibbonTab(tabName); } catch { }
                RibbonPanel panel = application.CreateRibbonPanel(tabName, "Interface");

                string assemblyPath = Assembly.GetExecutingAssembly().Location;

                // Show Assistant
                PushButtonData btnData = new PushButtonData("cmdShowAI", "Show\nAssistant", assemblyPath, "RevitMCP.ShowPaneCommand");
                btnData.ToolTip = "Opens the AI Chat Interface.";

                // Settings
                PushButtonData btnSettings = new PushButtonData("cmdSettings", "Settings\n& Config", assemblyPath, "RevitMCP.ShowSettingsCommand");
                btnSettings.ToolTip = "Configure API Key, Library Path, and Database Indexing.";

                // AI Enhancer (opens in external browser)
                PushButtonData btnEnhancer = new PushButtonData("cmdAIEnhancer", "Enhancer\n(Browser)", assemblyPath, "RevitMCP.OpenAIEnhancerCommand");
                btnEnhancer.ToolTip = "Open AI Render Enhancer in external browser window.";

                // Show Enhancer Panel (docked inside Revit)
                PushButtonData btnStartEnhancer = new PushButtonData("cmdStartEnhancer", "AI\nEnhancer", assemblyPath, "RevitMCP.StartEnhancerServerCommand");
                btnStartEnhancer.ToolTip = "Open AI Render Enhancer panel inside Revit - Generate environments, upscale renders, and enhance visualizations.";

                // Server Control
                PushButtonData btnStartServer = new PushButtonData("cmdStartServer", "Start Server", assemblyPath, "RevitMCP.StartServerCommand");
                btnStartServer.ToolTip = "Start the AI Brain manually";

                PushButtonData btnStopServer = new PushButtonData("cmdStopServer", "Stop Server", assemblyPath, "RevitMCP.StopServerCommand");
                btnStopServer.ToolTip = "Kill the AI Brain process";

                PushButtonData btnCheckServer = new PushButtonData("cmdCheckServer", "Check Status", assemblyPath, "RevitMCP.CheckServerCommand");
                btnCheckServer.ToolTip = "Check if Brain is alive";

                PushButtonData btnStopRenderServer = new PushButtonData("cmdStopRenderServer", "Stop Enhancer", assemblyPath, "RevitMCP.StopRenderServerCommand");
                btnStopRenderServer.ToolTip = "Stop the AI Render Enhancer server (port 5000)";

                SplitButtonData splitData = new SplitButtonData("ServerControl", "Server");
                SplitButton splitButton = panel.AddItem(splitData) as SplitButton;
                splitButton.AddPushButton(btnStartServer);
                splitButton.AddPushButton(btnStopServer);
                splitButton.AddPushButton(btnStopRenderServer);
                splitButton.AddPushButton(btnCheckServer);

                panel.AddItem(btnData);
                panel.AddItem(btnStartEnhancer);
                panel.AddItem(btnSettings);
                panel.AddItem(btnEnhancer);
            }
            catch { }
        }
    }

    // ---- COMMAND TO OPEN AI ENHANCER ----
    [Transaction(TransactionMode.Manual)]
    public class OpenAIEnhancerCommand : IExternalCommand
    {

        public Result Execute(ExternalCommandData commandData, ref string message, ElementSet elements)
        {
            try
            {
                // Check if server is already running
                if (!IsServerRunning())
                {
                    // Start the render server
                    if (!StartRenderServer())
                    {
                        string assemblyDir = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
                        TaskDialog.Show("AI Enhancer",
                            "Could not start the AI Render Server.\n\n" +
                            $"Please ensure start_render_server.bat exists in:\n" +
                            $"  - {Path.Combine(assemblyDir, "server")}\n" +
                            $"  - {Path.Combine(assemblyDir, "..", "..", "server")}");
                        return Result.Failed;
                    }

                    // Wait for server to be ready
                    System.Threading.Thread.Sleep(2000);
                }

                // Open browser to render UI
                Process.Start(new ProcessStartInfo
                {
                    FileName = ServerConfig.RenderServerUrl,
                    UseShellExecute = true
                });

                return Result.Succeeded;
            }
            catch (Exception ex)
            {
                TaskDialog.Show("AI Enhancer Error", ex.Message);
                return Result.Failed;
            }
        }

        private bool IsServerRunning()
        {
            try
            {
                using (var client = new HttpClient())
                {
                    client.Timeout = TimeSpan.FromSeconds(2);
                    var response = client.GetAsync(ServerConfig.RenderServerUrl).Result;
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
                string assemblyDir = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
                string[] possiblePaths = new string[]
                {
                    // Installed location (relative to assembly)
                    Path.Combine(assemblyDir, "server", "start_render_server.bat"),
                    // Development locations (relative to assembly)
                    Path.Combine(assemblyDir, "..", "..", "server", "start_render_server.bat"),
                    Path.Combine(assemblyDir, "start_render_server.bat"),
                    // Additional development paths
                    Path.Combine(assemblyDir, "..", "server", "start_render_server.bat"),
                };

                string batPath = null;
                foreach (string path in possiblePaths)
                {
                    if (File.Exists(path))
                    {
                        batPath = path;
                        break;
                    }
                }

                if (batPath == null) return false;

                // Track in App for kill switch on shutdown
                App.RenderServerProcess = Process.Start(new ProcessStartInfo
                {
                    FileName = batPath,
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
    }

    // ---- COMMAND TO SHOW ENHANCER PANEL ----
    [Transaction(TransactionMode.Manual)]
    public class StartEnhancerServerCommand : IExternalCommand
    {
        public Result Execute(ExternalCommandData commandData, ref string message, ElementSet elements)
        {
            try
            {
                DockablePane pane = commandData.Application.GetDockablePane(App.EnhancerPaneId);
                if (pane != null)
                {
                    pane.Show();
                }
                else
                {
                    TaskDialog.Show("Error", "Enhancer panel not found. Please restart Revit.");
                }
                return Result.Succeeded;
            }
            catch (Exception ex)
            {
                TaskDialog.Show("Enhancer Error", ex.Message);
                return Result.Failed;
            }
        }
    }

    // ---- COMMAND TO START PYTHON SERVER (UPDATED FOR EXE) ----
    [Transaction(TransactionMode.Manual)]
    public class StartServerCommand : IExternalCommand
    {
        public Result Execute(ExternalCommandData commandData, ref string message, ElementSet elements)
        {
            return StartServerInternal();
        }

        public static Result StartServerInternal()
        {
            try
            {
                // Check if already running
                if (App.PythonServerProcess != null && !App.PythonServerProcess.HasExited)
                {
                    TaskDialog.Show("Server Status", "AI Brain is already running!");
                    return Result.Succeeded;
                }

                // 🛑 CHANGED: Look for EXE, not .py
                string serverPath = FindServerExe();

                if (string.IsNullOrEmpty(serverPath))
                {
                    TaskDialog.Show("Server Missing",
                        "Could not find 'RevitAI_Brain.exe'.\n\n" +
                        "Please copy it from your 'dist' folder to:\n" +
                        Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location));
                    return Result.Failed;
                }

                // 🛑 CHANGED: Launch EXE directly (Hidden window preferred for production)
                ProcessStartInfo startInfo = new ProcessStartInfo
                {
                    FileName = serverPath,
                    UseShellExecute = false, // Must be false to hide window or redirect output
                    CreateNoWindow = true,   // Set to TRUE to hide the black console window
                    WindowStyle = ProcessWindowStyle.Hidden
                };

                App.PythonServerProcess = Process.Start(startInfo);

                // Optional: Give it a moment to spin up
                System.Threading.Thread.Sleep(1000);

                return Result.Succeeded;
            }
            catch (Exception ex)
            {
                TaskDialog.Show("Error", $"Failed to start AI Brain:\n{ex.Message}");
                return Result.Failed;
            }
        }

        private static string FindServerExe()
        {
            string dllPath = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);

            string[] searchPaths = new string[]
            {
                Path.Combine(dllPath, "Brain", "RevitAI_Brain.exe"),        // Installed location (subfolder)
                Path.Combine(dllPath, "RevitAI_Brain.exe"),                // Next to DLL
                Path.Combine(dllPath, "dist", "RevitAI_Brain.exe"),        // Dev environment
                Path.Combine(dllPath, "..", "..", "dist", "RevitAI_Brain", "RevitAI_Brain.exe"),  // Dev relative
            };

            foreach (string path in searchPaths)
            {
                if (File.Exists(path)) return path;
            }
            return null;
        }
    }

    // ---- COMMAND TO STOP PYTHON SERVER ----
    [Transaction(TransactionMode.Manual)]
    public class StopServerCommand : IExternalCommand
    {
        public Result Execute(ExternalCommandData commandData, ref string message, ElementSet elements)
        {
            try
            {
                // 🛑 ROBUST KILL: Kills by name, not just by variable
                var processes = Process.GetProcessesByName("RevitAI_Brain");
                int count = 0;

                foreach (var p in processes)
                {
                    p.Kill();
                    count++;
                }

                App.PythonServerProcess = null;

                if (count > 0)
                    TaskDialog.Show("Server Stopped", $"Terminated {count} instance(s) of AI Brain.");
                else
                    TaskDialog.Show("Server Stopped", "No running AI Brain processes found.");

                return Result.Succeeded;
            }
            catch (Exception ex)
            {
                TaskDialog.Show("Error", "Failed to stop server: " + ex.Message);
                return Result.Failed;
            }
        }
    }

    // ---- COMMAND TO STOP RENDER SERVER (PORT 5000) ----
    [Transaction(TransactionMode.Manual)]
    public class StopRenderServerCommand : IExternalCommand
    {
        public Result Execute(ExternalCommandData commandData, ref string message, ElementSet elements)
        {
            try
            {
                App.KillRenderServer();
                TaskDialog.Show("Render Server", "AI Render Enhancer server stopped (port 5000).");
                return Result.Succeeded;
            }
            catch (Exception ex)
            {
                TaskDialog.Show("Error", "Failed to stop render server: " + ex.Message);
                return Result.Failed;
            }
        }
    }

    // ---- COMMAND TO CHECK SERVER STATUS (Updated Port) ----
    [Transaction(TransactionMode.Manual)]
    public class CheckServerCommand : IExternalCommand
    {
        public Result Execute(ExternalCommandData commandData, ref string message, ElementSet elements)
        {
            try
            {
                string status = $"=== AI BRAIN (Port {ServerConfig.AI_BRAIN_PORT}) ===\n";

                // 1. Check AI Brain Process
                var processes = Process.GetProcessesByName("RevitAI_Brain");
                if (processes.Length > 0)
                    status += $"[OK] PROCESS RUNNING (PID: {processes[0].Id})";
                else
                    status += "[X] PROCESS NOT FOUND";

                // 2. Check AI Brain Connection
                try
                {
                    using (var client = new HttpClient())
                    {
                        client.Timeout = TimeSpan.FromSeconds(2);
                        var response = client.GetAsync($"{ServerConfig.AiBrainUrl}/log-stream").Result;
                        if (response.IsSuccessStatusCode)
                            status += $"\n[OK] PORT {ServerConfig.AI_BRAIN_PORT} RESPONDING";
                        else
                            status += $"\n[!] PORT {ServerConfig.AI_BRAIN_PORT} ERROR ({response.StatusCode})";
                    }
                }
                catch
                {
                    status += $"\n[X] PORT {ServerConfig.AI_BRAIN_PORT} UNREACHABLE";
                }

                status += $"\n\n=== RENDER ENHANCER (Port {ServerConfig.RENDER_SERVER_PORT}) ===\n";

                // 3. Check Render Server
                try
                {
                    using (var client = new HttpClient())
                    {
                        client.Timeout = TimeSpan.FromSeconds(2);
                        var response = client.GetAsync(ServerConfig.RenderServerUrl).Result;
                        if (response.IsSuccessStatusCode)
                            status += $"[OK] PORT {ServerConfig.RENDER_SERVER_PORT} RESPONDING";
                        else
                            status += $"[!] PORT {ServerConfig.RENDER_SERVER_PORT} ERROR ({response.StatusCode})";
                    }
                }
                catch
                {
                    status += $"[X] PORT {ServerConfig.RENDER_SERVER_PORT} NOT RUNNING";
                }

                TaskDialog.Show("Server Status", status);
                return Result.Succeeded;
            }
            catch (Exception ex)
            {
                TaskDialog.Show("Error", ex.Message);
                return Result.Failed;
            }
        }
    }

    // ---- COMMAND TO SHOW SETTINGS (Unchanged) ----
    [Transaction(TransactionMode.Manual)]
    public class ShowSettingsCommand : IExternalCommand
    {
        public Result Execute(ExternalCommandData commandData, ref string message, ElementSet elements)
        {
            try
            {
                SettingsWindow settingsWindow = new SettingsWindow();
                settingsWindow.ShowDialog();
                return Result.Succeeded;
            }
            catch (Exception ex)
            {
                TaskDialog.Show("Settings Error", ex.Message);
                return Result.Failed;
            }
        }
    }

    // ---- COMMAND TO SHOW THE PANE (Unchanged) ----
    [Transaction(TransactionMode.Manual)]
    public class ShowPaneCommand : IExternalCommand
    {
        public Result Execute(ExternalCommandData commandData, ref string message, ElementSet elements)
        {
            try
            {
                DockablePane pane = commandData.Application.GetDockablePane(App.PaneId);
                if (pane != null) pane.Show();
                return Result.Succeeded;
            }
            catch (Exception ex)
            {
                message = ex.Message;
                return Result.Failed;
            }
        }
    }
}