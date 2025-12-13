using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace RevitMCP.Routes
{
    public static class SheetsRoute
    {
        public static string ListSheets(Document doc)
        {
            try
            {
                var sheets = new FilteredElementCollector(doc).OfClass(typeof(ViewSheet)).ToElements();
                var data = sheets.Select(s => new
                {
                    name = s.Name,
                    number = ((ViewSheet)s).SheetNumber,
                    id = Utils.GetSafeId(s)
                }).OrderBy(x => x.number).ToList();

                return JsonConvert.SerializeObject(data);
            }
            catch (Exception ex) { return JsonConvert.SerializeObject(new { error = ex.Message }); }
        }

        public static string CreateSheetsBatch(Document doc, string jsonPayload)
        {
            try
            {
                JToken token = JToken.Parse(jsonPayload);
                JArray items = token is JArray ? (JArray)token : new JArray(token);

                var results = new List<object>();
                ElementId tbId = ElementId.InvalidElementId;
                var tbCollector = new FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_TitleBlocks).WhereElementIsElementType();
                if (tbCollector.GetElementCount() > 0) tbId = tbCollector.FirstElement().Id;

                using (Transaction t = new Transaction(doc, "Batch Sheets C#"))
                {
                    t.Start();
                    int index = 0;
                    foreach (JToken item in items)
                    {
                        try
                        {
                            string name = item["name"]?.ToString();
                            string number = item["number"]?.ToString();
                            string tbName = item["titleblock"]?.ToString();

                            ElementId currentTbId = tbId;
                            if (!string.IsNullOrEmpty(tbName))
                            {
                                var specificTb = tbCollector.FirstOrDefault(x => x.Name == tbName || (x as FamilySymbol)?.FamilyName == tbName);
                                if (specificTb != null) currentTbId = specificTb.Id;
                            }

                            if (currentTbId == ElementId.InvalidElementId)
                            {
                                results.Add(new { index = index++, status = "error", msg = "No Titleblock found" });
                                continue;
                            }

                            ViewSheet sheet = ViewSheet.Create(doc, currentTbId);
                            if (!string.IsNullOrEmpty(name)) sheet.Name = name;
                            if (!string.IsNullOrEmpty(number)) sheet.SheetNumber = number;

                            results.Add(new { index = index++, status = "success", id = Utils.GetSafeId(sheet) });
                        }
                        catch (Exception ex) { results.Add(new { index = index++, status = "error", msg = ex.Message }); }
                    }
                    t.Commit();
                }
                return JsonConvert.SerializeObject(new { status = "batch_complete", results });
            }
            catch (Exception ex) { return JsonConvert.SerializeObject(new { error = ex.Message }); }
        }

        public static string PlaceViewsBatch(Document doc, string jsonPayload)
        {
            try
            {
                JToken token = JToken.Parse(jsonPayload);
                JArray items = token is JArray ? (JArray)token : new JArray(token);
                var results = new List<object>();

                using (Transaction t = new Transaction(doc, "Place Views C#"))
                {
                    t.Start();

                    // Group views by sheet for smart placement
                    var viewsBySheet = new Dictionary<string, List<(int index, JToken item)>>();
                    int itemIndex = 0;
                    foreach (JToken item in items)
                    {
                        string sid = item["sheet_id"]?.ToString();
                        if (sid == null) continue;

                        if (!viewsBySheet.ContainsKey(sid))
                            viewsBySheet[sid] = new List<(int, JToken)>();

                        viewsBySheet[sid].Add((itemIndex++, item));
                    }

                    // Process each sheet
                    foreach (var sheetGroup in viewsBySheet)
                    {
                        string sheetId = sheetGroup.Key;
                        var sheetViews = sheetGroup.Value;

                        // Get sheet
                        Element sheet = doc.GetElement(ParseId(sheetId));
                        if (sheet == null || !(sheet is ViewSheet viewSheet))
                        {
                            foreach (var (idx, _) in sheetViews)
                                results.Add(new { index = idx, status = "error", msg = "Sheet not found" });
                            continue;
                        }

                        // Calculate placement area
                        var placementArea = GetTitleBlockPlacementArea(doc, viewSheet);

                        // Arrange views in grid
                        var positions = CalculateGridPositions(sheetViews.Count, placementArea);

                        // Place each view
                        for (int i = 0; i < sheetViews.Count; i++)
                        {
                            var (idx, item) = sheetViews[i];
                            try
                            {
                                string vid = item["view_id"]?.ToString();
                                Element view = doc.GetElement(ParseId(vid));

                                if (view == null)
                                {
                                    results.Add(new { index = idx, status = "error", msg = "View not found" });
                                    continue;
                                }

                                // Use custom point if provided, otherwise use calculated grid position
                                XYZ location = positions[i];
                                JArray customPoint = (JArray)item["point"];
                                if (customPoint != null && customPoint.Count >= 2)
                                {
                                    location = new XYZ((double)customPoint[0], (double)customPoint[1], 0);
                                }

                                if (Viewport.CanAddViewToSheet(doc, sheet.Id, view.Id))
                                {
                                    Viewport vp = Viewport.Create(doc, sheet.Id, view.Id, location);
                                    results.Add(new { index = idx, status = "success", id = Utils.GetSafeId(vp) });
                                }
                                else
                                {
                                    results.Add(new { index = idx, status = "error", msg = "Cannot add view (Already placed?)" });
                                }
                            }
                            catch (Exception ex)
                            {
                                results.Add(new { index = idx, status = "error", msg = ex.Message });
                            }
                        }
                    }

                    t.Commit();
                }
                return JsonConvert.SerializeObject(new { status = "batch_complete", results });
            }
            catch (Exception ex) { return JsonConvert.SerializeObject(new { error = ex.Message }); }
        }

        private static BoundingBoxXY GetTitleBlockPlacementArea(Document doc, ViewSheet sheet)
        {
            try
            {
                // Get sheet bounds
                BoundingBoxUV sheetBounds = sheet.Outline;

                // Get title block
                var titleBlocks = new FilteredElementCollector(doc, sheet.Id)
                    .OfCategory(BuiltInCategory.OST_TitleBlocks)
                    .ToElements();

                if (titleBlocks.Count > 0)
                {
                    var titleBlock = titleBlocks.First();
                    var bb = titleBlock.get_BoundingBox(sheet);

                    if (bb != null)
                    {
                        double marginLeft = 0.5;
                        double marginTop = 0.5;
                        double marginRight = 0.5;
                        double marginBottom = 0.5;

                        double sheetWidth = sheetBounds.Max.U - sheetBounds.Min.U;
                        double sheetHeight = sheetBounds.Max.V - sheetBounds.Min.V;
                        double titleBlockHeight = bb.Max.Y - bb.Min.Y;

                        return new BoundingBoxXY
                        {
                            Min = new XYZ(marginLeft, titleBlockHeight + marginBottom, 0),
                            Max = new XYZ(sheetWidth - marginRight, sheetHeight - marginTop, 0)
                        };
                    }
                }

                return new BoundingBoxXY
                {
                    Min = new XYZ(0.5, 1.0, 0),
                    Max = new XYZ(sheetBounds.Max.U - 0.5, sheetBounds.Max.V - 0.5, 0)
                };
            }
            catch
            {
                return new BoundingBoxXY
                {
                    Min = new XYZ(0.5, 1.0, 0),
                    Max = new XYZ(2.5, 1.5, 0)
                };
            }
        }

        private static List<XYZ> CalculateGridPositions(int viewCount, BoundingBoxXY area)
        {
            var positions = new List<XYZ>();
            if (viewCount == 0) return positions;

            double width = area.Max.X - area.Min.X;
            double height = area.Max.Y - area.Min.Y;

            int columns = (int)Math.Ceiling(Math.Sqrt(viewCount));
            int rows = (int)Math.Ceiling((double)viewCount / columns);

            double cellWidth = width / columns;
            double cellHeight = height / rows;

            int idx = 0;
            for (int row = 0; row < rows && idx < viewCount; row++)
            {
                for (int col = 0; col < columns && idx < viewCount; col++)
                {
                    double x = area.Min.X + (col + 0.5) * cellWidth;
                    double y = area.Max.Y - (row + 0.5) * cellHeight;
                    positions.Add(new XYZ(x, y, 0));
                    idx++;
                }
            }

            return positions;
        }

        private class BoundingBoxXY
        {
            public XYZ Min { get; set; }
            public XYZ Max { get; set; }
        }

        private static ElementId ParseId(string id)
        {
#if R2024_OR_GREATER
            if (long.TryParse(id, out long l)) return new ElementId(l);
#else
            if (int.TryParse(id, out int i)) return new ElementId(i);
#endif
            return ElementId.InvalidElementId;
        }
    }
}