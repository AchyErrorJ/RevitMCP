using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Newtonsoft.Json;

namespace RevitMCP.Routes
{
    public class ModelingRoutes
    {
        // --- DTO Classes (No changes needed here) ---
        public class ExtrusionRequest
        {
            public List<List<double>> points { get; set; }
            public double? height { get; set; }
            public string category_name { get; set; } = "Generic Models";
            public double base_offset { get; set; } = 0.0;
        }

        public class ExtrusionResult
        {
            public string id { get; set; }
            public string category { get; set; }
        }

        public class ApiResponse
        {
            public object data { get; set; }
            public int status { get; set; }
            public string error { get; set; }
            public string traceback { get; set; }
        }

        public class DeleteRequest
        {
            public string element_id { get; set; }
        }

        public class SetParamRequest
        {
            public string element_id { get; set; }
            public string param_name { get; set; }
            public object value { get; set; } // Object allows String, Double, or Int
        }

        public class ChangeTypeRequest
        {
            public string element_id { get; set; }
            public string new_type_name { get; set; }
        }

        // ------------------------------------------------------------
        // TOOL 1: DELETE ELEMENT
        // ------------------------------------------------------------
        public static string DeleteElement(Document doc, string jsonBody)
        {
            var req = JsonConvert.DeserializeObject<DeleteRequest>(jsonBody);
            if (string.IsNullOrEmpty(req.element_id)) return ErrorResponse("Element ID required", 400);

            // Parse ID (Support UniqueId or Integer ID)
            Element elem = doc.GetElement(req.element_id);
            // Fallback: try parsing as int if UniqueId lookup failed
            if (elem == null && int.TryParse(req.element_id, out int idInt))
            {
                elem = doc.GetElement(new ElementId(idInt));
            }

            if (elem == null) return ErrorResponse($"Element {req.element_id} not found.", 404);

            string elemName = elem.Name; // Save name for response

            using (Transaction t = new Transaction(doc, "MCP Delete"))
            {
                t.Start();
                try
                {
                    doc.Delete(elem.Id);
                    t.Commit();
                }
                catch (Exception ex)
                {
                    t.RollBack();
                    return ErrorResponse("Delete failed: " + ex.Message, 500);
                }
            }

            return JsonConvert.SerializeObject(new { status = "success", message = $"Deleted '{elemName}' ({req.element_id})" });
        }

        // ------------------------------------------------------------
        // TOOL 2: SET PARAMETER ("God Tool")
        // ------------------------------------------------------------


        // ------------------------------------------------------------
        // TOOL 3: CHANGE TYPE (Swap Families)
        // ------------------------------------------------------------
        public static string ChangeType(Document doc, string jsonBody)
        {
            var req = JsonConvert.DeserializeObject<ChangeTypeRequest>(jsonBody);

            Element elem = doc.GetElement(req.element_id);
            if (elem == null && int.TryParse(req.element_id, out int idInt))
                elem = doc.GetElement(new ElementId(idInt));

            if (elem == null) return ErrorResponse("Element not found.", 404);

            // 1. Find the target Type
            // We search only for types that match the category of the selected element
            // This works for Walls, Doors, Furniture, etc.
            FilteredElementCollector collector = new FilteredElementCollector(doc);
            List<Element> possibleTypes = collector
                .OfCategoryId(elem.Category.Id)
                .WhereElementIsElementType()
                .ToElements()
                .ToList();

            Element targetType = null;
            foreach (Element type in possibleTypes)
            {
                if (string.Equals(type.Name, req.new_type_name, StringComparison.OrdinalIgnoreCase))
                {
                    targetType = type;
                    break;
                }
            }

            if (targetType == null)
            {
                return ErrorResponse($"Type '{req.new_type_name}' not found in category '{elem.Category.Name}'. Load the family first?", 404);
            }

            using (Transaction t = new Transaction(doc, "MCP Change Type"))
            {
                t.Start();
                try
                {
                    elem.ChangeTypeId(targetType.Id);
                    t.Commit();
                }
                catch (Exception ex)
                {
                    t.RollBack();
                    return ErrorResponse("Change Type failed: " + ex.Message, 500);
                }
            }

            return JsonConvert.SerializeObject(new { status = "success", message = $"Changed element to type '{targetType.Name}'" });
        }




