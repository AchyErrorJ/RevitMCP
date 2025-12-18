using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Newtonsoft.Json.Linq;

namespace RevitMCP.Routes
{
    public static class FamilyVoidRoute
    {
        // ---------------------------------------------------------
        // 1. CREATE VOID EXTRUSION
        // ---------------------------------------------------------
        public static object CreateVoidExtrusion(Document doc, JObject data)
        {
            if (!doc.IsFamilyDocument)
            {
                return new { status = "error", message = "Void extrusions can only be created in the Family Editor." };
            }

            using (Transaction t = new Transaction(doc, "Create Void Extrusion"))
            {
                t.Start();

                try
                {
                    // Parse inputs - same as solid extrusion
                    JArray pointsArray = (JArray)data["points"];
                    double height = (double)data["height"];
                    double baseOffset = data["base_offset"]?.ToObject<double>() ?? 0.0;

                    if (pointsArray == null || pointsArray.Count < 3)
                    {
                        return new { status = "error", message = "At least 3 points are required to create a void profile." };
                    }

                    // Build the profile (CurveArrArray)
                    CurveArrArray curveArrArray = new CurveArrArray();
                    CurveArray curveArray = new CurveArray();

                    // Determine elevation from first point
                    double elevation = 0.0;
                    JToken firstPoint = pointsArray[0];
                    if (firstPoint.Count() >= 3)
                    {
                        elevation = (double)firstPoint[2];
                    }

                    // Build closed profile loop
                    for (int i = 0; i < pointsArray.Count; i++)
                    {
                        JToken p1Data = pointsArray[i];
                        JToken p2Data = pointsArray[(i + 1) % pointsArray.Count]; // Wrap to start

                        double x1 = (double)p1Data[0];
                        double y1 = (double)p1Data[1];
                        double z1 = p1Data.Count() >= 3 ? (double)p1Data[2] : elevation;

                        double x2 = (double)p2Data[0];
                        double y2 = (double)p2Data[1];
                        double z2 = p2Data.Count() >= 3 ? (double)p2Data[2] : elevation;

                        XYZ p1 = new XYZ(x1, y1, z1);
                        XYZ p2 = new XYZ(x2, y2, z2);

                        // Skip zero-length lines
                        if (p1.DistanceTo(p2) > 0.001)
                        {
                            Line line = Line.CreateBound(p1, p2);
                            curveArray.Append(line);
                        }
                    }

                    curveArrArray.Append(curveArray);

                    // Create Sketch Plane
                    XYZ origin = new XYZ(0, 0, elevation);
                    XYZ normal = XYZ.BasisZ;
                    Plane geomPlane = Plane.CreateByNormalAndOrigin(normal, origin);
                    SketchPlane sketchPlane = SketchPlane.Create(doc, geomPlane);

                    // Create VOID extrusion (isSolid = false)
                    Extrusion voidExt = doc.FamilyCreate.NewExtrusion(false, curveArrArray, sketchPlane, height);

                    // Apply base offset if specified
                    if (baseOffset != 0)
                    {
                        ElementTransformUtils.MoveElement(doc, voidExt.Id, new XYZ(0, 0, baseOffset));
                    }

                    t.Commit();

                    return new
                    {
                        status = "success",
                        message = "Created void extrusion",
                        elementId = voidExt.Id.Value.ToString(),
                        is_void = true
                    };
                }
                catch (Exception ex)
                {
                    if (t.GetStatus() == TransactionStatus.Started) t.RollBack();
                    return new { status = "error", message = "Failed to create void extrusion: " + ex.Message };
                }
            }
        }

        // ---------------------------------------------------------
        // 2. CUT SOLID WITH VOID
        // ---------------------------------------------------------
        public static object CutSolidWithVoid(Document doc, JObject data)
        {
            if (!doc.IsFamilyDocument)
            {
                return new { status = "error", message = "Cut operations can only be performed in the Family Editor." };
            }

