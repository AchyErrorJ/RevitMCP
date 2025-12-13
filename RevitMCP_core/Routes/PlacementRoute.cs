using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Autodesk.Revit.DB.Structure;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace RevitMCP.Routes
{
    public static class PlacementRoute
    {
        private static FamilySymbol FindFamilySymbol(Document doc, string familyName, string typeName)
        {
            // 1. Sanitize Inputs (Handle "Family : Type" format)
            if (!string.IsNullOrEmpty(familyName) && familyName.Contains(" : "))
            {
                var parts = familyName.Split(new[] { " : " }, StringSplitOptions.None);
                familyName = parts[0].Trim();
                if (string.IsNullOrEmpty(typeName) || typeName.Contains(" : "))
                {
                    typeName = parts[1].Trim();
                }
            }

            // NEW: Also sanitize typeName if it contains " : "
            if (!string.IsNullOrEmpty(typeName) && typeName.Contains(" : "))
            {
                var parts = typeName.Split(new[] { " : " }, StringSplitOptions.None);
                // Type name is the part after " : "
                typeName = parts[1].Trim();
            }

            // 2. Search
            var collector = new FilteredElementCollector(doc).OfClass(typeof(FamilySymbol));
            foreach (FamilySymbol symbol in collector)
            {
                string fName = symbol.FamilyName ?? "";
                string sName = symbol.Name ?? "";
                // Case-insensitive fuzzy match
                if (fName.IndexOf(familyName, StringComparison.OrdinalIgnoreCase) >= 0 &&
                    sName.IndexOf(typeName, StringComparison.OrdinalIgnoreCase) >= 0)
                {
                    return symbol;
                }
            }
            return null;
        }

        // ---- ROUTE: List Families ----
        public static string ListFamilies(Document doc)
        {
            try
            {
                var collector = new FilteredElementCollector(doc).OfClass(typeof(FamilySymbol));
                var families = new Dictionary<string, List<string>>();

                foreach (FamilySymbol symbol in collector)
                {
                    string famName = symbol.FamilyName;
                    string typeName = symbol.Name;

                    if (!families.ContainsKey(famName))
                    {
                        families[famName] = new List<string>();
                    }
                    families[famName].Add(typeName);
                }

                return JsonConvert.SerializeObject(families);
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- ROUTE: Place Freestanding (Furniture, etc.) ----
        public static string PlaceFamily(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string famName = data["family_name"]?.ToString();
                string typeName = data["type_name"]?.ToString();
                JArray ptArr = (JArray)data["point"];
                string levelName = data["level_name"]?.ToString();

                if (string.IsNullOrEmpty(famName) || string.IsNullOrEmpty(typeName) || ptArr == null || string.IsNullOrEmpty(levelName))
                    return JsonConvert.SerializeObject(new { error = "Missing fields" });

                // Find Components
                FamilySymbol symbol = FindFamilySymbol(doc, famName, typeName);
                if (symbol == null) return JsonConvert.SerializeObject(new { error = "Family not found" });

                Level level = Utils.GetLevelByName(doc, levelName);
                if (level == null) return JsonConvert.SerializeObject(new { error = "Level not found" });

                using (Transaction t = new Transaction(doc, "Place Family C#"))
                {
                    t.Start();

                    if (!symbol.IsActive) symbol.Activate();
                    doc.Regenerate();

                    XYZ location = new XYZ((double)ptArr[0], (double)ptArr[1], (double)ptArr[2]);

                    FamilyInstance instance = doc.Create.NewFamilyInstance(location, symbol, level, StructuralType.NonStructural);

                    t.Commit();

                    return JsonConvert.SerializeObject(new
                    {
                        status = "success",
                        id = Utils.GetSafeId(instance),
                        name = Utils.GetSafeName(instance)
                    });
                }
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- ROUTE: Place Hosted (Doors/Windows) - Shared Logic ----
        public static string PlaceHosted(Document doc, string jsonPayload, string categoryName)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string hostIdStr = data["host_id"]?.ToString();
                JArray ptArr = (JArray)data["point"];
                string famName = data["family_name"]?.ToString();
                string typeName = data["type_name"]?.ToString();

                if (string.IsNullOrEmpty(hostIdStr) || ptArr == null || string.IsNullOrEmpty(famName) || string.IsNullOrEmpty(typeName))
                    return JsonConvert.SerializeObject(new { error = "Missing parameters" });

                // 1. Find Host
                ElementId hostId;
#if R2024_OR_GREATER
                    if (!long.TryParse(hostIdStr, out long idLong)) return JsonConvert.SerializeObject(new { error = "Invalid Host ID" });
                    hostId = new ElementId(idLong);
#else
                if (!int.TryParse(hostIdStr, out int idInt)) return JsonConvert.SerializeObject(new { error = "Invalid Host ID" });
                hostId = new ElementId(idInt);
#endif

                Element hostElem = doc.GetElement(hostId);
                if (hostElem == null) return JsonConvert.SerializeObject(new { error = "Host element not found" });

                // 2. Find Symbol
                FamilySymbol symbol = FindFamilySymbol(doc, famName, typeName);
                if (symbol == null) return JsonConvert.SerializeObject(new { error = $"Family '{famName}' not found" });

                // 3. Get Host Level (Prevents Circular Chain Reference)
                Level hostLevel = doc.GetElement(hostElem.LevelId) as Level;
                if (hostLevel == null) return JsonConvert.SerializeObject(new { error = "Could not determine Level of Host Wall" });

                using (Transaction t = new Transaction(doc, $"Place {categoryName} C#"))
                {
                    t.Start();

                    if (!symbol.IsActive) symbol.Activate();
                    doc.Regenerate(); // Crucial for hosted elements

                    double x = (double)ptArr[0];
                    double y = (double)ptArr[1];
                    double z = (double)ptArr[2];

                    // FIX: Window Default Height (800mm ~= 2.625 ft)
                    if (categoryName == "Window" && Math.Abs(z) < 0.01)
                    {
                        z = 2.625; // 800mm
                    }

                    XYZ location = new XYZ(x, y, z);

                    // Create instance using the specific overload to avoid circular errors
                    FamilyInstance instance = doc.Create.NewFamilyInstance(
                        location,
                        symbol,
                        hostElem,
                        hostLevel,
                        StructuralType.NonStructural
                    );

                    // Verify Host
                    string msg = "Placed successfully";
                    if (instance.Host != null && instance.Host.Id != hostElem.Id)
                    {
                        msg = $"WARNING: Placed on Wall ID {instance.Host.Id} instead of requested {hostIdStr}";
                    }

                    t.Commit();

                    return JsonConvert.SerializeObject(new
                    {
                        status = "success",
                        id = Utils.GetSafeId(instance),
                        name = Utils.GetSafeName(instance),
                        message = msg
                    });
                }
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- ROUTE: Batch Hosted Placement ----
        public static string PlaceHostedBatch(Document doc, string jsonPayload)
        {
            try
            {
                JArray items = JArray.Parse(jsonPayload);
                var results = new List<object>();

                using (Transaction t = new Transaction(doc, "Batch Place Hosted C#"))
                {
                    t.Start();
                    doc.Regenerate();

                    int index = 0;
                    foreach (JToken item in items)
                    {
                        try
                        {
                            string hostIdStr = item["host_id"]?.ToString();
                            JArray ptArr = (JArray)item["point"];
                            string famName = item["family_name"]?.ToString();
                            string typeName = item["type_name"]?.ToString();

                            // 1. Resolve Host ID
                            ElementId hostId;
#if R2024_OR_GREATER
                                long.TryParse(hostIdStr, out long idLong); hostId = new ElementId(idLong);
#else
                            int.TryParse(hostIdStr, out int idInt); hostId = new ElementId(idInt);
#endif

                            Element hostElem = doc.GetElement(hostId);
                            if (hostElem == null) { results.Add(new { index = index++, status = "error", msg = "Host not found" }); continue; }

                            // 2. Resolve Symbol
                            FamilySymbol symbol = FindFamilySymbol(doc, famName, typeName);
                            if (symbol == null) { results.Add(new { index = index++, status = "error", msg = "Family not found" }); continue; }

                            if (!symbol.IsActive) symbol.Activate();

                            // 3. Resolve Level
                            Level hostLevel = doc.GetElement(hostElem.LevelId) as Level;

                            // 4. Place
                            XYZ location = new XYZ((double)ptArr[0], (double)ptArr[1], (double)ptArr[2]);
                            FamilyInstance inst = doc.Create.NewFamilyInstance(location, symbol, hostElem, hostLevel, StructuralType.NonStructural);

                            results.Add(new { index = index++, status = "success", id = Utils.GetSafeId(inst) });
                        }
                        catch (Exception itemEx)
                        {
                            results.Add(new { index = index++, status = "error", msg = itemEx.Message });
                        }
                    }
                    t.Commit();
                }
                return JsonConvert.SerializeObject(new { status = "batch_complete", results = results });
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }
    }
}