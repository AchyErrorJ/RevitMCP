using Autodesk.Revit.Attributes;
using Autodesk.Revit.DB;
using Autodesk.Revit.UI;
using System;
using System.Reflection;
using System.IO;

namespace AriA
{
    /// <summary>
    /// AriA - Assistant pour Revit IA
    /// Main entry point for the Revit add-in
    /// </summary>
    [Transaction(TransactionMode.Manual)]
    [Regeneration(RegenerationOption.Manual)]
    public class AriAApp : IExternalApplication
    {
        private static AriAApp _instance;
        private ChatPanelDockable _dockablePanel;
        private DockablePaneId _paneId;

        public Result OnStartup(UIControlledApplication application)
        {
            _instance = this;

            try
            {
                // Create dockable pane ID
                _paneId = new DockablePaneId(new Guid("A1B2C3D4-E5F6-7890-ABCD-EF1234567890"));

                // Register dockable panel
                ChatPanelDockable.Register(application, _paneId);

                // Create ribbon panel and button
                CreateRibbonPanel(application);

                // Subscribe to Revit events for selection awareness
                application.SelectionChanged += OnSelectionChanged;

                Log("AriA started successfully");
                return Result.Succeeded;
            }
            catch (Exception ex)
            {
                TaskDialog.Show("AriA Error", $"Failed to start: {ex.Message}");
                return Result.Failed;
            }
        }

        public Result OnShutdown(UIControlledApplication application)
        {
            try
            {
                application.SelectionChanged -= OnSelectionChanged;
                _dockablePanel?.Disconnect();
                return Result.Succeeded;
            }
            catch
            {
                return Result.Failed;
            }
        }

        private void CreateRibbonPanel(UIControlledApplication application)
        {
            // Create ribbon tab
            string tabName = "AriA";
            application.CreateRibbonTab(tabName);

            // Create ribbon panel
            RibbonPanel panel = application.CreateRibbonPanel(tabName, "AI Assistant");

            // Get assembly path
            string assemblyPath = Assembly.GetExecutingAssembly().Location;

            // Create push button
            PushButtonData buttonData = new PushButtonData(
                "ShowChat",
                "Chat",
                assemblyPath,
                typeof(ShowChatCommand).FullName);

            PushButton pushButton = panel.AddItem(buttonData) as PushButton;
            pushButton.ToolTip = "Open AriA AI Chat Panel";

            // Create settings button
            PushButtonData settingsData = new PushButtonData(
                "Settings",
                "Settings",
                assemblyPath,
                typeof(ShowSettingsCommand).FullName);

            PushButton settingsButton = panel.AddItem(settingsData) as PushButton;
            settingsButton.ToolTip = "AriA Settings";
        }

        private void OnSelectionChanged(object sender, SelectionChangedEventArgs e)
        {
            // Notify chat panel of selection change for context awareness
            var selectedIds = e.GetSelectedElements();
            _dockablePanel?.UpdateSelectionContext(selectedIds);
        }

        public static void Log(string message)
        {
            // Could write to Revit journal or debug output
            System.Diagnostics.Debug.WriteLine($"[AriA] {message}");
        }

        public static AriAApp Instance => _instance;
    }

    /// <summary>
    /// Command to show the chat panel
    /// </summary>
    [Transaction(TransactionMode.ReadOnly)]
    public class ShowChatCommand : IExternalCommand
    {
        public Result Execute(ExternalCommandData commandData, ref string message, ElementSet elements)
        {
            try
            {
                var uiApp = commandData.Application;
                var dockablePaneId = new DockablePaneId(new Guid("A1B2C3D4-E5F6-7890-ABCD-EF1234567890"));
                var pane = uiApp.GetDockablePane(dockablePaneId);
                pane.Show();
                return Result.Succeeded;
            }
            catch (Exception ex)
            {
                message = ex.Message;
                return Result.Failed;
            }
        }
    }

    /// <summary>
    /// Command to show settings
    /// </summary>
    [Transaction(TransactionMode.ReadOnly)]
    public class ShowSettingsCommand : IExternalCommand
    {
        public Result Execute(ExternalCommandData commandData, ref string message, ElementSet elements)
        {
            try
            {
                var window = new SettingsWindow();
                window.ShowDialog();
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
