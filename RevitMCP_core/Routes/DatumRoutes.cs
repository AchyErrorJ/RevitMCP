using System;
using System.Collections.Generic;
using Autodesk.Revit.DB;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using View = Autodesk.Revit.DB.View;

namespace RevitMCP.Routes
{
    public static class DatumRoute
    {
        // ---- ROUTE: Create Grids Batch ----
        public static string CreateGridsBatch(Document doc, string jsonPayload)
        {
            try
            {
                JToken token = JToken.Parse(jsonPayload);
                JArray items = token is JArray ? (JArray)token : new JArray(token);
                var results = new List<object>();

                using (Transaction t = new Transaction(doc, "Create Grids C#"))
                {
                    t.Start();
                    int index = 0;
                    foreach (JToken item in items)
                    {
                        try
                        {
                            JArray start = (JArray)item["start_point"];
                            JArray end = (JArray)item["end_point"];
                            string name = item["name"]?.ToString();

                            if (start == null || end == null)
                            {
                                results.Add(new { index = index++, status = "error", msg = "Start/End points required" });
                                continue;
                            }

                            // Flatten Z to 0 for standard grids
                            XYZ p1 = new XYZ((double)start[0], (double)start[1], 0);
                            XYZ p2 = new XYZ((double)end[0], (double)end[1], 0);
                            Line line = Line.CreateBound(p1, p2);

                            Grid grid = Grid.Create(doc, line);

                            if (!string.IsNullOrEmpty(name))
                            {
                                try { grid.Name = name; } catch { /* Name might be duplicate, ignore */ }
                            }

                            results.Add(new { index = index++, status = "success", id = Utils.GetSafeId(grid), name = grid.Name });
                        }
                        catch (Exception itemEx)
                        {
                            results.Add(new { index = index++, status = "error", msg = itemEx.Message });
                        }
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

        // ---- ROUTE: Create Reference Plane ----
        public static string CreateReferencePlane(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                JArray start = (JArray)data["start_point"];
                JArray end = (JArray)data["end_point"];
                string name = data["name"]?.ToString();
                string viewIdStr = data["view_id"]?.ToString();

                if (start == null || end == null)
                    return JsonConvert.SerializeObject(new { error = "Start/End points required" });

                // Get View
                View targetView = doc.ActiveView;
                if (!string.IsNullOrEmpty(viewIdStr))
                {
                    ElementId vid;
#if R2024_OR_GREATER
                        if (long.TryParse(viewIdStr, out long vidLong)) vid = new ElementId(vidLong);
                        else vid = ElementId.InvalidElementId;
#else
                    if (int.TryParse(viewIdStr, out int vidInt)) vid = new ElementId(vidInt);
                    else vid = ElementId.InvalidElementId;
#endif

                    Element v = doc.GetElement(vid);
                    if (v is View view) targetView = view;
                }

                using (Transaction t = new Transaction(doc, "Create Ref Plane C#"))
                {
                    t.Start();

                    XYZ p1 = new XYZ((double)start[0], (double)start[1], (double)start[2]);
                    XYZ p2 = new XYZ((double)end[0], (double)end[1], (double)end[2]);

                    // For a plan view, the cut vector is usually Z-axis (0,0,1)
                    XYZ cutVec = XYZ.BasisZ;

                    // NewReferencePlane(bubbleEnd, freeEnd, cutVec, View)
                    ReferencePlane refPlane = doc.Create.NewReferencePlane(p1, p2, cutVec, targetView);

                    if (!string.IsNullOrEmpty(name)) refPlane.Name = name;

                    string id = Utils.GetSafeId(refPlane);
                    string finalName = refPlane.Name;

                    t.Commit();

                    return JsonConvert.SerializeObject(new { status = "success", ref_plane = new { id, name = finalName } });
                }
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }
    }
}