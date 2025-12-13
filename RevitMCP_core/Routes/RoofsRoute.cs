using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using View = Autodesk.Revit.DB.View;

namespace RevitMCP.Routes
{
    public static class RoofsRoute
    {
        // ---- ROUTE 1: List Roof Types ----
        public static string ListRoofTypes(Document doc)
        {
            try
            {
                var roofTypes = Utils.GetTypesByCategory(doc, BuiltInCategory.OST_Roofs);
                var data = new List<object>();

                foreach (Element rt in roofTypes)
                {
                    data.Add(new
                    {
                        name = Utils.GetSafeName(rt),
                        id = Utils.GetSafeId(rt)
                    });
                }

                var sortedData = data.OrderBy(x => ((dynamic)x).name).ToList();
                return JsonConvert.SerializeObject(sortedData);
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- ROUTE 2: Create Roof ----
        public static string CreateRoof(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                JArray pointsArr = (JArray)data["points"];
                string levelName = data["level_name"]?.ToString();
                string roofTypeName = data["roof_type"]?.ToString();
                double slopeDegrees = data["slope_degrees"] != null ? (double)data["slope_degrees"] : 0.0;

                if (pointsArr == null || pointsArr.Count < 3)
                    return JsonConvert.SerializeObject(new { error = "At least 3 points required" });

                // 1. Find Level
                Level level = Utils.GetLevelByName(doc, levelName);
                if (level == null) return JsonConvert.SerializeObject(new { error = "Level not found" });

                // 2. Find Roof Type (Intelligent Default)
                ElementId roofTypeId = ElementId.InvalidElementId;
                var allRoofTypes = Utils.GetTypesByCategory(doc, BuiltInCategory.OST_Roofs);

                // Try exact match
                if (!string.IsNullOrEmpty(roofTypeName))
                {
                    var match = allRoofTypes.FirstOrDefault(e => Utils.GetSafeName(e).Equals(roofTypeName, StringComparison.OrdinalIgnoreCase));
                    if (match != null) roofTypeId = match.Id;
                }

                // Fallback: Try "Generic"
                if (roofTypeId == ElementId.InvalidElementId)
                {
                    var generic = allRoofTypes.FirstOrDefault(e => Utils.GetSafeName(e).Contains("Generic"));
                    if (generic != null) roofTypeId = generic.Id;
                }

                // Fallback: First available
                if (roofTypeId == ElementId.InvalidElementId)
                {
                    var first = allRoofTypes.FirstOrDefault();
                    if (first != null) roofTypeId = first.Id;
                    else return JsonConvert.SerializeObject(new { error = "No Roof Types available" });
                }

                using (Transaction t = new Transaction(doc, "Create Roof C#"))
                {
                    t.Start();

                    // 3. Process Geometry
                    List<XYZ> rawPoints = new List<XYZ>();
                    foreach (JToken ptToken in pointsArr)
                    {
                        JArray p = (JArray)ptToken;
                        double x = (double)p[0];
                        double y = (double)p[1];
                        // Use 0 for Z to flatten to level
                        double z = 0.0;
                        rawPoints.Add(new XYZ(x, y, z));
                    }

                    // Deduplicate
                    List<XYZ> uniquePoints = new List<XYZ>();
                    if (rawPoints.Count > 0)
                    {
                        uniquePoints.Add(rawPoints[0]);
                        for (int i = 1; i < rawPoints.Count; i++)
                        {
                            if (!uniquePoints.Last().IsAlmostEqualTo(rawPoints[i], 0.01))
                                uniquePoints.Add(rawPoints[i]);
                        }
                        // Check wrap
                        if (uniquePoints.Count > 1 && uniquePoints.First().IsAlmostEqualTo(uniquePoints.Last(), 0.01))
                        {
                            uniquePoints.RemoveAt(uniquePoints.Count - 1);
                        }
                    }

                    if (uniquePoints.Count < 3)
                        return JsonConvert.SerializeObject(new { error = "Invalid geometry: < 3 unique points" });

                    // Create CurveArray
                    CurveArray profile = new CurveArray();
                    double baseZ = uniquePoints[0].Z;

                    for (int i = 0; i < uniquePoints.Count; i++)
                    {
                        XYZ p1 = uniquePoints[i];
                        XYZ p2 = uniquePoints[(i + 1) % uniquePoints.Count];

                        // Force planar
                        XYZ flatP1 = new XYZ(p1.X, p1.Y, baseZ);
                        XYZ flatP2 = new XYZ(p2.X, p2.Y, baseZ);

                        profile.Append(Line.CreateBound(flatP1, flatP2));
                    }

                    // 4. Create Roof
                    ModelCurveArray modelCurves = new ModelCurveArray();
                    RoofType rType = doc.GetElement(roofTypeId) as RoofType;

                    FootPrintRoof roof = doc.Create.NewFootPrintRoof(profile, level, rType, out modelCurves);

                    if (roof == null) throw new Exception("Failed to create roof.");

                    // 5. Apply Slope
                    if (slopeDegrees > 0)
                    {
                        double slopeRad = slopeDegrees * (Math.PI / 180.0);

                        foreach (ModelCurve mc in modelCurves)
                        {
                            // Use strict API methods only (No parameter fallback needed for FootPrintRoof)
                            try
                            {
                                roof.set_DefinesSlope(mc, true);
                                roof.set_SlopeAngle(mc, slopeRad);
                            }
                            catch (Exception innerEx)
                            {
                                // Log but don't crash if one line fails
                                // System.Diagnostics.Debug.WriteLine(innerEx.Message);
                            }
                        }
                    }

                    string id = Utils.GetSafeId(roof);
                    string name = roof.Name;
                    string typeName = rType.Name;

                    t.Commit();

                    return JsonConvert.SerializeObject(new
                    {
                        status = "success",
                        roof = new { id, name, type = typeName, slope = slopeDegrees }
                    });
                }
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message, traceback = ex.StackTrace });
            }
        }
    }
}