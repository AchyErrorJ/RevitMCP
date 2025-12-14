using System;
using System.IO;
using Autodesk.Revit.DB;
using Autodesk.Revit.UI;
using Newtonsoft.Json.Linq;

namespace RevitMCP.Routes
{
    /// <summary>
    /// Routes for managing family document state and verification.
    /// Ensures operations run in the correct document context.
    /// </summary>
    public static class FamilyDocumentRoute
    {
        // ---------------------------------------------------------
        // 1. GET CURRENT DOCUMENT STATUS
        // ---------------------------------------------------------
        /// <summary>
        /// Returns information about the currently active document.
        /// Use this to verify you're in the right context before family operations.
        /// </summary>
        public static object GetDocumentStatus(Document doc)
        {
            try
            {
                return new
                {
                    status = "success",
                    is_family_document = doc.IsFamilyDocument,
                    document_title = doc.Title,
                    path = doc.PathName,
                    is_modifiable = doc.IsModifiable,
                    is_read_only = doc.IsReadOnly,
                    family_category = doc.IsFamilyDocument ? GetFamilyCategory(doc) : null
                };
            }
            catch (Exception ex)
            {
                return new { status = "error", message = "Failed to get document status: " + ex.Message };
            }
        }

        // ---------------------------------------------------------
        // 2. VERIFY FAMILY DOCUMENT (with helpful error)
        // ---------------------------------------------------------
        /// <summary>
        /// Verifies the active document is a family document.
        /// Returns detailed error if not, helping users understand what to do.
        /// </summary>
        public static object VerifyFamilyDocument(Document doc)
        {
            try
            {
                if (doc.IsFamilyDocument)
                {
                    return new
                    {
                        status = "success",
                        message = "Active document is a family",
                        is_family_document = true,
                        document_title = doc.Title,
                        family_category = GetFamilyCategory(doc)
                    };
                }
                else
                {
                    return new
                    {
                        status = "error",
                        message = "Active document is NOT a family. Please open or create a family document first.",
                        is_family_document = false,
                        document_title = doc.Title,
                        hint = "Use 'create_new_family_document' to create a family, then switch to it in Revit before continuing."
                    };
                }
            }
            catch (Exception ex)
            {
                return new { status = "error", message = "Verification failed: " + ex.Message };
            }
        }

        // ---------------------------------------------------------
        // 3. SAVE FAMILY DOCUMENT
        // ---------------------------------------------------------
        /// <summary>
        /// Saves the current family document to disk.
        /// </summary>
        public static object SaveFamily(Document doc, JObject data)
        {
            if (!doc.IsFamilyDocument)
            {
                return new { status = "error", message = "Can only save family documents. Current document is a project." };
            }

            try
            {
                string path = data["path"]?.ToString();
                bool overwrite = data["overwrite"]?.ToObject<bool>() ?? true;

                if (string.IsNullOrEmpty(path))
                {
                    // Save to current location or default
                    if (!string.IsNullOrEmpty(doc.PathName))
                    {
                        path = doc.PathName;
                    }
                    else
                    {
                        // Generate a default path
                        string familiesFolder = Path.Combine(
                            Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),
                            "RevitMCP_Families"
                        );
                        Directory.CreateDirectory(familiesFolder);
                        path = Path.Combine(familiesFolder, doc.Title + ".rfa");
                    }
                }

                // Ensure .rfa extension
                if (!path.EndsWith(".rfa", StringComparison.OrdinalIgnoreCase))
                {
                    path += ".rfa";
                }

                // Create directory if needed
                string directory = Path.GetDirectoryName(path);
                if (!string.IsNullOrEmpty(directory) && !Directory.Exists(directory))
                {
                    Directory.CreateDirectory(directory);
                }

                // Save options
                SaveAsOptions options = new SaveAsOptions
                {
                    OverwriteExistingFile = overwrite
                };

                doc.SaveAs(path, options);

                return new
                {
                    status = "success",
                    message = $"Family saved to: {path}",
                    path = path,
                    family_name = doc.Title
                };
            }
            catch (Exception ex)
            {
                return new { status = "error", message = "Failed to save family: " + ex.Message };
            }
        }

        // ---------------------------------------------------------
        // 4. LOAD FAMILY INTO PROJECT
        // ---------------------------------------------------------
        /// <summary>
        /// Loads the current family into a project document.
        /// Requires switching between documents.
        /// </summary>
        public static object LoadFamilyIntoProject(UIApplication uiApp, JObject data)
        {
            try
            {
                string familyPath = data["family_path"]?.ToString();
                string projectDocTitle = data["project_title"]?.ToString();

                if (string.IsNullOrEmpty(familyPath))
                {
                    return new { status = "error", message = "family_path is required" };
                }

                if (!File.Exists(familyPath))
                {
                    return new { status = "error", message = $"Family file not found: {familyPath}" };
                }

                // Find project document
                Document projectDoc = null;
                foreach (Document doc in uiApp.Application.Documents)
                {
                    if (!doc.IsFamilyDocument)
                    {
                        if (string.IsNullOrEmpty(projectDocTitle) || doc.Title == projectDocTitle)
                        {
                            projectDoc = doc;
                            break;
                        }
                    }
                }

                if (projectDoc == null)
                {
                    return new { status = "error", message = "No project document found. Please open a project first." };
                }

                // Load family
                using (Transaction t = new Transaction(projectDoc, "Load Family"))
                {
                    t.Start();

                    Family loadedFamily;
                    bool loaded = projectDoc.LoadFamily(familyPath, out loadedFamily);

                    t.Commit();

                    if (loaded && loadedFamily != null)
                    {
                        return new
                        {
                            status = "success",
                            message = $"Family loaded into project: {projectDoc.Title}",
                            family_name = loadedFamily.Name,
                            family_id = loadedFamily.Id.Value.ToString()
                        };
                    }
                    else
                    {
                        return new
                        {
                            status = "warning",
                            message = "Family may already exist in project or load was skipped"
                        };
                    }
                }
            }
            catch (Exception ex)
            {
                return new { status = "error", message = "Failed to load family: " + ex.Message };
            }
        }

        // ---------------------------------------------------------
        // HELPER: Get Family Category
        // ---------------------------------------------------------
        private static string GetFamilyCategory(Document doc)
        {
            try
            {
                if (doc.IsFamilyDocument && doc.OwnerFamily != null)
                {
                    return doc.OwnerFamily.FamilyCategory?.Name ?? "Unknown";
                }
            }
            catch { }
            return "Unknown";
        }
    }
}
