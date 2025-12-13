using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Autodesk.Revit.DB.Architecture;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace RevitMCP.Routes
{
    public static class ModelLinesRoute
    {
        
        public static string CreateSeparationLines(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                JArray points = (JArray)data["points"]; // [[p1, p2], [p3, p4]]
                string levelName = data["level_name"]?.ToString();

                Level level = Utils.GetLevelByName(doc, levelName);
                if (level == null)
                    return JsonConvert.SerializeObject(new { error = $"Level '{levelName}' not found" });

                // CRITICAL: Find a floor plan view for this level
                ViewPlan planView = new FilteredElementCollector(doc)
                    .OfClass(typeof(ViewPlan))
                    .Cast<ViewPlan>()
                    .FirstOrDefault(v =>
                        v.GenLevel != null &&
                        v.GenLevel.Id == level.Id &&
                        v.ViewType == ViewType.FloorPlan &&
                        !v.IsTemplate);

                if (planView == null)
                    return JsonConvert.SerializeObject(new { error = $"No floor plan view found for level '{levelName}'. Create a floor plan first." });

                using (Transaction t = new Transaction(doc, "Room Separation Lines"))
                {
                    t.Start();

                    // Create a sketch plane on the level
                    SketchPlane sketchPlane = SketchPlane.Create(doc, level.Id);
                    CurveArray curveArray = new CurveArray();

                    foreach (JToken segment in points)
                    {
                        JArray p1Arr = (JArray)segment[0];
                        JArray p2Arr = (JArray)segment[1];

                        // Points should be in feet, Z should match level elevation or be 0
                        double z = level.Elevation;
                        XYZ p1 = new XYZ((double)p1Arr[0], (double)p1Arr[1], z);
                        XYZ p2 = new XYZ((double)p2Arr[0], (double)p2Arr[1], z);

                        // Validate line length
                        if (p1.DistanceTo(p2) < 0.01)
                        {
                            t.RollBack();
                            return JsonConvert.SerializeObject(new { error = "Line segment too short (points are the same)" });
                        }

                        curveArray.Append(Line.CreateBound(p1, p2));
                    }

                    // Use the found plan view, NOT ActiveView
                    ModelCurveArray created = doc.Create.NewRoomBoundaryLines(sketchPlane, curveArray, planView);

                    List<string> ids = new List<string>();
                    foreach (ModelCurve c in created)
                    {
                        ids.Add(Utils.GetSafeId(c));
                    }

                    t.Commit();
                    return JsonConvert.SerializeObject(new { status = "success", count = ids.Count, ids });
                }
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message, stack = ex.StackTrace });
            }
        }

      

    }
}