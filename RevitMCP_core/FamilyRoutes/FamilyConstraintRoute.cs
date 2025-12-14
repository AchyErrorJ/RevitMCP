using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Newtonsoft.Json.Linq;
using View = Autodesk.Revit.DB.View; // Resolve ambiguity with System.Windows.Forms.View

namespace RevitMCP.Routes
{
    public static class FamilyConstraintRoute
    {
        // ---------------------------------------------------------
        // 1. CREATE DIMENSION BETWEEN REFERENCE PLANES
        // ---------------------------------------------------------
        public static object CreateDimension(Document doc, JObject data)
        {
            if (!doc.IsFamilyDocument)
            {
                return new { status = "error", message = "Dimensions can only be created in the Family Editor." };
            }

            using (Transaction t = new Transaction(doc, "Create Family Dimension"))
            {
                t.Start();

                try
                {
                    // Parse inputs
                    string refPlane1Name = data["ref_plane_1"]?.ToString();
                    string refPlane2Name = data["ref_plane_2"]?.ToString();
                    string paramName = data["param_name"]?.ToString();

                    // Alternative: use element IDs directly
                    long? refPlane1Id = data["ref_plane_1_id"]?.ToObject<long?>();
                    long? refPlane2Id = data["ref_plane_2_id"]?.ToObject<long?>();

                    // Get reference planes
                    ReferencePlane plane1 = null;
                    ReferencePlane plane2 = null;

                    if (refPlane1Id.HasValue && refPlane2Id.HasValue)
                    {
                        plane1 = doc.GetElement(new ElementId(refPlane1Id.Value)) as ReferencePlane;
                        plane2 = doc.GetElement(new ElementId(refPlane2Id.Value)) as ReferencePlane;
                    }
                    else if (!string.IsNullOrEmpty(refPlane1Name) && !string.IsNullOrEmpty(refPlane2Name))
                    {
                        plane1 = FindReferencePlaneByName(doc, refPlane1Name);
                        plane2 = FindReferencePlaneByName(doc, refPlane2Name);
                    }

                    if (plane1 == null || plane2 == null)
                    {
                        return new { status = "error", message = "Could not find both reference planes." };
                    }

                    // Get references from planes
                    Reference ref1 = plane1.GetReference();
                    Reference ref2 = plane2.GetReference();

                    if (ref1 == null || ref2 == null)
                    {
                        return new { status = "error", message = "Could not get references from planes." };
                    }

                    // Build reference array
                    ReferenceArray refArray = new ReferenceArray();
                    refArray.Append(ref1);
                    refArray.Append(ref2);

                    // Calculate dimension line (perpendicular to planes)
                    XYZ p1 = (plane1.BubbleEnd + plane1.FreeEnd) / 2;
                    XYZ p2 = (plane2.BubbleEnd + plane2.FreeEnd) / 2;
                    Line dimLine = Line.CreateBound(p1, p2);

                    // Get or create appropriate view
                    View view = doc.ActiveView;
                    if (view == null || view.ViewType == ViewType.ThreeD)
                    {
                        // Try to find a plan view
                        view = new FilteredElementCollector(doc)
                            .OfClass(typeof(View))
                            .Cast<View>()
                            .FirstOrDefault(v => v.ViewType == ViewType.FloorPlan && !v.IsTemplate);
                    }

                    if (view == null)
                    {
                        return new { status = "error", message = "No suitable view found for dimension." };
                    }

                    // Create dimension
                    Dimension dim = doc.FamilyCreate.NewDimension(view, dimLine, refArray);

                    // Bind to parameter if specified
                    if (!string.IsNullOrEmpty(paramName))
                    {
                        FamilyManager fm = doc.FamilyManager;
                        FamilyParameter param = fm.get_Parameter(paramName);

                        if (param != null)
                        {
                            dim.FamilyLabel = param;
                        }
                        else
                        {
                            // Parameter doesn't exist - create it (Revit 2022+ API)
                            param = fm.AddParameter(
                                paramName,
                                GroupTypeId.Geometry,
                                SpecTypeId.Length,
                                false // Type parameter
                            );
                            dim.FamilyLabel = param;
                        }
                    }

                    t.Commit();

                    return new
                    {
                        status = "success",
                        message = "Created dimension" + (string.IsNullOrEmpty(paramName) ? "" : $" bound to '{paramName}'"),
                        elementId = dim.Id.Value.ToString(),
                        param_name = paramName,
                        ref_plane_1 = plane1.Name,
                        ref_plane_2 = plane2.Name
                    };
                }
                catch (Exception ex)
                {
                    if (t.GetStatus() == TransactionStatus.Started) t.RollBack();
                    return new { status = "error", message = "Failed to create dimension: " + ex.Message };
                }
            }
        }

