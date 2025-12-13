using System;
using System.Collections.Generic;
using Autodesk.Revit.DB;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace RevitMCP.Routes
{
    public static class LevelCreationRoute
    {
        // ---- INTERNAL LOGIC: Create Single Level ----
        private static object CreateLevelLogic(Document doc, JToken data)
        {
            try
            {
                double? elevation = (double?)data["elevation"];
                string name = data["name"]?.ToString();

                if (elevation == null)
                    return new { status = "error", msg = "Elevation required" };

                double targetElev = elevation.Value;
                Level newLevel = null;

                // Try Modern API (Revit 2022+)
                // Level.Create(Document, double elevation)
                try { newLevel = Level.Create(doc, targetElev); } catch { }

                // Fallback logic is rarely needed in C# if referencing specific API version,
                // but good for robustness if using dynamic binding.

                if (newLevel == null)
                    return new { status = "error", msg = "Failed to create level" };

                // 1. Force set Elevation (Double check)
                try
                {
                    newLevel.Elevation = targetElev;
                }
                catch
                {
                    // If Elevation property is read-only (constrained), try Parameter
                    Parameter elevParam = newLevel.get_Parameter(BuiltInParameter.LEVEL_ELEV);
                    if (elevParam != null && !elevParam.IsReadOnly)
                    {
                        elevParam.Set(targetElev);
                    }
                }

                // 2. Set Name
                if (!string.IsNullOrEmpty(name))
                {
                    try
                    {
                        newLevel.Name = name;
                    }
                    catch
                    {
                        // Name might be taken, append ID to make unique
                        newLevel.Name = $"{name} {Utils.GetSafeId(newLevel)}";
                    }
                }

                return new
                {
                    status = "success",
                    id = Utils.GetSafeId(newLevel),
                    name = newLevel.Name,
                    elevation = newLevel.Elevation,
                    unit = "feet"
                };
            }
            catch (Exception ex)
            {
                return new { status = "error", msg = ex.Message };
            }
        }

        // ---- ROUTE: Create Level (Single) ----
        public static string CreateLevel(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                object result = null;

                using (Transaction t = new Transaction(doc, "Create Level C#"))
                {
                    t.Start();
                    result = CreateLevelLogic(doc, data);
                    t.Commit();
                }
                return JsonConvert.SerializeObject(result);
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- ROUTE: Batch Create Levels ----
        public static string CreateLevelsBatch(Document doc, string jsonPayload)
        {
            try
            {
                // Handle list input
                JToken token = JToken.Parse(jsonPayload);
                JArray items = token is JArray ? (JArray)token : new JArray(token);

                var results = new List<object>();

                using (Transaction t = new Transaction(doc, "Batch Levels C#"))
                {
                    t.Start();
                    int index = 0;
                    foreach (JToken item in items)
                    {
                        var res = CreateLevelLogic(doc, item);
                        results.Add(new { index = index++, result = res });
                    }
                    t.Commit();
                }
                return JsonConvert.SerializeObject(new { status = "batch_complete", results });
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }
    }
}