using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Newtonsoft.Json.Linq;

namespace RevitMCP.Routes
{
    public static class FloorsRoute
    {
        public static string ListFloorTypes(Document doc)
        {
            try
            {
                var floorTypes = Utils.GetTypesByCategory(doc, BuiltInCategory.OST_Floors);
                var data = new List<object>();

                foreach (Element ft in floorTypes)
                {
                    data.Add(new { name = Utils.GetSafeName(ft), id = Utils.GetSafeId(ft) });
                }

                // Compressed
                return Utils.Serialize(data.OrderBy(x => ((dynamic)x).name).ToList());
            }
            catch (Exception ex) { return Utils.Serialize(new { error = ex.Message }); }
        }

        public static string CreateFloor(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                JArray pointsArr = (JArray)data["points"];
                string levelName = data["level_name"]?.ToString();
                string floorTypeName = data["floor_type"]?.ToString();

                if (pointsArr == null || pointsArr.Count < 3)
                    return Utils.Serialize(new { error = "At least 3 points required" });

                Level level = Utils.GetLevelByName(doc, levelName);
                if (level == null) return Utils.Serialize(new { error = "Level not found" });

                // Type Selection (Simplified for brevity - logic is same as before)
                ElementId floorTypeId = ElementId.InvalidElementId;
                var allTypes = Utils.GetTypesByCategory(doc, BuiltInCategory.OST_Floors);
                if (!string.IsNullOrEmpty(floorTypeName))
                    floorTypeId = allTypes.FirstOrDefault(e => Utils.GetSafeName(e).Equals(floorTypeName, StringComparison.OrdinalIgnoreCase))?.Id ?? ElementId.InvalidElementId;

                if (floorTypeId == ElementId.InvalidElementId)
                    floorTypeId = allTypes.FirstOrDefault()?.Id ?? ElementId.InvalidElementId;

                if (floorTypeId == ElementId.InvalidElementId)
                    return Utils.Serialize(new { error = "No Floor Types found" });

                using (Transaction t = new Transaction(doc, "Create Floor C#"))
                {
                    t.Start();
                    List<XYZ> uniquePoints = new List<XYZ>();
                    foreach (JToken ptToken in pointsArr)
                    {
                        JArray p = (JArray)ptToken;
                        // Input rounding happened in Python tool, but we enforce double cast here
                        double x = (double)p[0];
                        double y = (double)p[1];
                        double z = (p.Count > 2) ? (double)p[2] : 0.0;

                        XYZ newPt = new XYZ(x, y, z);
                        if (uniquePoints.Count > 0 && uniquePoints.Last().IsAlmostEqualTo(newPt, 0.001)) continue;
                        uniquePoints.Add(newPt);
                    }

                    if (uniquePoints.Count > 1 && uniquePoints.First().IsAlmostEqualTo(uniquePoints.Last(), 0.001))
                        uniquePoints.RemoveAt(uniquePoints.Count - 1);

                    if (uniquePoints.Count < 3) return Utils.Serialize(new { error = "Invalid geometry" });

                    CurveLoop profileLoop = new CurveLoop();
                    for (int i = 0; i < uniquePoints.Count; i++)
                    {
                        profileLoop.Append(Line.CreateBound(uniquePoints[i], uniquePoints[(i + 1) % uniquePoints.Count]));
                    }

                    Floor floor = Floor.Create(doc, new List<CurveLoop> { profileLoop }, floorTypeId, level.Id);
                    t.Commit();

                    // Compressed Response
                    return Utils.Serialize(new
                    {
                        status = "success",
                        id = Utils.GetSafeId(floor),
                        name = floor.Name
                    });
                }
            }
            catch (Exception ex) { return Utils.Serialize(new { error = ex.Message, traceback = ex.StackTrace }); }
        }
    }
}