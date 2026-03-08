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
        /// <summary>
        /// Create a U-shaped stair between two levels
        /// </summary>
        public static string CreateUShapedStair(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                
                string baseLevelName = data["base_level_name"]?.ToString();
                string topLevelName = data["top_level_name"]?.ToString();
                JArray startPointArr = (JArray)data["start_point"];
                double? widthOverride = data["width"]?.Value<double>();
                string stairTypeName = data["stair_type_name"]?.ToString();
                
                if (string.IsNullOrEmpty(baseLevelName) || string.IsNullOrEmpty(topLevelName) || startPointArr == null)
                    return JsonConvert.SerializeObject(new { error = "base_level_name, top_level_name, and start_point required" });

                // Get levels
                Level baseLevel = Utils.GetLevelByName(doc, baseLevelName);
                Level topLevel = Utils.GetLevelByName(doc, topLevelName);
                
                if (baseLevel == null) return JsonConvert.SerializeObject(new { error = $"Base level '{baseLevelName}' not found" });
                if (topLevel == null) return JsonConvert.SerializeObject(new { error = $"Top level '{topLevelName}' not found" });

                double baseElevation = baseLevel.Elevation;
                double topElevation = topLevel.Elevation;
                double height = topElevation - baseElevation;
                
                if (height <= 0)
                    return JsonConvert.SerializeObject(new { error = "Top level must be above base level" });

                // Start point
                double startX = (double)startPointArr[0];
                double startY = (double)startPointArr[1];
                
                // Default stair dimensions
                double stairWidth = widthOverride ?? 3.0; // 3 ft default width
                double treadDepth = 0.833; // 10" tread
                double riserHeight = 0.583; // 7" riser
                
                // Calculate number of risers and treads
                int riserCount = (int)Math.Ceiling(height / riserHeight);
                int treadsPerRun = riserCount / 2;
                double runLength = treadsPerRun * treadDepth;
                
                // Landing dimensions
                double landingLength = stairWidth;

                using (Transaction t = new Transaction(doc, "Create U-Shaped Stair"))
                {
                    t.Start();
                    
                    // Find stair type
                    StairsType stairType = null;
                    if (!string.IsNullOrEmpty(stairTypeName))
                    {
                        var types = new FilteredElementCollector(doc)
                            .OfClass(typeof(StairsType))
                            .Cast<StairsType>();
                        
                        stairType = types.FirstOrDefault(st => st.Name.IndexOf(stairTypeName, StringComparison.OrdinalIgnoreCase) >= 0);
                    }
                    
                    // Use default if not found
                    if (stairType == null)
                    {
                        stairType = new FilteredElementCollector(doc)
                            .OfClass(typeof(StairsType))
                            .Cast<StairsType>()
                            .FirstOrDefault();
                    }
                    
                    if (stairType == null)
                    {
                        t.RollBack();
                        return JsonConvert.SerializeObject(new { error = "No stair types found in project" });
                    }

                    try
                    {
                        // Create stairs using sketch-based approach
                        // Create a new stairs element
                        ElementId stairsId = Stairs.Create(doc, stairType.Id, baseLevel.Id, topLevel.Id);
                        Stairs stairs = doc.GetElement(stairsId) as Stairs;
                        
                        if (stairs == null)
                        {
                            t.RollBack();
                            return JsonConvert.SerializeObject(new { error = "Failed to create stairs element" });
                        }

                        // Create the stairs sketch
                        CurveLoop footprint = new CurveLoop();
                        
                        // First run
                        XYZ p1 = new XYZ(startX, startY, baseElevation);
                        XYZ p2 = new XYZ(startX + runLength, startY, baseElevation);
                        XYZ p3 = new XYZ(startX + runLength + landingLength, startY, baseElevation);
                        XYZ p4 = new XYZ(startX + runLength + landingLength, startY + stairWidth, baseElevation);
                        XYZ p5 = new XYZ(startX + runLength, startY + stairWidth, baseElevation);
                        XYZ p6 = new XYZ(startX, startY + stairWidth, baseElevation);
                        
                        // Create boundary curves for U-shape
                        Line line1 = Line.CreateBound(p1, p2);
                        Line line2 = Line.CreateBound(p2, p3);
                        Line line3 = Line.CreateBound(p3, p4);
                        Line line4 = Line.CreateBound(p4, p5);
                        Line line5 = Line.CreateBound(p5, p6);
                        Line line6 = Line.CreateBound(p6, p1);
                        
                        footprint.Append(line1);
                        footprint.Append(line2);
                        footprint.Append(line3);
                        footprint.Append(line4);
                        footprint.Append(line5);
                        footprint.Append(line6);
                        
                        // Create stairs run
                        StairsRun run1 = StairsRun.Create(doc, stairs, p1, p2, baseLevel.Elevation);
                        StairsRun run2 = StairsRun.Create(doc, stairs, p5, p6, baseLevel.Elevation);
                        
                        // Create landing
                        XYZ landingCenter = new XYZ(startX + runLength + landingLength/2, startY + stairWidth/2, baseElevation);
                        StairsLanding landing = StairsLanding.Create(doc, stairs, line3, line4);
                        
                        t.Commit();
                        
                        return JsonConvert.SerializeObject(new
                        {
                            status = "success",
                            id = Utils.GetSafeId(stairs),
                            name = stairs.Name,
                            risers = riserCount,
                            width = stairWidth,
                            message = "U-shaped stair created"
                        });
                    }
                    catch (Exception innerEx)
                    {
                        t.RollBack();
                        
                        // Fallback: Create simple ramp-like element as representation
                        return JsonConvert.SerializeObject(new
                        {
                            status = "error",
                            message = $"Stair creation failed: {innerEx.Message}",
                            suggestion = "Try creating stairs manually or ensure stair family is loaded"
                        });
                    }
                }
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }
        
        /// <summary>
        /// List all stair types in the project
        /// </summary>
        public static string ListStairTypes(Document doc)
        {
            try
            {
                var types = new FilteredElementCollector(doc)
                    .OfClass(typeof(StairsType))
                    .Cast<StairsType>()
                    .Select(st => new
                    {
                        name = st.Name,
                        id = Utils.GetSafeId(st)
                    })
                    .ToList();
                
                return JsonConvert.SerializeObject(types);
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }
        
        /// <summary>
        /// List all stairs in the project
        /// </summary>
        public static string ListStairs(Document doc)
        {
            try
            {
                var stairs = new FilteredElementCollector(doc)
                    .OfClass(typeof(Stairs))
                    .Cast<Stairs>()
                    .Select(s => new
                    {
                        name = s.Name,
                        id = Utils.GetSafeId(s),
                        base_level = doc.GetElement(s.BaseLevelId)?.Name,
                        top_level = doc.GetElement(s.TopLevelId)?.Name,
                        height = s.Height,
                        runs = s.GetStairsRuns().Count,
                        landings = s.GetStairsLandings().Count
                    })
                    .ToList();
                
                return JsonConvert.SerializeObject(stairs);
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }
    }
}
