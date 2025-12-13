using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Autodesk.Revit.UI;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace RevitMCP.Routes
{
    public static class ModelAdvancedRoute
    {
        // ---- ROUTE: List Elements by Category ----
        //moved to ElementsRoute

        // ---- ROUTE: Get Selection ----
        public static string GetSelection(UIDocument uidoc)
        {
            try
            {
                if (uidoc == null)
                    return JsonConvert.SerializeObject(new { error = "No UI document available" });

                ICollection<ElementId> ids = uidoc.Selection.GetElementIds();
                var list = new List<object>();
                Document doc = uidoc.Document;

                foreach (ElementId id in ids)
                {
                    Element e = doc.GetElement(id);
                    if (e != null)
                    {
                        string catName = e.Category != null ? e.Category.Name : "Unknown";
                        list.Add(new
                        {
                            name = Utils.GetSafeName(e),
                            id = Utils.GetSafeId(e),
                            category = catName
                        });
                    }
                }

                if (list.Count == 0)
                    return JsonConvert.SerializeObject(new { message = "Nothing selected" });

                return JsonConvert.SerializeObject(list);
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- ROUTE: Select & Zoom (NEW) ----
        public static string SelectElements(UIDocument uidoc, string jsonPayload)
        {
            try
            {
                if (uidoc == null)
                    return JsonConvert.SerializeObject(new { error = "No UI document available" });

                JObject data = JObject.Parse(jsonPayload);
                JArray idsArr = (JArray)data["element_ids"];

                if (idsArr == null || idsArr.Count == 0)
                    return JsonConvert.SerializeObject(new { error = "element_ids list required" });

                List<ElementId> elemIds = new List<ElementId>();
                foreach (JToken token in idsArr)
                {
                    string idStr = token.ToString();
#if R2024_OR_GREATER
                        if (long.TryParse(idStr, out long idLong)) elemIds.Add(new ElementId(idLong));
#else
                    if (int.TryParse(idStr, out int idInt)) elemIds.Add(new ElementId(idInt));
#endif
                }

                if (elemIds.Count > 0)
                {
                    // 1. Select
                    uidoc.Selection.SetElementIds(elemIds);

                    // 2. Zoom / Show
                    // This forces Revit to find a view where these are visible and zoom to them
                    uidoc.ShowElements(elemIds);

                    return JsonConvert.SerializeObject(new { status = "success", message = $"Selected {elemIds.Count} elements and zoomed view." });
                }
                else
                {
                    return JsonConvert.SerializeObject(new { status = "error", message = "No valid IDs parsed." });
                }
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }
    }
}