using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace RevitMCP.Routes
{
    public static class SearchRoute
    {
        public static string SearchTypes(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string categoryName = data["category"]?.ToString();
                string query = data["query"]?.ToString();

                if (string.IsNullOrEmpty(categoryName) || string.IsNullOrEmpty(query))
                    return JsonConvert.SerializeObject(new { error = "Category and Query required" });

                // 1. Map String to BuiltInCategory
                BuiltInCategory bic = BuiltInCategory.INVALID;

                // Simple mapping for common types (You can expand this or use a helper)
                if (categoryName.Equals("Doors", StringComparison.OrdinalIgnoreCase)) bic = BuiltInCategory.OST_Doors;
                else if (categoryName.Equals("Windows", StringComparison.OrdinalIgnoreCase)) bic = BuiltInCategory.OST_Windows;
                else if (categoryName.Equals("Furniture", StringComparison.OrdinalIgnoreCase)) bic = BuiltInCategory.OST_Furniture;
                else if (categoryName.Equals("Walls", StringComparison.OrdinalIgnoreCase)) bic = BuiltInCategory.OST_Walls;
                else if (categoryName.Equals("Floors", StringComparison.OrdinalIgnoreCase)) bic = BuiltInCategory.OST_Floors;
                else if (categoryName.Equals("Roofs", StringComparison.OrdinalIgnoreCase)) bic = BuiltInCategory.OST_Roofs;

                if (bic == BuiltInCategory.INVALID)
                    return JsonConvert.SerializeObject(new { error = $"Category '{categoryName}' not supported for search yet." });

                // 2. Collect and Filter
                // We use Utils.GetTypesByCategory to get symbols/types
                var allTypes = Utils.GetTypesByCategory(doc, bic);
                var matches = new List<object>();

                foreach (Element e in allTypes)
                {
                    string name = Utils.GetSafeName(e);
                    string famName = (e is FamilySymbol fs) ? fs.Family.Name : "";

                    // CHECK: Does the Query appear in the Name OR Family Name?
                    bool nameMatch = name.IndexOf(query, StringComparison.OrdinalIgnoreCase) >= 0;
                    bool famMatch = famName.IndexOf(query, StringComparison.OrdinalIgnoreCase) >= 0;

                    if (nameMatch || famMatch)
                    {
                        // Construct the full display name
                        string displayName = string.IsNullOrEmpty(famName) ? name : $"{famName} : {name}";

                        matches.Add(new
                        {
                            name = displayName,
                            id = Utils.GetSafeId(e)
                        });
                    }
                }

                // Limit results to save tokens (e.g. max 20 matches)
                if (matches.Count > 20)
                {
                    return JsonConvert.SerializeObject(new
                    {
                        warning = $"Found {matches.Count} matches. Showing top 20. Be more specific.",
                        results = matches.Take(20)
                    });
                }

                return JsonConvert.SerializeObject(matches);
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }
    }
}