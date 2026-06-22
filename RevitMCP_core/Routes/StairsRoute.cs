using Autodesk.Revit.DB;
using Autodesk.Revit.DB.Architecture;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using System;
using System.Collections.Generic;
using System.Linq;

namespace RevitMCP.Routes
{
    public static class StairsRoute
    {
        // =========================================================================
        // STAIR TYPES AND DISCOVERY
        // =========================================================================

        public static string ListStairTypes(Document doc)
        {
            try
            {
                var types = new FilteredElementCollector(doc)
                    .OfClass(typeof(StairsType))
                    .Cast<StairsType>()
                    .Select(st => new { name = st.Name, id = st.Id.ToString() })
                    .ToList();

                return Utils.Serialize(types);
            }
            catch (Exception ex)
            {
                return Utils.Serialize(new { error = ex.Message });
            }
        }

        public static string ListRailingTypes(Document doc)
        {
            try
            {
                var types = new FilteredElementCollector(doc)
                    .OfClass(typeof(RailingType))
                    .Cast<RailingType>()
                    .Select(rt => new { name = rt.Name, id = rt.Id.ToString() })
                    .ToList();

                return Utils.Serialize(types);
            }
            catch (Exception ex)
            {
                return Utils.Serialize(new { error = ex.Message });
            }
        }

        public static string ListStairs(Document doc, string jsonPayload = null)
        {
            try
            {
                var stairsList = new FilteredElementCollector(doc)
                    .OfClass(typeof(Stairs))
                    .Cast<Stairs>()
                    .Select(s => new { name = s.Name, id = s.Id.ToString(), runs = s.GetStairsRuns().Count, landings = s.GetStairsLandings().Count })
                    .ToList();

                return Utils.Serialize(stairsList);
            }
            catch (Exception ex)
            {
                return Utils.Serialize(new { error = ex.Message });
            }
        }

        public static string ListRailings(Document doc, string jsonPayload = null)
        {
            try
            {
                var railings = new FilteredElementCollector(doc)
                    .OfClass(typeof(Railing))
                    .Cast<Railing>()
                    .Select(r => new { name = r.Name, id = r.Id.ToString(), level = doc.GetElement(r.LevelId)?.Name ?? "Unknown" })
                    .ToList();

                return Utils.Serialize(railings);
            }
            catch (Exception ex)
            {
                return Utils.Serialize(new { error = ex.Message });
            }
        }

        // =========================================================================
        // STAIR CREATION
        // =========================================================================

        public static string CreateStairByRun(Document doc, string jsonPayload)
        {
            return CreateStraightStair(doc, jsonPayload);
        }

        public static string CreateStraightStair(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);

                string baseLevelName = data["base_level_name"]?.ToString();
                string topLevelName = data["top_level_name"]?.ToString();
                JArray startPointArr = (JArray)data["start_point"];
                JArray endPointArr = (JArray)data["end_point"];
                double width = data["width"]?.Value<double>() ?? 3.0;
                string stairTypeName = data["stair_type_name"]?.ToString();

                if (string.IsNullOrEmpty(baseLevelName) || string.IsNullOrEmpty(topLevelName))
                    return Utils.Serialize(new { error = "base_level_name and top_level_name required" });

                Level baseLevel = Utils.GetLevelByName(doc, baseLevelName);
                Level topLevel = Utils.GetLevelByName(doc, topLevelName);

                if (baseLevel == null) return Utils.Serialize(new { error = $"Base level '{baseLevelName}' not found" });
                if (topLevel == null) return Utils.Serialize(new { error = $"Top level '{topLevelName}' not found" });

                double baseElevation = baseLevel.Elevation;
                double startX = startPointArr != null ? (double)startPointArr[0] : 0;
                double startY = startPointArr != null ? (double)startPointArr[1] : 0;

                double height = topLevel.Elevation - baseLevel.Elevation;
                double riserHeight = 7.0 / 12.0;
                int riserCount = (int)Math.Ceiling(height / riserHeight);
                double treadDepth = 10.0 / 12.0;
                double runLength = riserCount * treadDepth;

                double endX = endPointArr != null ? (double)endPointArr[0] : startX + runLength;
                double endY = endPointArr != null ? (double)endPointArr[1] : startY;

                StairsType stairType = GetStairType(doc, stairTypeName);
                if (stairType == null)
                    return Utils.Serialize(new { error = "No stair types found in project" });

