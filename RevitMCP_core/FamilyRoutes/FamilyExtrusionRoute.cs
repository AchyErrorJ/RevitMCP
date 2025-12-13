using System;
using System.Collections.Generic;
using Autodesk.Revit.DB;
using Newtonsoft.Json.Linq;

namespace RevitMCP.Routes // <--- Make sure this matches your project's Namespace
{
    public static class FamilyExtrusionRoute
    {
        public static object Create(Document doc, JObject data)
        {
            // 1. Safety Check: Must be in Family Editor
            if (!doc.IsFamilyDocument)
            {
                return new { status = "error", message = "This tool can only be used inside the Family Editor. Please open a Family file (.rfa)." };
            }

            using (Transaction t = new Transaction(doc, "Create Family Extrusion"))
            {
                t.Start();

                try
                {
                    // 2. Parse Inputs
                    // JSON: { "points": [[0,0,0], [10,0,0]...], "height": 10.0 }
                    JArray pointsArray = (JArray)data["points"];
                    double height = (double)data["height"];

                    // 3. Build the Profile (CurveArrArray)
                    CurveArrArray curveArrArray = new CurveArrArray();
                    CurveArray curveArray = new CurveArray();

                    // Iterate points to build lines
                    for (int i = 0; i < pointsArray.Count; i++)
                    {
                        JToken p1Data = pointsArray[i];
                        JToken p2Data = pointsArray[(i + 1) % pointsArray.Count]; // Wrap to start

                        XYZ p1 = new XYZ((double)p1Data[0], (double)p1Data[1], (double)p1Data[2]);
                        XYZ p2 = new XYZ((double)p2Data[0], (double)p2Data[1], (double)p2Data[2]);

                        Line line = Line.CreateBound(p1, p2);
                        curveArray.Append(line);
                    }

                    curveArrArray.Append(curveArray);

                    // 4. Create Sketch Plane (at Z of first point)
                    double elevation = (double)pointsArray[0][2];
                    XYZ origin = new XYZ(0, 0, elevation);
                    XYZ normal = XYZ.BasisZ;

                    Plane geomPlane = Plane.CreateByNormalAndOrigin(normal, origin);
                    SketchPlane sketchPlane = SketchPlane.Create(doc, geomPlane);

                    // 5. Create the Native Extrusion
                    Extrusion ext = doc.FamilyCreate.NewExtrusion(true, curveArrArray, sketchPlane, height);

                    // Optional: Handle Base Offset if provided
                    if (data["base_offset"] != null)
                    {
                        double offset = (double)data["base_offset"];
                        if (offset != 0)
                        {
                            ElementTransformUtils.MoveElement(doc, ext.Id, new XYZ(0, 0, offset));
                        }
                    }

                    t.Commit();

                    return new
                    {
                        status = "success",
                        message = "Created Native Family Extrusion",
                        // .Value is for Revit 2024+. Use .IntegerValue for 2023 and older.
                        elementId = ext.Id.Value.ToString()
                    };
                }
                catch (Exception ex)
                {
                    if (t.GetStatus() == TransactionStatus.Started) t.RollBack();
                    return new { status = "error", message = "Failed to create extrusion: " + ex.Message };
                }
            }
        }
    }
}