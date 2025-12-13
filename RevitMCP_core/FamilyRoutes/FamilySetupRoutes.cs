using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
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
        // 2. CREATE NEW FAMILY
        // ---------------------------------------------------------
        public static object CreateNewFamily(Document doc, JObject data)
        {
            try
            {
                string templateName = data["template_name"].ToString();
                string rootPath = doc.Application.FamilyTemplatePath;
                string fullPath = Path.Combine(rootPath, templateName);

                // Handle case where user forgot ".rft"
                if (!fullPath.EndsWith(".rft")) fullPath += ".rft";

                if (!File.Exists(fullPath))
                {
                    return new { status = "error", message = $"Template not found at: {fullPath}" };
                }

                // DO THE WORK: Create the new Family Document
                // Note: This returns the NEW document. In a server context, 
                // we usually just confirm creation. Switching active view depends on your setup.
                Document familyDoc = doc.Application.NewFamilyDocument(fullPath);

                return new
                {
                    status = "success",
                    message = $"Created new family from {templateName}",
                    title = familyDoc.Title
                };
            }
            catch (Exception ex)
            {
                return new { status = "error", message = "Failed to create family: " + ex.Message };
            }
        }
    }
}