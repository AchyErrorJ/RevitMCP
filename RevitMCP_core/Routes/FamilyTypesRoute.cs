using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Newtonsoft.Json;

namespace RevitMCP.Routes
{
    public static class FamilyTypesRoute
    {
        // ---- Helper Logic to avoid repeating code ----
        private static string ListTypesByCategory(Document doc, BuiltInCategory category)
        {
            try
            {
                // Use the Utils helper we created earlier
                var elements = Utils.GetTypesByCategory(doc, category);
                var data = new List<object>();

                foreach (Element el in elements)
                {
                    string name = Utils.GetSafeName(el);

                    // If it's a FamilySymbol, we want "FamilyName : TypeName"
                    // This helps the LLM distinguish between types with the same name in different families
                    if (el is FamilySymbol fs)
                    {
                        if (fs.Family != null)
                        {
                            name = $"{fs.Family.Name} : {fs.Name}";
                        }
                    }

                    data.Add(new
                    {
                        name = name,
                        id = Utils.GetSafeId(el)
                    });
                }

                // Sort alphabetically by name
                var sortedData = data.OrderBy(x => ((dynamic)x).name).ToList();

                return JsonConvert.SerializeObject(sortedData);
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- PUBLIC ENDPOINTS ----

        public static string ListDoorTypes(Document doc)
        {
            return ListTypesByCategory(doc, BuiltInCategory.OST_Doors);
        }

        public static string ListWindowTypes(Document doc)
        {
            return ListTypesByCategory(doc, BuiltInCategory.OST_Windows);
        }

        public static string ListFurnitureTypes(Document doc)
        {
            return ListTypesByCategory(doc, BuiltInCategory.OST_Furniture);
        }

        public static string ListCeilingTypes(Document doc)
        {
            return ListTypesByCategory(doc, BuiltInCategory.OST_Ceilings);
        }
    }
}