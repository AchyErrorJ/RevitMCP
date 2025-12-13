using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Newtonsoft.Json;

namespace RevitMCP.Routes
{
    public static class ModelRoute
    {
        public static string ListLevels(Document doc)
        {
            try
            {
                // 1. Collect Levels
                FilteredElementCollector collector = new FilteredElementCollector(doc);
                IList<Element> levels = collector
                    .OfCategory(BuiltInCategory.OST_Levels)
                    .WhereElementIsNotElementType()
                    .ToElements();

                // 2. Format Data
                var levelList = new List<object>();

                foreach (Level lvl in levels)
                {
                    levelList.Add(new
                    {
                        name = lvl.Name,
                        elevation = lvl.Elevation, // Internal units (feet)
                        id = lvl.Id.ToString()     // Works for both Revit 2024 (Int64) and older
                    });
                }

                // 3. Sort by Elevation (LINQ)
                var sortedLevels = levelList.OrderBy(l => ((dynamic)l).elevation).ToList();

                return JsonConvert.SerializeObject(sortedLevels);
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        public static string GetModelInfo(Document doc)
        {
            try
            {
                var info = new
                {
                    title = doc.Title,
                    path = doc.IsWorkshared ? doc.GetWorksharingCentralModelPath().CentralServerPath : doc.PathName,
                    active_view = doc.ActiveView.Name
                };
                return JsonConvert.SerializeObject(info);
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }
    }
}