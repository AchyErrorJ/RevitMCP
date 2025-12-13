using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using View = Autodesk.Revit.DB.View;

namespace RevitMCP.Routes
{
    public static class AnnotationsRoute
    {
        // ---- ROUTE: Create Dimension (Centerlines) ----
        public static string CreateDimension(Document doc, string jsonPayload)
        {
            return CreateDimensionLogic(doc, jsonPayload);
        }

        private static string CreateDimensionLogic(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                JArray elementIdsArr = data["element_ids"] as JArray;
                JArray startArr = data["start_point"] as JArray;
                JArray endArr = data["end_point"] as JArray;
                string viewIdStr = data["view_id"]?.ToString();

                if (elementIdsArr == null || elementIdsArr.Count < 2)
                    return JsonConvert.SerializeObject(new { error = "At least 2 elements required" });
                if (startArr == null || endArr == null)
                    return JsonConvert.SerializeObject(new { error = "Dimension line points required" });

                // 1. Get View
                View targetView = doc.ActiveView;
                if (!string.IsNullOrEmpty(viewIdStr))
                {
                    Element v = doc.GetElement(ParseId(viewIdStr));
                    if (v is View view) targetView = view;
                }

                // 2. Create Line
                XYZ p1 = new XYZ((double)startArr[0], (double)startArr[1], (double)startArr[2]);
                XYZ p2 = new XYZ((double)endArr[0], (double)endArr[1], (double)endArr[2]);
                Line line = Line.CreateBound(p1, p2);
                XYZ lineDir = (p2 - p1).Normalize();

                using (Transaction t = new Transaction(doc, "Create Dimension C#"))
                {
                    t.Start();
                    doc.Regenerate();

                    ReferenceArray refArray = new ReferenceArray();
                    List<string> errors = new List<string>();
                    int addedCount = 0;

                    foreach (JToken token in elementIdsArr)
                    {
                        string idStr = token.ToString();
                        Element el = doc.GetElement(ParseId(idStr));
                        if (el == null)
                        {
                            errors.Add($"ID {idStr}: Not found");
                            continue;
                        }

                        Reference refFound = null;

                        // -- Strategy A: Grids --
                        if (el is Grid)
                        {
                            refFound = new Reference(el);
                        }
                        // -- Strategy B: Walls --
                        else if (el is Wall wall)
                        {
                            if (wall.Location is LocationCurve locCurve && locCurve.Curve != null)
                                refFound = locCurve.Curve.Reference;

                            if (refFound == null)
                            {
                                // Fallback to face
                                Options opt = new Options();
                                opt.ComputeReferences = true;
                                opt.IncludeNonVisibleObjects = true;
                                opt.View = targetView;
                                GeometryElement geom = wall.get_Geometry(opt);
                                if (geom != null)
                                {
                                    foreach (GeometryObject obj in geom)
                                    {
                                        if (obj is Solid solid)
                                        {
                                            foreach (Face face in solid.Faces)
                                            {
                                                if (face is PlanarFace pf)
                                                {
                                                    double dot = pf.FaceNormal.DotProduct(lineDir);
                                                    if (Math.Abs(Math.Abs(dot) - 1.0) < 0.01)
                                                    {
                                                        refFound = face.Reference;
                                                        if (refFound != null) break;
                                                    }
                                                }
                                            }
                                        }
                                        if (refFound != null) break;
                                    }
                                }
                            }
                        }
                        // -- Strategy C: Model Lines / Separation Lines (NEW) --
                        else if (el is ModelCurve modelCurve)
                        {
                            // Room Separation lines store their reference on the GeometryCurve
                            if (modelCurve.GeometryCurve != null)
                            {
                                refFound = modelCurve.GeometryCurve.Reference;
                            }
                        }
                        // -- Strategy D: Family Instances --
                        else if (el is FamilyInstance fi)
                        {
                            try
                            {
                                var refs = fi.GetReferences(FamilyInstanceReferenceType.CenterLeftRight);
                                if (refs.Count > 0) refFound = refs[0];
                                if (refFound == null)
                                {
                                    refs = fi.GetReferences(FamilyInstanceReferenceType.CenterFrontBack);
                                    if (refs.Count > 0) refFound = refs[0];
                                }
                            }
                            catch { }
                        }

                        if (refFound != null)
                        {
                            refArray.Append(refFound);
                            addedCount++;
                        }
                        else
                        {
                            errors.Add($"ID {idStr}: No valid reference found (Category: {el.Category?.Name})");
                        }
                    }

                    if (refArray.Size < 2)
                    {
                        t.RollBack();
                        return JsonConvert.SerializeObject(new
                        {
                            error = $"Found {addedCount} valid references. Need at least 2.",
                            details = errors
                        });
                    }

                    Dimension dim = doc.Create.NewDimension(targetView, line, refArray);
                    string valString = dim.ValueString;
                    string dimId = Utils.GetSafeId(dim);

                    t.Commit();
                    return JsonConvert.SerializeObject(new { status = "success", dimension = new { id = dimId, value_string = valString } });
                }
            }
            catch (Exception ex) { return JsonConvert.SerializeObject(new { error = ex.Message, traceback = ex.StackTrace }); }
        }

