using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Autodesk.Revit.UI;
using Newtonsoft.Json.Linq;

namespace RevitMCP.Routes // <--- Ensure this matches your project namespace
{
    public static class FamilySetupRoutes
    {
        // ---------------------------------------------------------
        // 1. LIST TEMPLATES
        // ---------------------------------------------------------
        public static object ListTemplates(Document doc)
        {
            try
            {
                // Get the default path for Family Templates from Revit.ini / Options
                string templatePath = doc.Application.FamilyTemplatePath;

                // Safety check if path is missing
                if (string.IsNullOrEmpty(templatePath) || !Directory.Exists(templatePath))
                {
                    return new { status = "error", message = "Revit Family Template path is not set in Options or does not exist." };
                }

                // Get all .rft files
                var files = Directory.GetFiles(templatePath, "*.rft", SearchOption.TopDirectoryOnly)
                                     .Select(Path.GetFileName)
                                     .ToList();

                return new
                {
                    status = "success",
                    count = files.Count,
                    path = templatePath,
                    templates = files
                };
            }
            catch (Exception ex)
            {
                return new { status = "error", message = "Failed to list templates: " + ex.Message };
            }
        }

        // ---------------------------------------------------------
        // 2. CREATE NEW FAMILY (with UIApplication for proper activation)
        // ---------------------------------------------------------
        public static object CreateNewFamily(UIApplication uiApp, JObject data)
        {
            try
            {
                Document doc = uiApp.ActiveUIDocument.Document;
                string templateName = data["template_name"]?.ToString();
                string familyName = data["family_name"]?.ToString() ?? "NewFamily";
                bool autoOpen = data["auto_open"]?.ToObject<bool>() ?? true;

                // Validate template name
                if (string.IsNullOrEmpty(templateName))
                {
                    return new { status = "error", message = "template_name is required" };
                }

                string rootPath = doc.Application.FamilyTemplatePath;
                LogStreamer.Log($"Template path: {rootPath}, Template: {templateName}", "info");

                string fullPath = Path.Combine(rootPath, templateName);

                // Handle case where user forgot ".rft"
                if (!fullPath.EndsWith(".rft")) fullPath += ".rft";

                if (!File.Exists(fullPath))
                {
                    return new { status = "error", message = $"Template not found at: {fullPath}" };
                }

                // Create the new Family Document from template
                Document familyDoc = doc.Application.NewFamilyDocument(fullPath);

                if (familyDoc == null)
                {
                    return new { status = "error", message = "Failed to create family document" };
                }

                // Save to a temp location
                string tempFolder = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                    "RevitMCP",
                    "TempFamilies"
                );
                Directory.CreateDirectory(tempFolder);

                string savePath = Path.Combine(tempFolder, familyName + ".rfa");

                // Save the new family
                SaveAsOptions saveOpts = new SaveAsOptions { OverwriteExistingFile = true };
                familyDoc.SaveAs(savePath, saveOpts);

                LogStreamer.Log($"Family saved to: {savePath}", "info");

                // The familyDoc from NewFamilyDocument IS now the active document
                // We don't need to close and reopen - just verify it's active
                bool isActive = uiApp.ActiveUIDocument?.Document?.Title == familyDoc.Title;

                if (!isActive && autoOpen)
                {
                    // If not active, close and reopen
                    familyDoc.Close(false);
                    try
                    {
                        uiApp.OpenAndActivateDocument(savePath);
                        LogStreamer.Log($"Opened family via OpenAndActivateDocument", "info");
                    }
                    catch (Exception openEx)
                    {
                        LogStreamer.Log($"OpenAndActivateDocument failed: {openEx.Message}, returning path for manual open", "warning");
                        return new
                        {
                            status = "success",
                            message = $"Family created but needs manual activation",
                            path = savePath,
                            family_name = familyName,
                            requires_manual_open = true
                        };
                    }
                }

                // Check final state
                var activeDoc = uiApp.ActiveUIDocument?.Document;
                return new
                {
                    status = "success",
                    message = $"Created family: {familyName}",
                    title = activeDoc?.Title ?? familyName,
                    path = savePath,
                    is_family_document = activeDoc?.IsFamilyDocument ?? false,
                    is_active = activeDoc?.Title == familyName || activeDoc?.Title?.Contains(familyName) == true
                };
            }
            catch (Exception ex)
            {
                LogStreamer.Log($"CreateNewFamily error: {ex.Message}", "error");
                return new { status = "error", message = "Failed to create family: " + ex.Message };
            }
        }

        // ---------------------------------------------------------
        // 3. OPEN FAMILY FILE (explicit open and activate)
        // ---------------------------------------------------------
        public static object OpenFamilyFile(UIApplication uiApp, JObject data)
        {
            try
            {
                string familyPath = data["path"]?.ToString();

                if (string.IsNullOrEmpty(familyPath))
                {
                    return new { status = "error", message = "path is required" };
                }

                if (!File.Exists(familyPath))
                {
                    return new { status = "error", message = $"File not found: {familyPath}" };
                }

                LogStreamer.Log($"Opening family: {familyPath}", "info");

                // Open and activate
                UIDocument uiDoc = uiApp.OpenAndActivateDocument(familyPath);

                return new
                {
                    status = "success",
                    message = "Family opened and activated",
                    title = uiDoc.Document.Title,
                    path = familyPath,
                    is_family_document = uiDoc.Document.IsFamilyDocument
                };
            }
            catch (Exception ex)
            {
                LogStreamer.Log($"OpenFamilyFile error: {ex.Message}", "error");
                return new { status = "error", message = "Failed to open family: " + ex.Message };
            }
        }

        // Legacy overload for backwards compatibility
        public static object CreateNewFamily(Document doc, JObject data)
        {
            try
            {
                string templateName = data["template_name"].ToString();
                string rootPath = doc.Application.FamilyTemplatePath;
                string fullPath = Path.Combine(rootPath, templateName);

                if (!fullPath.EndsWith(".rft")) fullPath += ".rft";

                if (!File.Exists(fullPath))
                {
                    return new { status = "error", message = $"Template not found at: {fullPath}" };
                }

                Document familyDoc = doc.Application.NewFamilyDocument(fullPath);

                return new
                {
                    status = "success",
                    message = $"Created new family from {templateName}",
                    title = familyDoc.Title,
                    warning = "Family created but NOT activated. Use UIApplication overload for auto-activation."
                };
            }
            catch (Exception ex)
            {
                return new { status = "error", message = "Failed to create family: " + ex.Message };
            }
        }
    }
}