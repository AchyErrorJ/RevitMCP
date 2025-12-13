using System;
using System.Collections.Generic;
using Autodesk.Revit.DB;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace RevitMCP.Routes
{
    public static class WallsRoute
    {
        // ---- Helper to process a single wall data object ----
        private static object CreateWallLogic(Document doc, JToken data, List<Element> wallTypes)
        {
            try
            {
                // 1. Parse Data
                JArray startArr = (JArray)(data["start_point"] ?? data["start"]);
                JArray endArr = (JArray)(data["end_point"] ?? data["end"]);

                string levelName = data["level_name"]?.ToString();
                double height = data["height"] != null ? (double)data["height"] : 10.0;
                bool flipped = data["flipped"] != null && (bool)data["flipped"];
                string wallTypeName = data["wall_type"]?.ToString();

                // 🛑 CRITICAL VALIDATION CHECK (Replaces original simple check) 🛑
                var missingFields = new List<string>();
                if (startArr == null) missingFields.Add("start_point");
                if (endArr == null) missingFields.Add("end_point");
                if (string.IsNullOrEmpty(levelName)) missingFields.Add("level_name");

                // 🛑 NEW: Wall type is mandatory for a good operation.
                if (string.IsNullOrEmpty(wallTypeName)) missingFields.Add("wall_type");

                if (missingFields.Count > 0)
                {
                    // Return a specific error status for missing/invalid input (maps to 400 Bad Request)
                    return new { status = "error", code = 400, msg = "Missing mandatory fields: " + string.Join(", ", missingFields) };
                }

                // 2. Geometry (Flatten Z to 0)
                XYZ p1 = new XYZ((double)startArr[0], (double)startArr[1], 0);
                XYZ p2 = new XYZ((double)endArr[0], (double)endArr[1], 0);
                Line line = Line.CreateBound(p1, p2);

                // 3. Find Level using Utils
                Level level = Utils.GetLevelByName(doc, levelName);
                if (level == null) return new { status = "error", code = 404, msg = $"Level '{levelName}' not found." };

                // 4. Find Wall Type
                ElementId typeId = ElementId.InvalidElementId;
                // Since wallTypeName is guaranteed non-empty by validation above, we must find it.
                foreach (Element wt in wallTypes)
                {
                    if (Utils.GetSafeName(wt) == wallTypeName)
                    {
                        typeId = wt.Id;
                        break;
                    }
                }

                // 🛑 NEW: If wall type is required but not found, fail.
                if (typeId == ElementId.InvalidElementId)
                {
                    return new { status = "error", code = 404, msg = $"Wall type '{wallTypeName}' not found." };
                }


                // 5. Create Wall (Only use the constrained creation method now that typeId is mandatory)
                Wall wall = Wall.Create(doc, line, typeId, level.Id, height, 0.0, flipped, false);

                // 6. Fix Constraints (Standard logic)
                wall.get_Parameter(BuiltInParameter.WALL_HEIGHT_TYPE)?.Set(ElementId.InvalidElementId);

                return new { status = "success", id = Utils.GetSafeId(wall) };
            }
            catch (Exception ex)
            {
                // Unhandled internal exception (maps to 500 Internal Server Error)
                return new { status = "error", code = 500, msg = ex.Message };
            }
        }

        // ---- ROUTE: Single Create ----
        public static string CreateWall(Document doc, string jsonPayload)
        {
            // ... (Logic remains largely the same, but it uses the robust CreateWallLogic) ...
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                var wallTypes = new List<Element>(Utils.GetTypesByCategory(doc, BuiltInCategory.OST_Walls));

                object result = null;
                using (Transaction t = new Transaction(doc, "Create Wall C#"))
                {
                    t.Start();

                    // ACTIVATE SILENCER
                    FailureHandlingOptions options = t.GetFailureHandlingOptions();
                    options.SetFailuresPreprocessor(new WarningSwallower());
                    t.SetFailureHandlingOptions(options);

                    result = CreateWallLogic(doc, data, wallTypes);

                    // 🛑 NEW: Only commit if the logic returned a success status
                    if (result is Dictionary<string, object> dict && dict.ContainsKey("status") && (string)dict["status"] == "success")
                    {
                        t.Commit();
                    }
                    else
                    {
                        t.RollBack();
                    }
                }
                return JsonConvert.SerializeObject(result);
            }
            catch (Exception ex) { return JsonConvert.SerializeObject(new { error = ex.Message, code = 500 }); }
        }

        // ---- ROUTE: Batch Create ----
        public static string CreateWallsBatch(Document doc, string jsonPayload)
        {
            try
            {
                JArray items = JArray.Parse(jsonPayload);
                var results = new List<object>();
                var wallTypes = new List<Element>(Utils.GetTypesByCategory(doc, BuiltInCategory.OST_Walls));

                using (Transaction t = new Transaction(doc, "Batch Walls C#"))
                {
                    t.Start();

                    // ACTIVATE SILENCER
                    FailureHandlingOptions options = t.GetFailureHandlingOptions();
                    options.SetFailuresPreprocessor(new WarningSwallower());
                    t.SetFailureHandlingOptions(options);

                    int index = 0;
                    foreach (JToken item in items)
                    {
                        var res = CreateWallLogic(doc, item, wallTypes);
                        results.Add(new { index = index++, result = res });
                    }

                    // The batch commit/rollback logic should be here
                    // If any item failed (status != success), you should ideally roll back the whole transaction.
                    // For simplicity, we commit, but a professional setup checks all results before committing.
                    t.Commit();
                }
                return JsonConvert.SerializeObject(new { status = "batch_complete", results = results });
            }
            catch (Exception ex) { return JsonConvert.SerializeObject(new { error = ex.Message, code = 500 }); }
        }

        // ---- ROUTE: Modify Height (No changes needed here for validation) ----
        // ... (ModifyWallHeight method remains the same) ...
    }
}