        // ---------------------------------------------------------
        // 2. CREATE ALIGNED DIMENSION (for geometry edges)
        // ---------------------------------------------------------
        public static object CreateAlignedDimension(Document doc, JObject data)
        {
            if (!doc.IsFamilyDocument)
            {
                return new { status = "error", message = "Dimensions can only be created in the Family Editor." };
            }

            using (Transaction t = new Transaction(doc, "Create Aligned Dimension"))
            {
                t.Start();

                try
                {
                    // Parse element IDs and edge indices
                    long elementId = data["element_id"]?.ToObject<long>() ?? 0;
                    int edgeIndex1 = data["edge_index_1"]?.ToObject<int>() ?? 0;
                    int edgeIndex2 = data["edge_index_2"]?.ToObject<int>() ?? 1;
                    string paramName = data["param_name"]?.ToString();

                    Element element = doc.GetElement(new ElementId(elementId));
                    if (element == null)
                    {
                        return new { status = "error", message = $"Element {elementId} not found." };
                    }

                    // Get geometry and edges
                    Options geomOptions = new Options { ComputeReferences = true };
                    GeometryElement geom = element.get_Geometry(geomOptions);

                    List<Edge> edges = new List<Edge>();
                    foreach (GeometryObject obj in geom)
                    {
                        if (obj is Solid solid)
                        {
                            foreach (Edge edge in solid.Edges)
                            {
                                edges.Add(edge);
                            }
                        }
                    }

                    if (edgeIndex1 >= edges.Count || edgeIndex2 >= edges.Count)
                    {
                        return new { status = "error", message = $"Edge indices out of range. Element has {edges.Count} edges." };
                    }

                    // Get references
                    Reference ref1 = edges[edgeIndex1].Reference;
                    Reference ref2 = edges[edgeIndex2].Reference;

                    ReferenceArray refArray = new ReferenceArray();
                    refArray.Append(ref1);
                    refArray.Append(ref2);

                    // Create dimension line
                    XYZ p1 = edges[edgeIndex1].AsCurve().GetEndPoint(0);
                    XYZ p2 = edges[edgeIndex2].AsCurve().GetEndPoint(0);
                    Line dimLine = Line.CreateBound(p1, p2);

                    View view = doc.ActiveView;
                    Dimension dim = doc.FamilyCreate.NewDimension(view, dimLine, refArray);

                    // Bind to parameter if specified
                    if (!string.IsNullOrEmpty(paramName))
                    {
                        FamilyManager fm = doc.FamilyManager;
                        FamilyParameter param = fm.get_Parameter(paramName);
                        if (param != null)
                        {
                            dim.FamilyLabel = param;
                        }
                    }

                    t.Commit();

                    return new
                    {
                        status = "success",
                        message = "Created aligned dimension",
                        elementId = dim.Id.Value.ToString(),
                        param_name = paramName
                    };
                }
                catch (Exception ex)
                {
                    if (t.GetStatus() == TransactionStatus.Started) t.RollBack();
                    return new { status = "error", message = "Failed to create aligned dimension: " + ex.Message };
                }
            }
        }

        // ---------------------------------------------------------
        // 3. ALIGN ELEMENTS
        // ---------------------------------------------------------
        public static object AlignElements(Document doc, JObject data)
        {
            if (!doc.IsFamilyDocument)
            {
                return new { status = "error", message = "Alignment can only be performed in the Family Editor." };
            }