        // ---------------------------------------------------------
        // FIX: Added 'static' keyword here
        // ---------------------------------------------------------
        public static string CreateExtrusion(Document doc, string jsonBody)
        {
            if (doc == null) return ErrorResponse("No active model.", 400);

            try
            {
                var requestData = JsonConvert.DeserializeObject<ExtrusionRequest>(jsonBody);

                // --- 1. Clean Points & Read Z ---
                List<XYZ> cleanPts = new List<XYZ>();
                if (requestData.points != null)
                {
                    foreach (var p in requestData.points)
                    {
                        double zVal = (p.Count > 2) ? p[2] : 0.0;
                        XYZ xyz = new XYZ(p[0], p[1], zVal);

                        if (cleanPts.Count > 0 && cleanPts.Last().DistanceTo(xyz) < 0.001) continue;
                        cleanPts.Add(xyz);
                    }
                }

                // Wrap check
                if (cleanPts.Count > 1 && cleanPts.Last().DistanceTo(cleanPts.First()) < 0.001)
                {
                    cleanPts.RemoveAt(cleanPts.Count - 1);
                }

                if (cleanPts.Count < 3) return ErrorResponse("At least 3 unique points required.", 400);

                // --- 2. VERIFICATION: Plane Check ---
                XYZ planeNormal;
                // Note: VerifyPlanarity must also be static now
                if (!VerifyPlanarity(cleanPts, out planeNormal))
                {
                    return ErrorResponse("Points are not coplanar (they do not lie on a flat plane).", 400);
                }

                // --- 3. Execute Transaction ---
                ElementId catId = new ElementId(BuiltInCategory.OST_GenericModel);
                foreach (Category cat in doc.Settings.Categories)
                {
                    if (string.Equals(cat.Name, requestData.category_name, StringComparison.OrdinalIgnoreCase))
                    {
                        catId = cat.Id;
                        break;
                    }
                }

                using (Transaction t = new Transaction(doc, "Create Extrusion"))
                {
                    t.Start();
                    try
                    {
                        CurveLoop loop = new CurveLoop();
                        for (int i = 0; i < cleanPts.Count; i++)
                        {
                            loop.Append(Line.CreateBound(cleanPts[i], cleanPts[(i + 1) % cleanPts.Count]));
                        }

                        if (!loop.IsOpen())
                        {
                            Solid solid = GeometryCreationUtilities.CreateExtrusionGeometry(
                                new List<CurveLoop> { loop },
                                planeNormal,
                                requestData.height.Value
                            );

                            DirectShape ds = DirectShape.CreateElement(doc, catId);
                            ds.SetShape(new List<GeometryObject> { solid });
                            ds.Name = "MCP Extrusion";

                            if (Math.Abs(requestData.base_offset) > 0.001)
                            {
                                ElementTransformUtils.MoveElement(doc, ds.Id, planeNormal * requestData.base_offset);
                            }

                            var resultData = new ExtrusionResult { id = ds.UniqueId, category = requestData.category_name };
                            t.Commit();

                            return JsonConvert.SerializeObject(new ApiResponse { status = 200, data = new { status = "success", element = resultData } });
                        }
                        else
                        {
                            throw new Exception("Loop is open. Check connectivity.");
                        }
                    }
                    catch (Exception txError)
                    {
                        t.RollBack();
                        throw txError;
                    }
                }
            }
            catch (Exception e)
            {
                return ErrorResponse(e.Message, 500);
            }
        }

        // --- Helper Methods (MUST BE STATIC TOO) ---

        // FIX: Added 'static'
        private static bool VerifyPlanarity(List<XYZ> points, out XYZ normal)
        {
            normal = XYZ.BasisZ;
            if (points.Count < 3) return false;

            XYZ v1 = points[1] - points[0];
            XYZ v2 = points[2] - points[0];
            normal = v1.CrossProduct(v2).Normalize();

            if (normal.IsZeroLength())
            {
                bool validNormalFound = false;
                for (int i = 2; i < points.Count; i++)
                {
                    v2 = points[i] - points[0];
                    normal = v1.CrossProduct(v2).Normalize();
                    if (!normal.IsZeroLength()) { validNormalFound = true; break; }
                }
                if (!validNormalFound) return false;
            }

            XYZ origin = points[0];
            foreach (XYZ pt in points)
            {
                XYZ v = pt - origin;
                if (Math.Abs(v.DotProduct(normal)) > 0.001) return false;
            }
            return true;
        }

        // FIX: Added 'static'
        private static string ErrorResponse(string msg, int code)
        {
            return JsonConvert.SerializeObject(new ApiResponse { error = msg, status = code });
        }