            using (Transaction t = new Transaction(doc, "Cut Solid With Void"))
            {
                t.Start();

                try
                {
                    // Parse element IDs
                    long solidIdVal = data["solid_id"]?.ToObject<long>() ?? 0;
                    long voidIdVal = data["void_id"]?.ToObject<long>() ?? 0;

                    if (solidIdVal == 0 || voidIdVal == 0)
                    {
                        return new { status = "error", message = "Both solid_id and void_id are required." };
                    }

                    ElementId solidId = new ElementId(solidIdVal);
                    ElementId voidId = new ElementId(voidIdVal);

                    Element solidElement = doc.GetElement(solidId);
                    Element voidElement = doc.GetElement(voidId);

                    if (solidElement == null)
                    {
                        return new { status = "error", message = $"Solid element with ID {solidIdVal} not found." };
                    }

                    if (voidElement == null)
                    {
                        return new { status = "error", message = $"Void element with ID {voidIdVal} not found." };
                    }

                    // Use CombineElements to create the cut relationship
                    // The void must be a GenericForm with IsSolid = false
                    CombinableElement solidComb = solidElement as CombinableElement;
                    CombinableElement voidComb = voidElement as CombinableElement;

                    if (solidComb == null || voidComb == null)
                    {
                        // Try alternative approach using SolidSolidCutUtils
                        try
                        {
                            SolidSolidCutUtils.AddCutBetweenSolids(doc, solidElement, voidElement);
                            t.Commit();

                            return new
                            {
                                status = "success",
                                message = "Created cut relationship between elements",
                                solid_id = solidIdVal,
                                void_id = voidIdVal
                            };
                        }
                        catch (Exception innerEx)
                        {
                            return new { status = "error", message = $"Elements cannot be combined: {innerEx.Message}" };
                        }
                    }

                    // Combine the elements (void cuts solid)
                    // CombineElements requires CombinableElementArray
                    CombinableElementArray combArray = new CombinableElementArray();
                    combArray.Append(doc.GetElement(solidId) as CombinableElement);
                    combArray.Append(doc.GetElement(voidId) as CombinableElement);
                    doc.CombineElements(combArray);

                    t.Commit();

                    return new
                    {
                        status = "success",
                        message = "Combined solid with void (cut created)",
                        solid_id = solidIdVal,
                        void_id = voidIdVal
                    };
                }
                catch (Exception ex)
                {
                    if (t.GetStatus() == TransactionStatus.Started) t.RollBack();
                    return new { status = "error", message = "Failed to cut solid: " + ex.Message };
                }
            }
        }

        // ---------------------------------------------------------
        // 3. CREATE BLEND (Two Profile Extrusion)
        // ---------------------------------------------------------
        public static object CreateBlend(Document doc, JObject data)
        {
            if (!doc.IsFamilyDocument)
            {
                return new { status = "error", message = "Blends can only be created in the Family Editor." };
            }

            using (Transaction t = new Transaction(doc, "Create Blend"))
            {
                t.Start();

                try
                {
                    // Parse inputs
                    JArray bottomProfile = (JArray)data["bottom_profile"];
                    JArray topProfile = (JArray)data["top_profile"];
                    double topOffset = data["top_offset"]?.ToObject<double>() ?? 10.0;
                    bool isSolid = data["is_solid"]?.ToObject<bool>() ?? true;

                    if (bottomProfile == null || bottomProfile.Count < 3)
                    {
                        return new { status = "error", message = "Bottom profile requires at least 3 points." };
                    }

                    if (topProfile == null || topProfile.Count < 3)
                    {
                        return new { status = "error", message = "Top profile requires at least 3 points." };
                    }

                    // Build bottom profile
                    CurveArray bottomCurves = BuildProfileCurves(bottomProfile, 0.0);

                    // Build top profile
                    CurveArray topCurves = BuildProfileCurves(topProfile, topOffset);

                    // Create sketch plane at bottom
                    Plane bottomPlane = Plane.CreateByNormalAndOrigin(XYZ.BasisZ, XYZ.Zero);
                    SketchPlane sketchPlane = SketchPlane.Create(doc, bottomPlane);

                    // Create blend
                    Blend blend = doc.FamilyCreate.NewBlend(isSolid, topCurves, bottomCurves, sketchPlane);

                    t.Commit();

                    return new
                    {
                        status = "success",
                        message = "Created blend",
                        elementId = blend.Id.Value.ToString(),
                        is_solid = isSolid
                    };
                }
                catch (Exception ex)
                {
                    if (t.GetStatus() == TransactionStatus.Started) t.RollBack();
                    return new { status = "error", message = "Failed to create blend: " + ex.Message };
                }
            }
        }