        // (Keep CreateTextNote and CreateTag methods from previous version here...)
        // To ensure the file is complete, please assume the Text/Tag methods follow below as written previously
        // or I can regenerate the full file if you prefer.
        // ---- ROUTE: Create Text Note (Single) ----
        public static string CreateTextNote(Document doc, string jsonPayload)
        {
            JObject data = JObject.Parse(jsonPayload);
            JArray batch = new JArray();
            batch.Add(data);
            return CreateTextNotesBatch(doc, batch.ToString());
        }

        // ---- ROUTE: Create Text Notes Batch ----
        public static string CreateTextNotesBatch(Document doc, string jsonPayload)
        {
            try
            {
                JArray items = JArray.Parse(jsonPayload);
                var results = new List<object>();
                ElementId textTypeId = doc.GetDefaultElementTypeId(ElementTypeGroup.TextNoteType);

                using (Transaction t = new Transaction(doc, "Batch Text Notes C#"))
                {
                    t.Start();
                    int index = 0;
                    foreach (JToken item in items)
                    {
                        try
                        {
                            string text = item["text"]?.ToString();
                            // FIX: Safe cast
                            JArray ptArr = item["point"] as JArray;
                            string viewIdStr = item["view_id"]?.ToString();

                            View targetView = doc.ActiveView;
                            if (!string.IsNullOrEmpty(viewIdStr))
                            {
                                Element v = doc.GetElement(ParseId(viewIdStr));
                                if (v is View view) targetView = view;
                            }

                            if (ptArr == null) { results.Add(new { index = index++, status = "error", msg = "Point required" }); continue; }

                            XYZ point = new XYZ((double)ptArr[0], (double)ptArr[1], (double)ptArr[2]);
                            TextNote note = TextNote.Create(doc, targetView.Id, point, text, textTypeId);

                            results.Add(new { index = index++, status = "success", id = Utils.GetSafeId(note) });
                        }
                        catch (Exception ex) { results.Add(new { index = index++, status = "error", msg = ex.Message }); }
                    }
                    t.Commit();
                }
                return JsonConvert.SerializeObject(new { status = "batch_complete", results });
            }
            catch (Exception ex) { return JsonConvert.SerializeObject(new { error = ex.Message }); }
        }

        private static string CreateTagInternal(Document doc, View view, ElementId elemId, TagOrientation orientation)
        {
            try
            {
                Element targetElement = doc.GetElement(elemId);
                if (targetElement == null) return null;

                // 1. Calculate Tag Location
                // Try View-specific BBox first
                BoundingBoxXYZ bbox = targetElement.get_BoundingBox(view);

                // Fallback to Model BBox if view BBox is null (common for some categories)
                if (bbox == null) bbox = targetElement.get_BoundingBox(null);
                if (bbox == null) return null; // Cannot determine location

                XYZ center = (bbox.Min + bbox.Max) / 2.0;

                // 2. Create Tag (Modern API Only)
                Reference refElem = new Reference(targetElement);

                // Signature for Revit 2018+
                // Create(Document, ElementId ViewId, Reference, bool AddLeader, TagMode, TagOrientation, XYZ Point)
                IndependentTag newTag = IndependentTag.Create(
                    doc,
                    view.Id,
                    refElem,
                    false, // No Leader
                    TagMode.TM_ADDBY_CATEGORY,
                    orientation,
                    center
                );

                return newTag.Id.ToString();
            }
            catch (Exception)
            {
                return null; // Skip failed items in batch
            }
        }

