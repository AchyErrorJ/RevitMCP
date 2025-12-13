using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Newtonsoft.Json;

namespace RevitMCP
{
    public static class Utils
    {
        // ---- NEW: Centralized Serializer ----
        public static string Serialize(object data)
        {
            var settings = new JsonSerializerSettings
            {
                // 1. Remove whitespace (Minify)
                Formatting = Formatting.None,
                // 2. Drop null properties to save space
                NullValueHandling = NullValueHandling.Ignore
            };
            return JsonConvert.SerializeObject(data, settings);
        }
        // -------------------------------------

        public static string GetSafeId(Element e)
        {
            if (e == null) return null;
            return e.Id.ToString();
        }

        public static string GetSafeName(Element e)
        {
            if (e == null) return "Unknown";
            try
            {
                if (string.IsNullOrEmpty(e.Name)) return $"Element {e.Id}";
                return e.Name;
            }
            catch { return "Error getting name"; }
        }

        public static IList<Element> GetTypesByCategory(Document doc, BuiltInCategory category)
        {
            var symbols = new FilteredElementCollector(doc)
                .OfCategory(category)
                .OfClass(typeof(FamilySymbol))
                .ToElements();

            if (symbols.Count > 0) return symbols;

            return new FilteredElementCollector(doc)
                .OfCategory(category)
                .WhereElementIsElementType()
                .ToElements();
        }

        public static Level GetLevelByName(Document doc, string levelName)
        {
            return new FilteredElementCollector(doc)
                .OfClass(typeof(Level))
                .Cast<Level>()
                .FirstOrDefault(l => l.Name.Equals(levelName, StringComparison.OrdinalIgnoreCase));
        }

        public static ViewFamilyType GetViewFamilyType(Document doc, ViewFamily viewFamily)
        {
            return new FilteredElementCollector(doc)
                .OfClass(typeof(ViewFamilyType))
                .Cast<ViewFamilyType>()
                .FirstOrDefault(x => x.ViewFamily == viewFamily);
        }
    }
}