            using (Transaction t = new Transaction(doc, "Align Elements"))
            {
                t.Start();

                try
                {
                    // Parse element IDs
                    long element1Id = data["element_1_id"]?.ToObject<long>() ?? 0;
                    long element2Id = data["element_2_id"]?.ToObject<long>() ?? 0;

                    // Or use reference plane names
                    string refPlaneName = data["ref_plane"]?.ToString();
                    long targetElementId = data["target_element_id"]?.ToObject<long>() ?? 0;

                    Element elem1 = null;
                    Element elem2 = null;

                    if (element1Id != 0 && element2Id != 0)
                    {
                        elem1 = doc.GetElement(new ElementId(element1Id));
                        elem2 = doc.GetElement(new ElementId(element2Id));
                    }
                    else if (!string.IsNullOrEmpty(refPlaneName) && targetElementId != 0)
                    {
                        elem1 = FindReferencePlaneByName(doc, refPlaneName);
                        elem2 = doc.GetElement(new ElementId(targetElementId));
                    }

                    if (elem1 == null || elem2 == null)
                    {
                        return new { status = "error", message = "Could not find both elements for alignment." };
                    }

                    // Get references
                    Reference ref1 = GetElementReference(elem1);
                    Reference ref2 = GetElementReference(elem2);

                    if (ref1 == null || ref2 == null)
                    {
                        return new { status = "error", message = "Could not get references for alignment." };
                    }

                    // Create alignment
                    View view = doc.ActiveView;
                    doc.FamilyCreate.NewAlignment(view, ref1, ref2);

                    t.Commit();

                    return new
                    {
                        status = "success",
                        message = "Created alignment constraint",
                        element_1 = element1Id != 0 ? element1Id.ToString() : refPlaneName,
                        element_2 = element2Id != 0 ? element2Id.ToString() : targetElementId.ToString()
                    };
                }
                catch (Exception ex)
                {
                    if (t.GetStatus() == TransactionStatus.Started) t.RollBack();
                    return new { status = "error", message = "Failed to create alignment: " + ex.Message };
                }
            }
        }

        // ---------------------------------------------------------
        // 4. LOCK EXTRUSION END TO REFERENCE PLANE
        // ---------------------------------------------------------
        public static object LockExtrusionEnd(Document doc, JObject data)
        {
            if (!doc.IsFamilyDocument)
            {
                return new { status = "error", message = "This operation can only be performed in the Family Editor." };
            }

            using (Transaction t = new Transaction(doc, "Lock Extrusion End"))
            {
                t.Start();

                try
                {
                    long extrusionId = data["extrusion_id"]?.ToObject<long>() ?? 0;
                    string refPlaneName = data["ref_plane"]?.ToString();
                    long? refPlaneId = data["ref_plane_id"]?.ToObject<long?>();
                    bool isStartEnd = data["is_start"]?.ToObject<bool>() ?? false; // false = end (top)

                    Element extElement = doc.GetElement(new ElementId(extrusionId));
                    if (!(extElement is Extrusion extrusion))
                    {
                        return new { status = "error", message = "Element is not an extrusion." };
                    }

                    ReferencePlane refPlane = null;
                    if (refPlaneId.HasValue)
                    {
                        refPlane = doc.GetElement(new ElementId(refPlaneId.Value)) as ReferencePlane;
                    }
                    else if (!string.IsNullOrEmpty(refPlaneName))
                    {
                        refPlane = FindReferencePlaneByName(doc, refPlaneName);
                    }

                    if (refPlane == null)
                    {
                        return new { status = "error", message = "Reference plane not found." };
                    }

                    // Get the extrusion's end reference
                    // Note: Getting specific face references from extrusion is complex
                    // This simplified version aligns the element
                    Reference planeRef = refPlane.GetReference();

                    // Try to get extrusion face reference
                    Options opts = new Options { ComputeReferences = true };
                    GeometryElement geom = extrusion.get_Geometry(opts);

                    Reference extRef = null;
                    foreach (GeometryObject obj in geom)
                    {
                        if (obj is Solid solid)
                        {
                            foreach (Face face in solid.Faces)
                            {
                                // Find top or bottom face based on normal
                                PlanarFace pf = face as PlanarFace;
                                if (pf != null)
                                {
                                    bool isTopFace = pf.FaceNormal.Z > 0.9;
                                    bool isBottomFace = pf.FaceNormal.Z < -0.9;

                                    if ((isStartEnd && isBottomFace) || (!isStartEnd && isTopFace))
                                    {
                                        extRef = face.Reference;
                                        break;
                                    }
                                }
                            }
                        }
                        if (extRef != null) break;
                    }

                    if (extRef == null)
                    {
                        return new { status = "error", message = "Could not find appropriate extrusion face." };
                    }

                    // Create alignment
                    View view = doc.ActiveView;
                    doc.FamilyCreate.NewAlignment(view, planeRef, extRef);

                    t.Commit();

                    return new
                    {
                        status = "success",
                        message = $"Locked extrusion {(isStartEnd ? "start" : "end")} to reference plane",
                        extrusion_id = extrusionId,
                        ref_plane = refPlaneName ?? refPlaneId.ToString()
                    };
                }
                catch (Exception ex)
                {
                    if (t.GetStatus() == TransactionStatus.Started) t.RollBack();
                    return new { status = "error", message = "Failed to lock extrusion: " + ex.Message };
                }
            }
        }

