using System;
using System.Linq;
using Autodesk.Revit.DB;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace RevitMCP.Routes
{
    public static class FamilyLoadRoute
    {
        public static string LoadFamily(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string path = data["file_path"]?.ToString();

                if (string.IsNullOrEmpty(path))
                    return JsonConvert.SerializeObject(new { error = "file_path required" });

                if (!System.IO.File.Exists(path))
                    return JsonConvert.SerializeObject(new { error = "File not found at path: " + path });

                using (Transaction t = new Transaction(doc, "Load Family C#"))
                {
                    t.Start();

                    Family family = null;
                    // LoadFamily returns false if the family is already loaded.
                    // But it usually sets the 'family' out parameter to the existing one.
                    if (!doc.LoadFamily(path, out family) && family == null)
                    {
                        // If LoadFamily returned false and family is null, we might need to find it manually
                        string fileName = System.IO.Path.GetFileNameWithoutExtension(path);
                        family = new FilteredElementCollector(doc)
                            .OfClass(typeof(Family))
                            .FirstOrDefault(f => f.Name.Equals(fileName, StringComparison.OrdinalIgnoreCase)) as Family;
                    }

                    if (family == null)
                    {
                        t.RollBack();
                        return JsonConvert.SerializeObject(new { error = "Failed to load family (or it is already loaded but could not be retrieved)." });
                    }

                    // Activate all symbols (types) so they are ready to use immediately
                    foreach (ElementId symbolId in family.GetFamilySymbolIds())
                    {
                        FamilySymbol symbol = doc.GetElement(symbolId) as FamilySymbol;
                        if (symbol != null && !symbol.IsActive) symbol.Activate();
                    }

                    string famName = family.Name;
                    string id = Utils.GetSafeId(family);

                    t.Commit();

                    return JsonConvert.SerializeObject(new
                    {
                        status = "success",
                        family_name = famName,
                        id = id
                    });
                }
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }
    }
}