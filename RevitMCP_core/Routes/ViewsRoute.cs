using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

// CRITICAL FIX: Resolve ambiguity between Revit View and Windows Forms View
using View = Autodesk.Revit.DB.View;

namespace RevitMCP.Routes
{
    public static class ViewsRoute
    {
        // ---- ROUTE: List Views ----
        public static string ListViews(Document doc)
        {
            try
            {
                // Collect all Views
                var collector = new FilteredElementCollector(doc).OfClass(typeof(View));
                var viewsData = new List<object>();

                // Define types we care about
                var relevantTypes = new HashSet<ViewType>
                {
                    ViewType.FloorPlan,
                    ViewType.CeilingPlan,
                    ViewType.ThreeD,
                    ViewType.Section,
                    ViewType.Elevation,
                    ViewType.EngineeringPlan,
                    ViewType.Schedule // <--- NEW: Include Schedules in the list
                };

                foreach (View v in collector)
                {
                    if (v.IsTemplate) continue;
                    if (relevantTypes.Contains(v.ViewType))
                    {
                        viewsData.Add(new
                        {
                            name = Utils.GetSafeName(v),
                            id = Utils.GetSafeId(v),
                            type = v.ViewType.ToString(),
                            is_sheet = false
                        });
                    }
                }

                var sortedData = viewsData.OrderBy(x => ((dynamic)x).name).ToList();
                return JsonConvert.SerializeObject(sortedData);
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- ROUTE: Create Floor Plan ----
        public static string CreateFloorPlan(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string levelName = data["level_name"]?.ToString();
                string viewName = data["view_name"]?.ToString();

                if (string.IsNullOrEmpty(levelName))
                    return JsonConvert.SerializeObject(new { error = "level_name is required" });

                Level level = Utils.GetLevelByName(doc, levelName);
                if (level == null)
                    return JsonConvert.SerializeObject(new { error = $"Level '{levelName}' not found" });

                ViewFamilyType vft = Utils.GetViewFamilyType(doc, ViewFamily.FloorPlan);
                if (vft == null)
                    return JsonConvert.SerializeObject(new { error = "No Floor Plan View Family found" });

                using (Transaction t = new Transaction(doc, "Create Floor Plan C#"))
                {
                    t.Start();
                    ViewPlan view = ViewPlan.Create(doc, vft.Id, level.Id);

                    if (!string.IsNullOrEmpty(viewName))
                    {
                        try { view.Name = viewName; }
                        catch { view.Name = $"{viewName} - {Utils.GetSafeId(view)}"; }
                    }

                    string id = Utils.GetSafeId(view);
                    string finalName = view.Name;
                    t.Commit();

                    return JsonConvert.SerializeObject(new { status = "success", view = new { id = id, name = finalName } });
                }
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- ROUTE: Create RCP ----
        public static string CreateRCP(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string levelName = data["level_name"]?.ToString();
                string viewName = data["view_name"]?.ToString();

                if (string.IsNullOrEmpty(levelName))
                    return JsonConvert.SerializeObject(new { error = "level_name is required" });

                Level level = Utils.GetLevelByName(doc, levelName);
                if (level == null)
                    return JsonConvert.SerializeObject(new { error = "Level not found" });

                ViewFamilyType vft = Utils.GetViewFamilyType(doc, ViewFamily.CeilingPlan);
                if (vft == null)
                    return JsonConvert.SerializeObject(new { error = "No Ceiling Plan Type found" });

                using (Transaction t = new Transaction(doc, "Create RCP C#"))
                {
                    t.Start();
                    ViewPlan view = ViewPlan.Create(doc, vft.Id, level.Id);

                    if (!string.IsNullOrEmpty(viewName))
                    {
                        try { view.Name = viewName; }
                        catch { view.Name = $"{viewName} - {Utils.GetSafeId(view)}"; }
                    }

                    string id = Utils.GetSafeId(view);
                    string finalName = view.Name;
                    t.Commit();

                    return JsonConvert.SerializeObject(new { status = "success", view = new { id = id, name = finalName } });
                }
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- ROUTE: Create Section ----
        public static string CreateSection(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                JArray startArr = (JArray)data["start_point"];
                JArray endArr = (JArray)data["end_point"];
                double height = data["height"] != null ? (double)data["height"] : 10.0;
                string viewName = data["view_name"]?.ToString();

                if (startArr == null || endArr == null)
                    return JsonConvert.SerializeObject(new { error = "points required" });

                ViewFamilyType vft = Utils.GetViewFamilyType(doc, ViewFamily.Section);
                if (vft == null) return JsonConvert.SerializeObject(new { error = "No Section View Family found" });

                using (Transaction t = new Transaction(doc, "Create Section C#"))
                {
                    t.Start();

                    // Force Z to 0 to ensure horizontal cut line
                    XYZ p1 = new XYZ((double)startArr[0], (double)startArr[1], 0.0);
                    XYZ p2 = new XYZ((double)endArr[0], (double)endArr[1], 0.0);

                    XYZ diff = p2 - p1;
                    if (diff.GetLength() < 0.001) throw new Exception("Points too close");

                    XYZ midpoint = p1 + (diff * 0.5);

                    Transform transform = Transform.Identity;
                    transform.Origin = midpoint;
                    transform.BasisX = diff.Normalize();
                    transform.BasisY = XYZ.BasisZ;
                    transform.BasisZ = transform.BasisX.CrossProduct(transform.BasisY);

                    BoundingBoxXYZ sectionBox = new BoundingBoxXYZ();
                    sectionBox.Transform = transform;

                    double w = diff.GetLength() / 2.0;
                    double h = height / 2.0;

                    sectionBox.Min = new XYZ(-w, -h, -5.0);
                    sectionBox.Max = new XYZ(w, h, 0.0);

                    ViewSection view = ViewSection.CreateSection(doc, vft.Id, sectionBox);

                    if (!string.IsNullOrEmpty(viewName))
                    {
                        try { view.Name = viewName; }
                        catch { view.Name = $"{viewName} - {Utils.GetSafeId(view)}"; }
                    }

                    string id = Utils.GetSafeId(view);
                    string finalName = view.Name;
                    t.Commit();

                    return JsonConvert.SerializeObject(new { status = "success", view = new { id = id, name = finalName } });
                }
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message, traceback = ex.StackTrace });
            }
        }

        // ---- ROUTE: Create Elevation ----
        public static string CreateElevation(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                JArray ptArr = (JArray)data["point"];
                string viewName = data["view_name"]?.ToString();

                if (ptArr == null)
                    return JsonConvert.SerializeObject(new { error = "point required" });

                ViewType avt = doc.ActiveView.ViewType;
                if (avt != ViewType.FloorPlan && avt != ViewType.EngineeringPlan && avt != ViewType.CeilingPlan)
                {
                    return JsonConvert.SerializeObject(new { error = "Active view must be a Plan View" });
                }

                ViewFamilyType vft = Utils.GetViewFamilyType(doc, ViewFamily.Elevation);
                if (vft == null) return JsonConvert.SerializeObject(new { error = "No Elevation View Family found" });

                using (Transaction t = new Transaction(doc, "Create Elevation C#"))
                {
                    t.Start();

                    XYZ xyz = new XYZ((double)ptArr[0], (double)ptArr[1], (double)ptArr[2]);
                    ElevationMarker marker = ElevationMarker.CreateElevationMarker(doc, vft.Id, xyz, 100);
                    View view = marker.CreateElevation(doc, doc.ActiveView.Id, 0);

                    if (!string.IsNullOrEmpty(viewName))
                    {
                        try { view.Name = viewName; }
                        catch { view.Name = $"{viewName} - {Utils.GetSafeId(view)}"; }
                    }

                    string id = Utils.GetSafeId(view);
                    string finalName = view.Name;
                    t.Commit();

                    return JsonConvert.SerializeObject(new { status = "success", view = new { id = id, name = finalName } });
                }
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        public static string RegenerateView(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string viewIdStr = data["view_id"]?.ToString();

                View targetView = doc.ActiveView;
                if (!string.IsNullOrEmpty(viewIdStr))
                {
                    ElementId viewId = ElementId.InvalidElementId;
#if R2024_OR_GREATER
            if (long.TryParse(viewIdStr, out long vid)) viewId = new ElementId(vid);
#else
                    if (int.TryParse(viewIdStr, out int vid)) viewId = new ElementId(vid);
#endif

                    Element v = doc.GetElement(viewId);
                    if (v is View view) targetView = view;
                }

                using (Transaction t = new Transaction(doc, "Regenerate View"))
                {
                    t.Start();
                    doc.Regenerate();
                    t.Commit();
                }

                return JsonConvert.SerializeObject(new { status = "success", view_regenerated = targetView.Name });
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

    }
}