        // ---------------------------------------------------------
        // 5. LIST REFERENCE PLANES
        // ---------------------------------------------------------
        public static object ListReferencePlanes(Document doc)
        {
            try
            {
                var planes = new FilteredElementCollector(doc)
                    .OfClass(typeof(ReferencePlane))
                    .Cast<ReferencePlane>()
                    .Select(rp => new
                    {
                        id = rp.Id.Value,
                        name = rp.Name,
                        bubble_end = new double[] { rp.BubbleEnd.X, rp.BubbleEnd.Y, rp.BubbleEnd.Z },
                        free_end = new double[] { rp.FreeEnd.X, rp.FreeEnd.Y, rp.FreeEnd.Z }
                    })
                    .ToList();

                return new
                {
                    status = "success",
                    count = planes.Count,
                    reference_planes = planes
                };
            }
            catch (Exception ex)
            {
                return new { status = "error", message = "Failed to list reference planes: " + ex.Message };
            }
        }

        // ---------------------------------------------------------
        // 6. BIND DIMENSION TO PARAMETER
        // ---------------------------------------------------------
        public static object BindDimensionToParameter(Document doc, JObject data)
        {
            if (!doc.IsFamilyDocument)
            {
                return new { status = "error", message = "This operation can only be performed in the Family Editor." };
            }

            using (Transaction t = new Transaction(doc, "Bind Dimension to Parameter"))
            {
                t.Start();

                try
                {
                    long dimensionId = data["dimension_id"]?.ToObject<long>() ?? 0;
                    string paramName = data["param_name"]?.ToString();

                    if (dimensionId == 0 || string.IsNullOrEmpty(paramName))
                    {
                        return new { status = "error", message = "Both dimension_id and param_name are required." };
                    }

                    Element elem = doc.GetElement(new ElementId(dimensionId));
                    if (!(elem is Dimension dim))
                    {
                        return new { status = "error", message = "Element is not a dimension." };
                    }

                    FamilyManager fm = doc.FamilyManager;
                    FamilyParameter param = fm.get_Parameter(paramName);

                    if (param == null)
                    {
                        // Create the parameter if it doesn't exist (Revit 2022+ API)
                        param = fm.AddParameter(
                            paramName,
                            GroupTypeId.Geometry,
                            SpecTypeId.Length,
                            false
                        );
                    }

                    dim.FamilyLabel = param;

                    t.Commit();

                    return new
                    {
                        status = "success",
                        message = $"Bound dimension to parameter '{paramName}'",
                        dimension_id = dimensionId,
                        param_name = paramName
                    };
                }
                catch (Exception ex)
                {
                    if (t.GetStatus() == TransactionStatus.Started) t.RollBack();
                    return new { status = "error", message = "Failed to bind dimension: " + ex.Message };
                }
            }
        }

        // ---------------------------------------------------------
        // HELPER: Find Reference Plane by Name
        // ---------------------------------------------------------
        private static ReferencePlane FindReferencePlaneByName(Document doc, string name)
        {
            return new FilteredElementCollector(doc)
                .OfClass(typeof(ReferencePlane))
                .Cast<ReferencePlane>()
                .FirstOrDefault(rp => rp.Name.Equals(name, StringComparison.OrdinalIgnoreCase));
        }

        // ---------------------------------------------------------
        // HELPER: Get Element Reference
        // ---------------------------------------------------------
        private static Reference GetElementReference(Element elem)
        {
            if (elem is ReferencePlane rp)
            {
                return rp.GetReference();
            }

            // For other elements, try to get geometry reference
            Options opts = new Options { ComputeReferences = true };
            GeometryElement geom = elem.get_Geometry(opts);

            foreach (GeometryObject obj in geom)
            {
                if (obj is Solid solid)
                {
                    foreach (Face face in solid.Faces)
                    {
                        if (face.Reference != null)
                            return face.Reference;
                    }
                }
            }

            return null;
        }
    }
}
