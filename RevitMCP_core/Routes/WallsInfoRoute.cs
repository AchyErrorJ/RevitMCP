using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Newtonsoft.Json;

namespace RevitMCP.Routes
{
    public static class WallsInfoRoute
    {
        public static string ListWallTypes(Document doc)
        {
            try
            {
                var wallTypes = Utils.GetTypesByCategory(doc, BuiltInCategory.OST_Walls);
                var data = new List<object>();

                foreach (Element wt in wallTypes)
                {
                    data.Add(new
                    {
                        name = Utils.GetSafeName(wt),
                        id = Utils.GetSafeId(wt)
                    });
                }

                var sortedData = data.OrderBy(x => ((dynamic)x).name).ToList();
                // Use new compressed serializer
                return Utils.Serialize(sortedData);
            }
            catch (Exception ex) { return Utils.Serialize(new { error = ex.Message }); }
        }

        public static string ListWalls(Document doc)
        {
            try
            {
                var walls = new FilteredElementCollector(doc)
                    .OfCategory(BuiltInCategory.OST_Walls)
                    .WhereElementIsNotElementType()
                    .ToElements();

                var data = new List<object>();

                foreach (Element e in walls)
                {
                    Wall w = e as Wall;
                    if (w == null) continue;

                    try
                    {
                        string typeName = "Unknown";
                        ElementId typeId = w.GetTypeId();
                        if (typeId != ElementId.InvalidElementId)
                        {
                            Element typeElem = doc.GetElement(typeId);
                            if (typeElem != null) typeName = typeElem.Name;
                        }

                        // Geometry: Round to 2 decimals to save tokens
                        // Default to null (not included in JSON) if geometry fails
                        List<double> start = null;
                        List<double> end = null;
                        List<double> mid = null;

                        try
                        {
                            if (w.Location is LocationCurve locCurve && locCurve.Curve is Line line)
                            {
                                XYZ p0 = line.GetEndPoint(0);
                                XYZ p1 = line.GetEndPoint(1);
                                XYZ pm = (p0 + p1) / 2.0;

                                start = new List<double> { Math.Round(p0.X, 2), Math.Round(p0.Y, 2), Math.Round(p0.Z, 2) };
                                end = new List<double> { Math.Round(p1.X, 2), Math.Round(p1.Y, 2), Math.Round(p1.Z, 2) };
                                mid = new List<double> { Math.Round(pm.X, 2), Math.Round(pm.Y, 2), Math.Round(pm.Z, 2) };
                            }
                        }
                        catch { }

                        data.Add(new
                        {
                            id = Utils.GetSafeId(w),
                            name = w.Name,
                            type = typeName,
                            // "start", "end", "mid" will be excluded from JSON if null due to Utils.Serialize settings
                            start = start,
                            end = end,
                            mid = mid
                        });
                    }
                    catch { continue; }
                }

                // Use new compressed serializer
                return Utils.Serialize(data);
            }
            catch (Exception ex) { return Utils.Serialize(new { error = ex.Message }); }
        }
    }
}