using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace RevitMCP.Routes
{
    public static class SchedulesRoute
    {
        // ---- ROUTE: Create Schedule ----
        public static string CreateSchedule(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string categoryName = data["category_name"]?.ToString();
                string name = data["name"]?.ToString();

                if (string.IsNullOrEmpty(categoryName))
                    return JsonConvert.SerializeObject(new { error = "category_name required" });

                // 1. Find Category ID
                ElementId targetCatId = ElementId.InvalidElementId;
                foreach (Category cat in doc.Settings.Categories)
                {
                    if (cat.Name.Equals(categoryName, StringComparison.OrdinalIgnoreCase))
                    {
                        targetCatId = cat.Id;
                        break;
                    }
                }

                if (targetCatId == ElementId.InvalidElementId)
                    return JsonConvert.SerializeObject(new { error = $"Category '{categoryName}' not found" });

                using (Transaction t = new Transaction(doc, "Create Schedule C#"))
                {
                    t.Start();

                    // ViewSchedule.CreateSchedule(Document, ElementId categoryId)
                    // Note: In some older Revit versions this might differ slightly, but standard for 2022+
                    ViewSchedule schedule = ViewSchedule.CreateSchedule(doc, targetCatId);

                    if (schedule == null)
                        return JsonConvert.SerializeObject(new { error = "Could not create schedule for this category." });

                    if (!string.IsNullOrEmpty(name))
                    {
                        try { schedule.Name = name; } catch { /* Name might be duplicate, ignore */ }
                    }

                    string id = Utils.GetSafeId(schedule);
                    string finalName = schedule.Name;

                    t.Commit();

                    return JsonConvert.SerializeObject(new { status = "success", schedule = new { id = id, name = finalName } });
                }
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- ROUTE: Get Schedulable Fields ----
        public static string GetSchedulableFields(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string idStr = data["schedule_id"]?.ToString();

                if (string.IsNullOrEmpty(idStr))
                    return JsonConvert.SerializeObject(new { error = "schedule_id required" });

                Element element = GetElementById(doc, idStr);
                if (!(element is ViewSchedule schedule))
                    return JsonConvert.SerializeObject(new { error = "Schedule not found" });

                ScheduleDefinition definition = schedule.Definition;
                IList<SchedulableField> fields = definition.GetSchedulableFields();

                List<string> fieldNames = new List<string>();
                foreach (SchedulableField f in fields)
                {
                    fieldNames.Add(f.GetName(doc));
                }

                fieldNames.Sort();

                return JsonConvert.SerializeObject(new
                {
                    id = Utils.GetSafeId(schedule),
                    fields = fieldNames
                });
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- ROUTE: Add Schedule Fields ----
        public static string AddScheduleField(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string idStr = data["schedule_id"]?.ToString();
                JArray paramsArr = (JArray)data["parameter_names"];

                if (string.IsNullOrEmpty(idStr) || paramsArr == null)
                    return JsonConvert.SerializeObject(new { error = "schedule_id and parameter_names required" });

                Element element = GetElementById(doc, idStr);
                if (!(element is ViewSchedule schedule))
                    return JsonConvert.SerializeObject(new { error = "Schedule not found" });

                using (Transaction t = new Transaction(doc, "Add Schedule Fields C#"))
                {
                    t.Start();

                    ScheduleDefinition definition = schedule.Definition;
                    IList<SchedulableField> availableFields = definition.GetSchedulableFields();

                    List<string> addedFields = new List<string>();
                    List<string> missingFields = new List<string>();

                    foreach (JToken token in paramsArr)
                    {
                        string paramName = token.ToString();
                        bool found = false;

                        foreach (SchedulableField sf in availableFields)
                        {
                            if (sf.GetName(doc).Equals(paramName, StringComparison.OrdinalIgnoreCase))
                            {
                                // AddField(SchedulableField) handles Type vs Instance automatically
                                definition.AddField(sf);
                                addedFields.Add(paramName);
                                found = true;
                                break;
                            }
                        }

                        if (!found) missingFields.Add(paramName);
                    }

                    t.Commit();

                    return JsonConvert.SerializeObject(new
                    {
                        status = "success",
                        added = addedFields,
                        missing = missingFields
                    });
                }
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // Local Helper for ID parsing
        private static Element GetElementById(Document doc, string idStr)
        {
            if (string.IsNullOrEmpty(idStr)) return null;
            ElementId eid;
#if R2024_OR_GREATER
                if (long.TryParse(idStr, out long idLong)) eid = new ElementId(idLong);
                else return null;
#else
            if (int.TryParse(idStr, out int idInt)) eid = new ElementId(idInt);
            else return null;
#endif
            return doc.GetElement(eid);
        }
    }
}