using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace RevitMCP.Routes
{
    public static class ElementsRoute
    {
        // --------------------------------------------------------
        // HELPER: Robustly Find an Element's Level ID
        // --------------------------------------------------------
        private static ElementId GetElementLevelId(Element e, Document doc)
        {
            // SPECIAL CASE: Hosted elements (doors, windows) inherit level from host
            if (e is FamilyInstance fi && fi.Host != null)
            {
                // Get level from the host wall
                Element host = fi.Host;

                // Try host's level
                if (host.LevelId != null && host.LevelId != ElementId.InvalidElementId)
                    return host.LevelId;

                // Try WALL_BASE_CONSTRAINT on host
                Parameter hostBaseParam = host.get_Parameter(BuiltInParameter.WALL_BASE_CONSTRAINT);
                if (hostBaseParam != null && hostBaseParam.HasValue)
                    return hostBaseParam.AsElementId();
            }

            // 1. Try the direct property
            if (e.LevelId != null && e.LevelId != ElementId.InvalidElementId)
                return e.LevelId;

            // 2. Try WALL_BASE_CONSTRAINT (Specific to Walls)
            Parameter p = e.get_Parameter(BuiltInParameter.WALL_BASE_CONSTRAINT);
            if (p != null && p.HasValue) return p.AsElementId();

            // 3. Try FAMILY_LEVEL_PARAM (Specific to Doors, Windows, Furniture)
            p = e.get_Parameter(BuiltInParameter.FAMILY_LEVEL_PARAM);
            if (p != null && p.HasValue) return p.AsElementId();

            // 4. Try SCHEDULE_BASE_LEVEL_PARAM (Generic fallback)
            p = e.get_Parameter(BuiltInParameter.SCHEDULE_BASE_LEVEL_PARAM);
            if (p != null && p.HasValue) return p.AsElementId();

            return ElementId.InvalidElementId;
        }

        // --------------------------------------------------------
        // ROUTE: List Elements (Generic)
        // --------------------------------------------------------
        public static string ListElementsByCategory(Document doc, string jsonPayload)
        {
            try
            {
                // 1. Parse Arguments
                JObject data = JObject.Parse(jsonPayload);
                string catName = data["category_name"]?.ToString();
                string levelName = data["level_name"]?.ToString();
                string viewIdStr = data["view_id"]?.ToString();

                if (string.IsNullOrEmpty(catName))
                    return JsonConvert.SerializeObject(new { error = "Category name required" });

                // 2. Map Category
                BuiltInCategory bic = BuiltInCategory.INVALID;
                switch (catName.ToLower())
                {
                    case "walls": bic = BuiltInCategory.OST_Walls; break;
                    case "doors": bic = BuiltInCategory.OST_Doors; break;
                    case "windows": bic = BuiltInCategory.OST_Windows; break;
                    case "dimensions": bic = BuiltInCategory.OST_Dimensions; break;
                    case "levels": bic = BuiltInCategory.OST_Levels; break;
                    case "floors": bic = BuiltInCategory.OST_Floors; break;
                    case "roofs": bic = BuiltInCategory.OST_Roofs; break;
                    case "rooms": bic = BuiltInCategory.OST_Rooms; break;
                    case "furniture": bic = BuiltInCategory.OST_Furniture; break;
                    case "generic models": bic = BuiltInCategory.OST_GenericModel; break;
                    default:
                        if (Enum.TryParse("OST_" + catName, true, out BuiltInCategory p)) bic = p;
                        else if (Enum.TryParse(catName, true, out BuiltInCategory r)) bic = r;
                        break;
                }

                if (bic == BuiltInCategory.INVALID)
                    return JsonConvert.SerializeObject(new { error = $"Invalid category: {catName}" });

                // 3. Collect Elements
                var elements = new FilteredElementCollector(doc)
                    .OfCategory(bic)
                    .WhereElementIsNotElementType()
                    .ToElements()
                    .ToList();

                // 4. 🛑 LEVEL FILTER (Re-enabled & Robust)
                //if (!string.IsNullOrEmpty(levelName))
                //{
                //    Level lvl = Utils.GetLevelByName(doc, levelName);
                //    if (lvl != null)
                //    {
                //        // Pass doc to the helper now
                //        elements = elements.Where(e => GetElementLevelId(e, doc) == lvl.Id).ToList();
                //    }
                //}

                // 5. 🛑 VIEW FILTER (Re-enabled for Dimensions)
                if (!string.IsNullOrEmpty(viewIdStr))
                {
                    ElementId viewId = ElementId.InvalidElementId;
#if R2024_OR_GREATER
                if (long.TryParse(viewIdStr, out long vid)) viewId = new ElementId(vid);
#else
                    if (int.TryParse(viewIdStr, out int vid)) viewId = new ElementId(vid);
#endif

                    if (viewId != ElementId.InvalidElementId)
                    {
                        elements = elements.Where(e => e.OwnerViewId == viewId).ToList();
                    }
                }

                // 6. Return Results (with location_curve data)
                var list = elements.Select(e => {
                    // Get Level Info for Debug
                    ElementId lvlId = GetElementLevelId(e, doc);
                    string lvlName = "Unknown";
                    if (lvlId != ElementId.InvalidElementId)
                    {
                        Element lvlEl = doc.GetElement(lvlId);
                        lvlName = lvlEl?.Name ?? "Null";
                    }

                    // Get Host ID (Critical for Windows/Doors)
                    string hostId = null;
                    if (e is FamilyInstance fi && fi.Host != null)
                    {
                        hostId = fi.Host.Id.ToString();
                    }

                    // Get location curve for walls (CRITICAL for dimensioning)
                    object locationCurveData = null;
                    if (e.Location is LocationCurve locCurve && locCurve.Curve != null)
                    {
                        Curve curve = locCurve.Curve;
                        locationCurveData = new
                        {
                            start = new[] {
                curve.GetEndPoint(0).X,
                curve.GetEndPoint(0).Y,
                curve.GetEndPoint(0).Z
            },
                            end = new[] {
                curve.GetEndPoint(1).X,
                curve.GetEndPoint(1).Y,
                curve.GetEndPoint(1).Z
            }
                        };
                    }

                    return new
                    {
                        name = e.Name,
                        id = e.Id.ToString(),
                        type = e.GetType().Name,
                        host_id = hostId,
                        location_curve = locationCurveData,  // Now included!

                        // Debug fields
                        debug_level_id = lvlId.ToString(),
                        debug_level_name = lvlName
                    };
                }).ToList();

                return JsonConvert.SerializeObject(list);
            }
            catch (Exception ex) { return JsonConvert.SerializeObject(new { error = ex.Message }); }
        }
        // --------------------------------------------------------
        // ROUTE: Delete Elements
        // --------------------------------------------------------
        public static string DeleteElements(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                JToken idsToken = data["element_ids"] ?? data["dimension_ids"];

                if (idsToken == null) return JsonConvert.SerializeObject(new { error = "No IDs provided" });

                List<ElementId> idsToDelete = new List<ElementId>();
                foreach (JToken t in idsToken)
                {
                    string s = t.ToString();
#if R2024_OR_GREATER
                        if (long.TryParse(s, out long id)) idsToDelete.Add(new ElementId(id));
#else
                    if (int.TryParse(s, out int id)) idsToDelete.Add(new ElementId(id));
#endif
                }

                if (idsToDelete.Count == 0) return JsonConvert.SerializeObject(new { status = "success", count = 0 });

                int deletedCount = 0;
                using (Transaction t = new Transaction(doc, "Delete Elements MCP"))
                {
                    t.Start();
                    FailureHandlingOptions options = t.GetFailureHandlingOptions();
                    options.SetFailuresPreprocessor(new WarningSwallower());
                    t.SetFailureHandlingOptions(options);

                    ICollection<ElementId> deleted = doc.Delete(idsToDelete);
                    deletedCount = deleted.Count;
                    t.Commit();
                }

                return JsonConvert.SerializeObject(new { status = "success", count = deletedCount });
            }
            catch (Exception ex) { return JsonConvert.SerializeObject(new { error = ex.Message }); }
        }
    }
}