        // --------------------------------------------------------
        // ROUTE: Create Tags Batch
        // --------------------------------------------------------
        public static string CreateTagsBatch(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string viewIdStr = data["view_id"]?.ToString();
                JToken elemIdsToken = data["element_ids"];
                string orientStr = data["tag_orientation"]?.ToString();

                if (string.IsNullOrEmpty(viewIdStr) || elemIdsToken == null)
                    return JsonConvert.SerializeObject(new { error = "view_id and element_ids required" });

                // Use internal ParseId helper
                ElementId viewId = ParseId(viewIdStr);
                View view = doc.GetElement(viewId) as View;
                if (view == null) return JsonConvert.SerializeObject(new { error = "View not found" });

                TagOrientation orientation = ParseOrientation(orientStr);
                List<string> createdIds = new List<string>();
                List<string> failedIds = new List<string>();

                using (Transaction t = new Transaction(doc, "Batch Tag MCP"))
                {
                    t.Start();

                    foreach (JToken tkn in elemIdsToken)
                    {
                        string eidStr = tkn.ToString();
                        ElementId eid = ParseId(eidStr);

                        string newTagId = CreateTagInternal(doc, view, eid, orientation);

                        if (newTagId != null) createdIds.Add(newTagId);
                        else failedIds.Add(eidStr);
                    }

                    t.Commit();
                }

                return JsonConvert.SerializeObject(new
                {
                    status = "batch_complete",
                    created_count = createdIds.Count,
                    failed_count = failedIds.Count,
                    created_ids = createdIds
                });
            }
            catch (Exception ex) { return JsonConvert.SerializeObject(new { error = ex.Message }); }
        }

        // --------------------------------------------------------
        // ROUTE: Create Single Tag (Wrapper)
        // --------------------------------------------------------
        public static string CreateTag(Document doc, string jsonPayload)
        {
            // Simply wraps the single request into a batch format logic
            // or reuses the Internal logic directly
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string viewIdStr = data["view_id"]?.ToString();
                string elemIdStr = data["element_id"]?.ToString();
                string orientStr = data["tag_orientation"]?.ToString();

                ElementId viewId = ParseId(viewIdStr);
                ElementId elemId = ParseId(elemIdStr);
                View view = doc.GetElement(viewId) as View;

                if (view == null) return JsonConvert.SerializeObject(new { error = "View not found" });

                string createdId = null;
                using (Transaction t = new Transaction(doc, "Create Tag MCP"))
                {
                    t.Start();
                    createdId = CreateTagInternal(doc, view, elemId, ParseOrientation(orientStr));
                    t.Commit();
                }

                if (createdId != null) return JsonConvert.SerializeObject(new { status = "success", id = createdId });
                return JsonConvert.SerializeObject(new { error = "Failed to create tag" });
            }
            catch (Exception ex) { return JsonConvert.SerializeObject(new { error = ex.Message }); }
        }

        // --------------------------------------------------------
        // HELPERS
        // --------------------------------------------------------
        private static ElementId ParseId(string idStr)
        {
            if (string.IsNullOrEmpty(idStr)) return ElementId.InvalidElementId;

#if R2024_OR_GREATER
            if (long.TryParse(idStr, out long id)) return new ElementId(id);
#else
            if (int.TryParse(idStr, out int id)) return new ElementId(id);
#endif
            return ElementId.InvalidElementId;
        }

        private static TagOrientation ParseOrientation(string orientation)
        {
            if (string.IsNullOrEmpty(orientation)) return TagOrientation.Horizontal;
            return orientation.ToLower() == "vertical" ? TagOrientation.Vertical : TagOrientation.Horizontal;
        }
    }
}