        public static string CreateFamilyExtrusion(Document doc, string jsonBody)
        {
            // 1. Parse Data
            var requestData = JsonConvert.DeserializeObject<ExtrusionRequest>(jsonBody);

            // --- DEFINE 'cleanPts' ---
            List<XYZ> cleanPts = new List<XYZ>();
            if (requestData.points != null)
            {
                foreach (var p in requestData.points)
                {
                    double zVal = (p.Count > 2) ? p[2] : 0.0;
                    XYZ xyz = new XYZ(p[0], p[1], zVal);

                    // De-duplicate points
                    if (cleanPts.Count > 0 && cleanPts.Last().DistanceTo(xyz) < 0.001) continue;
                    cleanPts.Add(xyz);
                }
            }

            // Wrap check (remove duplicate end point)
            if (cleanPts.Count > 1 && cleanPts.Last().DistanceTo(cleanPts.First()) < 0.001)
            {
                cleanPts.RemoveAt(cleanPts.Count - 1);
            }

            if (cleanPts.Count < 3) return ErrorResponse("At least 3 unique points required.", 400);

            // --- DEFINE 'planeNormal' ---
            XYZ planeNormal;
            if (!VerifyPlanarity(cleanPts, out planeNormal))
            {
                return ErrorResponse("Points are not coplanar.", 400);
            }

            // 2. Find Family Template
            string templatePath = "";
            try
            {
                // Try to get default path
                templatePath = doc.Application.FamilyTemplatePath;

                // If that is empty or invalid, try a hardcoded common path (Adjust for your Revit version!)
                if (string.IsNullOrEmpty(templatePath) || !System.IO.File.Exists(templatePath))
                {
                    // Example for Revit 2024 - You might need to change '2024' to your version
                    templatePath = @"C:\ProgramData\Autodesk\RVT 2026\Family Templates\English-Imperial\Generic Model.rft";
                }

                if (!System.IO.File.Exists(templatePath))
                {
                    return ErrorResponse($"Generic Model Template not found at: {templatePath}", 500);
                }
            }
            catch (Exception ex) { return ErrorResponse("Template Error: " + ex.Message, 500); }

            // 3. Create Family Document
            Document familyDoc = doc.Application.NewFamilyDocument(templatePath);

            using (Transaction tCtx = new Transaction(familyDoc, "Build Family"))
            {
                tCtx.Start();

                // 4. Setup Sketch Plane 
                // Create a plane in the family that aligns with the input points
                Plane geomPlane = Plane.CreateByNormalAndOrigin(planeNormal, cleanPts[0]);
                SketchPlane sketchPlane = SketchPlane.Create(familyDoc, geomPlane);

                // 5. Build CurveArrArray
                CurveArrArray curveArrArray = new CurveArrArray();
                CurveArray curveArray = new CurveArray();

                for (int i = 0; i < cleanPts.Count; i++)
                {
                    XYZ p1 = cleanPts[i];
                    XYZ p2 = cleanPts[(i + 1) % cleanPts.Count];
                    curveArray.Append(Line.CreateBound(p1, p2));
                }
                curveArrArray.Append(curveArray);

                // 6. Create the Extrusion
                familyDoc.FamilyCreate.NewExtrusion(
                    true, // IsSolid
                    curveArrArray,
                    sketchPlane,
                    requestData.height.Value
                );

                tCtx.Commit();
            }

            // ---------------------------------------------------------
            // 7. Load into Project (Universal "Save to Temp" Method)
            // ---------------------------------------------------------

            // Create a temporary file path
            string tempFamilyPath = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "TempMcpFamily_" + Guid.NewGuid() + ".rfa");

            // Save the in-memory family to disk
            familyDoc.SaveAs(tempFamilyPath);
            familyDoc.Close(false); // Close the memory copy

            // Load it back into the project from the disk
            Family family = null;
            doc.LoadFamily(tempFamilyPath, new FamilyLoadOptions(), out family);

            // Clean up: Delete the temp file
            try
            {
                System.IO.File.Delete(tempFamilyPath);
            }
            catch { /* Ignore cleanup errors */ }

            // 8. Place Instance
            string resultId = "";
            using (Transaction t = new Transaction(doc, "Place Family"))
            {
                t.Start();

                // Activate the family symbol (Type)
                FamilySymbol symbol = null;
                if (family != null)
                {
                    foreach (ElementId id in family.GetFamilySymbolIds())
                    {
                        symbol = doc.GetElement(id) as FamilySymbol;
                        if (!symbol.IsActive) symbol.Activate();
                        break;
                    }
                }

                if (symbol == null) return ErrorResponse("Could not find Family Symbol to place.", 500);

                // Place at (0,0,0) because the geometry coordinates inside the family match the project
                FamilyInstance instance = doc.Create.NewFamilyInstance(
                    XYZ.Zero,
                    symbol,
                    Autodesk.Revit.DB.Structure.StructuralType.NonStructural
                );

                resultId = instance.UniqueId;
                t.Commit();
            }

            // Success
            var resultData = new ExtrusionResult { id = resultId, category = requestData.category_name };
            return JsonConvert.SerializeObject(new ApiResponse { status = 200, data = new { status = "success", element = resultData } });
        }

        // --- REQUIRED HELPER CLASS ---
        // Paste this OUTSIDE the method, but inside the ModelingRoutes class (or same namespace)
        public class FamilyLoadOptions : IFamilyLoadOptions
        {
            public bool OnFamilyFound(bool familyInUse, out bool overwriteParameterValues)
            {
                overwriteParameterValues = true;
                return true;
            }
            public bool OnSharedFamilyFound(Family sharedFamily, bool familyInUse, out FamilySource source, out bool overwriteParameterValues)
            {
                source = FamilySource.Family;
                overwriteParameterValues = true;
                return true;
            }
        }

        
    }
}