        // ---------------------------------------------------------
        // 4. CREATE SWEEP
        // ---------------------------------------------------------
        public static object CreateSweep(Document doc, JObject data)
        {
            if (!doc.IsFamilyDocument)
            {
                return new { status = "error", message = "Sweeps can only be created in the Family Editor." };
            }

            using (Transaction t = new Transaction(doc, "Create Sweep"))
            {
                t.Start();

                try
                {
                    // Parse inputs
                    JArray profilePoints = (JArray)data["profile"];
                    JArray pathPoints = (JArray)data["path"];
                    bool isSolid = data["is_solid"]?.ToObject<bool>() ?? true;

                    if (profilePoints == null || profilePoints.Count < 3)
                    {
                        return new { status = "error", message = "Profile requires at least 3 points." };
                    }

                    if (pathPoints == null || pathPoints.Count < 2)
                    {
                        return new { status = "error", message = "Path requires at least 2 points." };
                    }

                    // Build path curve array
                    CurveArray pathCurves = new CurveArray();
                    for (int i = 0; i < pathPoints.Count - 1; i++)
                    {
                        JToken p1 = pathPoints[i];
                        JToken p2 = pathPoints[i + 1];

                        XYZ pt1 = new XYZ((double)p1[0], (double)p1[1], (double)p1[2]);
                        XYZ pt2 = new XYZ((double)p2[0], (double)p2[1], (double)p2[2]);

                        if (pt1.DistanceTo(pt2) > 0.001)
                        {
                            pathCurves.Append(Line.CreateBound(pt1, pt2));
                        }
                    }

                    // Create sketch plane for path
                    Plane pathPlane = Plane.CreateByNormalAndOrigin(XYZ.BasisZ, XYZ.Zero);
                    SketchPlane pathSketchPlane = SketchPlane.Create(doc, pathPlane);

                    // Build profile curve array
                    CurveArrArray profileArrArray = new CurveArrArray();
                    CurveArray profileCurves = BuildProfileCurves(profilePoints, 0.0);
                    profileArrArray.Append(profileCurves);

                    // Create sweep path
                    SweepProfile sweepProfile = doc.Application.Create.NewCurveLoopsProfile(profileArrArray);

                    // Note: Sweep creation is complex and may need adjustment based on Revit version
                    // This is a simplified implementation
                    Sweep sweep = doc.FamilyCreate.NewSweep(isSolid, pathCurves, pathSketchPlane, sweepProfile, 0, ProfilePlaneLocation.Start);

                    t.Commit();

                    return new
                    {
                        status = "success",
                        message = "Created sweep",
                        elementId = sweep.Id.Value.ToString(),
                        is_solid = isSolid
                    };
                }
                catch (Exception ex)
                {
                    if (t.GetStatus() == TransactionStatus.Started) t.RollBack();
                    return new { status = "error", message = "Failed to create sweep: " + ex.Message };
                }
            }
        }

        // ---------------------------------------------------------
        // HELPER: Build Profile Curves from Points Array
        // ---------------------------------------------------------
        private static CurveArray BuildProfileCurves(JArray points, double elevation)
        {
            CurveArray curves = new CurveArray();

            for (int i = 0; i < points.Count; i++)
            {
                JToken p1Data = points[i];
                JToken p2Data = points[(i + 1) % points.Count];

                double x1 = (double)p1Data[0];
                double y1 = (double)p1Data[1];
                double z1 = p1Data.Count() >= 3 ? (double)p1Data[2] : elevation;

                double x2 = (double)p2Data[0];
                double y2 = (double)p2Data[1];
                double z2 = p2Data.Count() >= 3 ? (double)p2Data[2] : elevation;

                XYZ p1 = new XYZ(x1, y1, z1);
                XYZ p2 = new XYZ(x2, y2, z2);

                if (p1.DistanceTo(p2) > 0.001)
                {
                    curves.Append(Line.CreateBound(p1, p2));
                }
            }

            return curves;
        }
    }
}