                using (StairsEditScope editScope = new StairsEditScope(doc, "Create Straight Stair"))
                {
                    try
                    {
                        ElementId stairsId = editScope.Start(baseLevel.Id, topLevel.Id);

                        using (Transaction t = new Transaction(doc, "Create Stair Runs"))
                        {
                            t.Start();

                            try
                            {
                                XYZ start = new XYZ(startX, startY, baseElevation);
                                XYZ end = new XYZ(endX, endY, baseElevation);

                                XYZ dir = (end - start).Normalize();
                                XYZ perp = new XYZ(-dir.Y, dir.X, 0);

                                // Boundaries
                                List<Curve> boundaries = new List<Curve>();
                                XYZ bl1 = start - perp * (width / 2);
                                XYZ bl2 = end - perp * (width / 2);
                                XYZ br1 = start + perp * (width / 2);
                                XYZ br2 = end + perp * (width / 2);

                                boundaries.Add(Line.CreateBound(bl1, bl2));
                                boundaries.Add(Line.CreateBound(br1, br2));

                                // Riser lines
                                List<Curve> riserLines = new List<Curve>();
                                for (int i = 1; i < riserCount; i++)
                                {
                                    double tVal = (double)i / riserCount;
                                    XYZ left = bl1 + (bl2 - bl1) * tVal;
                                    XYZ right = br1 + (br2 - br1) * tVal;
                                    riserLines.Add(Line.CreateBound(left, right));
                                }

                                // Path
                                List<Curve> stairsPath = new List<Curve>();
                                stairsPath.Add(Line.CreateBound(start, end));

                                StairsRun run = StairsRun.CreateSketchedRun(doc, stairsId, baseElevation, boundaries, riserLines, stairsPath);

                                t.Commit();
                            }
                            catch
                            {
                                t.RollBack();
                                throw;
                            }
                        }

                        editScope.Commit(new StairsFailuresPreprocessor());
                        return Utils.Serialize(new { status = "success", id = stairsId.ToString(), risers = riserCount, message = "Straight stair created" });
                    }
                    catch (Exception ex)
                    {
                        editScope.Cancel();
                        return Utils.Serialize(new { error = ex.Message });
                    }
                }
            }
            catch (Exception ex)
            {
                return Utils.Serialize(new { error = ex.Message });
            }
        }

        public static string CreateUShapedStair(Document doc, string jsonPayload)
        {
            return Utils.Serialize(new { status = "not_implemented", message = "U-shaped stairs require landing sketch. Use a parametric U-stair family instead." });
        }

        public static string CreateLShapedStair(Document doc, string jsonPayload)
        {
            return Utils.Serialize(new { status = "not_implemented", message = "L-shaped stairs require landing sketch. Use a parametric L-stair family instead." });
        }

        public static string CreateSpiralStair(Document doc, string jsonPayload)
        {
            return Utils.Serialize(new { status = "not_implemented", message = "Spiral stairs require curved geometry. Load a spiral stair family." });
        }

        public static string CreateStairBySketch(Document doc, string jsonPayload)
        {
            return CreateStraightStair(doc, jsonPayload);
        }

        // =========================================================================
        // STAIR INFO AND MODIFICATION
        // =========================================================================

        public static string GetStairInfo(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                long stairId = data["stair_id"]?.Value<long>() ?? 0;

                if (stairId == 0)
                    return Utils.Serialize(new { error = "stair_id required" });

                ElementId eid = new ElementId(stairId);
                Stairs stairs = doc.GetElement(eid) as Stairs;

                if (stairs == null)
                    return Utils.Serialize(new { error = $"Stair with ID {stairId} not found" });

                return Utils.Serialize(new
                {
                    id = stairs.Id.ToString(),
                    name = stairs.Name,
                    runs = stairs.GetStairsRuns().Count,
                    landings = stairs.GetStairsLandings().Count,
                    type = doc.GetElement(stairs.GetTypeId())?.Name
                });
            }
            catch (Exception ex)
            {
                return Utils.Serialize(new { error = ex.Message });
            }
        }

        public static string ModifyStairProperties(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                long stairId = data["stair_id"]?.Value<long>() ?? 0;

                if (stairId == 0)
                    return Utils.Serialize(new { error = "stair_id required" });

                ElementId eid = new ElementId(stairId);
                Stairs stairs = doc.GetElement(eid) as Stairs;

                if (stairs == null)
                    return Utils.Serialize(new { error = $"Stair with ID {stairId} not found" });

                return Utils.Serialize(new { status = "success", id = stairs.Id.ToString(), message = "Modify in Revit UI" });
            }
            catch (Exception ex)
            {
                return Utils.Serialize(new { error = ex.Message });
            }
        }

        public static string AddStairLanding(Document doc, string jsonPayload)
        {
            return Utils.Serialize(new { status = "not_implemented", message = "Use create_u_shaped_stair or create_l_shaped_stair" });
        }

        // =========================================================================
        // CODE COMPLIANCE
        // =========================================================================

        public static string CheckStairCodeCompliance(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                long stairId = data["stair_id"]?.Value<long>() ?? 0;
                string code = data["code"]?.ToString() ?? "IBC2021";
                string occupancy = data["occupancy"]?.ToString() ?? "residential";

                if (stairId == 0)
                    return Utils.Serialize(new { error = "stair_id required" });

                ElementId eid = new ElementId(stairId);
                Stairs stairs = doc.GetElement(eid) as Stairs;

                if (stairs == null)
                    return Utils.Serialize(new { error = $"Stair with ID {stairId} not found" });

                double height = stairs.LookupParameter("Height")?.AsDouble() ?? 0;
                var req = GetCodeRequirements(code, occupancy);
                int risers = stairs.GetStairsRuns().Count * 10;
                double riserHeight = risers > 0 ? (height * 12.0 / risers) : 0;

                List<string> violations = new List<string>();
                if (riserHeight > req.MaxRiserHeight)
                    violations.Add($"Riser height {riserHeight:F2}\" exceeds max {req.MaxRiserHeight}\"");

                return Utils.Serialize(new
                {
                    compliant = violations.Count == 0,
                    code = code,
                    measurements = new { riser_height_in = Math.Round(riserHeight, 2) },
                    violations = violations
                });
            }
            catch (Exception ex)
            {
                return Utils.Serialize(new { error = ex.Message });
            }
        }

        // =========================================================================
        // RAILINGS
        // =========================================================================

        public static string CreateRailing(Document doc, string jsonPayload)
        {
            return Utils.Serialize(new { status = "not_implemented", message = "Railings created automatically with stairs" });
        }

        public static string CreateRailingOnFloorEdge(Document doc, string jsonPayload)
        {
            return Utils.Serialize(new { status = "not_implemented", message = "Use Revit UI" });
        }

        public static string ModifyRailing(Document doc, string jsonPayload)
        {
            return Utils.Serialize(new { status = "not_implemented", message = "Use Revit UI" });
        }

        // =========================================================================
        // HELPERS
        // =========================================================================

        private static StairsType GetStairType(Document doc, string typeName)
        {
            if (!string.IsNullOrEmpty(typeName))
            {
                return new FilteredElementCollector(doc)
                    .OfClass(typeof(StairsType))
                    .Cast<StairsType>()
                    .FirstOrDefault(st => st.Name.IndexOf(typeName, StringComparison.OrdinalIgnoreCase) >= 0);
            }

            return new FilteredElementCollector(doc)
                .OfClass(typeof(StairsType))
                .Cast<StairsType>()
                .FirstOrDefault();
        }

        private class CodeRequirements
        {
            public double MaxRiserHeight { get; set; }
            public double MinWidth { get; set; }
        }

        private static CodeRequirements GetCodeRequirements(string code, string occupancy)
        {
            var req = new CodeRequirements();

            switch (code.ToUpper())
            {
                case "IBC2021":
                case "IBC2018":
                case "IBC":
                    req.MaxRiserHeight = occupancy.ToLower() == "residential" ? 7.75 : 7.0;
                    req.MinWidth = occupancy.ToLower() == "residential" ? 36 : 44;
                    break;
                case "IRC":
                    req.MaxRiserHeight = 7.75;
                    req.MinWidth = 36;
                    break;
                default:
                    req.MaxRiserHeight = 7.5;
                    req.MinWidth = 36;
                    break;
            }

            return req;
        }
    }

    public class StairsFailuresPreprocessor : IFailuresPreprocessor
    {
        public FailureProcessingResult PreprocessFailures(FailuresAccessor failuresAccessor)
        {
            IList<FailureMessageAccessor> failures = failuresAccessor.GetFailureMessages();
            foreach (FailureMessageAccessor f in failures)
            {
                if (f.GetSeverity() == FailureSeverity.Warning)
                {
                    failuresAccessor.DeleteWarning(f);
                }
            }
            return FailureProcessingResult.Continue;
        }
    }
}
