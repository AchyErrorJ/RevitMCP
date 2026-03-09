using Autodesk.Revit.Attributes;
using Autodesk.Revit.DB;
using Autodesk.Revit.UI;
using System;
using System.Reflection;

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
        private DockablePaneId _paneId;

        public Result OnStartup(UIControlledApplication application)
        {
            _instance = this;

            try
            {
                _paneId = new DockablePaneId(new Guid("A1B2C3D4-E5F6-7890-ABCD-EF1234567890"));

                var provider = new ChatPaneProvider();
                application.RegisterDockablePane(_paneId, "AriA - AI Assistant", provider);

                CreateRibbonPanel(application);

                Log("AriA started successfully");
                return Result.Succeeded;
            }
            catch (Exception ex)
            {
                TaskDialog.Show("AriA Error", "Failed to start: " + ex.Message);
                return Result.Failed;
            }
        }

        public Result OnShutdown(UIControlledApplication application)
        {
            return Result.Succeeded;
        }

        private void CreateRibbonPanel(UIControlledApplication application)
        {
            string tabName = "AriA";
            application.CreateRibbonTab(tabName);

            RibbonPanel panel = application.CreateRibbonPanel(tabName, "AI Assistant");

            string assemblyPath = Assembly.GetExecutingAssembly().Location;

            PushButtonData buttonData = new PushButtonData(
                "ShowChat",
                "Chat",
                assemblyPath,
                typeof(ShowChatCommand).FullName);

            PushButton pushButton = panel.AddItem(buttonData) as PushButton;
            pushButton.ToolTip = "Open AriA AI Chat Panel";

            PushButtonData settingsData = new PushButtonData(
                "Settings",
                "Settings",
                assemblyPath,
                typeof(ShowSettingsCommand).FullName);

            PushButton settingsButton = panel.AddItem(settingsData) as PushButton;
            settingsButton.ToolTip = "AriA Settings";
        }

        public static void Log(string message)
        {
            System.Diagnostics.Debug.WriteLine("[AriA] " + message);
        }

        public static AriAApp Instance
        {
            get { return _instance; }
        }
    }

    /// <summary>
    /// Dockable pane provider for ChatPanel
    /// </summary>
    public class ChatPaneProvider : IDockablePaneProvider
    {
        public void SetupDockablePane(DockablePaneProviderData data)
        {
            // Don't set DockablePane here - we'll handle it differently
            // due to XAML compilation issues with Revit 2026 DLLs
        }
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
                TaskDialog.Show("AriA", "Chat panel - Coming soon! The dockable pane UI is being fixed for Revit 2026 compatibility.");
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
                TaskDialog.Show("AriA Settings", "Settings functionality - coming soon!");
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
