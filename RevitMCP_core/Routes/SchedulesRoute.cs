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

        // ---- ROUTE: List Schedules ----
        public static string ListSchedules(Document doc)
        {
            try
            {
                var schedules = new FilteredElementCollector(doc)
                    .OfClass(typeof(ViewSchedule))
                    .Cast<ViewSchedule>()
                    .Where(s => !s.IsTitleblockRevisionSchedule)
                    .Select(s => new
                    {
                        id = Utils.GetSafeId(s),
                        name = s.Name,
                        category = s.Definition.CategoryId != ElementId.InvalidElementId
                            ? doc.GetElement(s.Definition.CategoryId)?.Name ?? "Unknown"
                            : "Multi-Category"
                    })
                    .ToList();

                return JsonConvert.SerializeObject(new { status = "success", schedules = schedules });
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- ROUTE: Get Schedule Data ----
        public static string GetScheduleData(Document doc, string jsonPayload)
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

                TableData tableData = schedule.GetTableData();
                TableSectionData bodyData = tableData.GetSectionData(SectionType.Body);

                int rowCount = bodyData.NumberOfRows;
                int colCount = bodyData.NumberOfColumns;

                // Get column headers from header section
                TableSectionData headerData = tableData.GetSectionData(SectionType.Header);
                List<string> headers = new List<string>();
                if (headerData.NumberOfRows > 0)
                {
                    for (int c = 0; c < colCount; c++)
                    {
                        headers.Add(schedule.GetCellText(SectionType.Header, 0, c));
                    }
                }

                // Get body data
                List<Dictionary<string, string>> rows = new List<Dictionary<string, string>>();
                for (int r = 0; r < rowCount; r++)
                {
                    var row = new Dictionary<string, string>();
                    for (int c = 0; c < colCount; c++)
                    {
                        string header = c < headers.Count ? headers[c] : $"Column{c}";
                        row[header] = schedule.GetCellText(SectionType.Body, r, c);
                    }
                    rows.Add(row);
                }

                return JsonConvert.SerializeObject(new
                {
                    status = "success",
                    headers = headers,
                    rows = rows,
                    row_count = rowCount
                });
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- ROUTE: Set Schedule Filter ----
        public static string SetScheduleFilter(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string idStr = data["schedule_id"]?.ToString();
                string fieldName = data["field_name"]?.ToString();
                string filterType = data["filter_type"]?.ToString();
                string filterValue = data["filter_value"]?.ToString();

                if (string.IsNullOrEmpty(idStr) || string.IsNullOrEmpty(fieldName))
                    return JsonConvert.SerializeObject(new { error = "schedule_id and field_name required" });

                Element element = GetElementById(doc, idStr);
                if (!(element is ViewSchedule schedule))
                    return JsonConvert.SerializeObject(new { error = "Schedule not found" });

                using (Transaction t = new Transaction(doc, "Set Schedule Filter"))
                {
                    t.Start();

                    ScheduleDefinition definition = schedule.Definition;

                    // Find the field index
                    int fieldIndex = -1;
                    for (int i = 0; i < definition.GetFieldCount(); i++)
                    {
                        ScheduleField field = definition.GetField(i);
                        if (field.GetName().Equals(fieldName, StringComparison.OrdinalIgnoreCase))
                        {
                            fieldIndex = i;
                            break;
                        }
                    }

                    if (fieldIndex < 0)
                        return JsonConvert.SerializeObject(new { error = $"Field '{fieldName}' not found in schedule" });

                    ScheduleField scheduleField = definition.GetField(fieldIndex);
                    ScheduleFieldId fieldId = scheduleField.FieldId;

                    // Map filter type string to ScheduleFilterType enum
                    ScheduleFilterType schedFilterType = ScheduleFilterType.Equal;
                    switch (filterType?.ToLower())
                    {
                        case "equals": schedFilterType = ScheduleFilterType.Equal; break;
                        case "not_equals": schedFilterType = ScheduleFilterType.NotEqual; break;
                        case "greater_than": schedFilterType = ScheduleFilterType.GreaterThan; break;
                        case "less_than": schedFilterType = ScheduleFilterType.LessThan; break;
                        case "contains": schedFilterType = ScheduleFilterType.Contains; break;
                        case "begins_with": schedFilterType = ScheduleFilterType.BeginsWith; break;
                        case "ends_with": schedFilterType = ScheduleFilterType.EndsWith; break;
                    }

                    // Create and add filter
                    ScheduleFilter filter = new ScheduleFilter(fieldId, schedFilterType, filterValue ?? "");
                    definition.AddFilter(filter);

                    t.Commit();

                    return JsonConvert.SerializeObject(new { status = "success", message = $"Filter added on '{fieldName}'" });
                }
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- ROUTE: Set Schedule Sorting ----
        public static string SetScheduleSorting(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string idStr = data["schedule_id"]?.ToString();
                string fieldName = data["field_name"]?.ToString();
                bool ascending = data["ascending"] != null ? (bool)data["ascending"] : true;

                if (string.IsNullOrEmpty(idStr) || string.IsNullOrEmpty(fieldName))
                    return JsonConvert.SerializeObject(new { error = "schedule_id and field_name required" });

                Element element = GetElementById(doc, idStr);
                if (!(element is ViewSchedule schedule))
                    return JsonConvert.SerializeObject(new { error = "Schedule not found" });

                using (Transaction t = new Transaction(doc, "Set Schedule Sorting"))
                {
                    t.Start();

                    ScheduleDefinition definition = schedule.Definition;

                    // Find the field
                    ScheduleFieldId fieldId = null;
                    for (int i = 0; i < definition.GetFieldCount(); i++)
                    {
                        ScheduleField field = definition.GetField(i);
                        if (field.GetName().Equals(fieldName, StringComparison.OrdinalIgnoreCase))
                        {
                            fieldId = field.FieldId;
                            break;
                        }
                    }

                    if (fieldId == null)
                        return JsonConvert.SerializeObject(new { error = $"Field '{fieldName}' not found" });

                    // Create sort/group field
                    ScheduleSortGroupField sortField = new ScheduleSortGroupField(fieldId, ascending ? ScheduleSortOrder.Ascending : ScheduleSortOrder.Descending);
                    definition.AddSortGroupField(sortField);

                    t.Commit();

                    return JsonConvert.SerializeObject(new { status = "success", message = $"Sorting set on '{fieldName}'" });
                }
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- ROUTE: Set Schedule Grouping ----
        public static string SetScheduleGrouping(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string idStr = data["schedule_id"]?.ToString();
                string fieldName = data["field_name"]?.ToString();
                bool showHeader = data["show_header"] != null ? (bool)data["show_header"] : true;
                bool showFooter = data["show_footer"] != null ? (bool)data["show_footer"] : false;

                if (string.IsNullOrEmpty(idStr) || string.IsNullOrEmpty(fieldName))
                    return JsonConvert.SerializeObject(new { error = "schedule_id and field_name required" });

                Element element = GetElementById(doc, idStr);
                if (!(element is ViewSchedule schedule))
                    return JsonConvert.SerializeObject(new { error = "Schedule not found" });

                using (Transaction t = new Transaction(doc, "Set Schedule Grouping"))
                {
                    t.Start();

                    ScheduleDefinition definition = schedule.Definition;

                    // Find the field
                    ScheduleFieldId fieldId = null;
                    for (int i = 0; i < definition.GetFieldCount(); i++)
                    {
                        ScheduleField field = definition.GetField(i);
                        if (field.GetName().Equals(fieldName, StringComparison.OrdinalIgnoreCase))
                        {
                            fieldId = field.FieldId;
                            break;
                        }
                    }

                    if (fieldId == null)
                        return JsonConvert.SerializeObject(new { error = $"Field '{fieldName}' not found" });

                    // Create grouped sort field
                    ScheduleSortGroupField groupField = new ScheduleSortGroupField(fieldId, ScheduleSortOrder.Ascending);
                    groupField.ShowHeader = showHeader;
                    groupField.ShowFooter = showFooter;

                    // Insert at beginning to make it a primary group
                    definition.InsertSortGroupField(groupField, 0);

                    t.Commit();

                    return JsonConvert.SerializeObject(new { status = "success", message = $"Grouping set on '{fieldName}'" });
                }
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- ROUTE: Delete Schedule ----
        public static string DeleteSchedule(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string idStr = data["schedule_id"]?.ToString();

                if (string.IsNullOrEmpty(idStr))
                    return JsonConvert.SerializeObject(new { error = "schedule_id required" });

                Element element = GetElementById(doc, idStr);
                if (element == null)
                    return JsonConvert.SerializeObject(new { error = "Schedule not found" });

                string name = element.Name;

                using (Transaction t = new Transaction(doc, "Delete Schedule"))
                {
                    t.Start();
                    doc.Delete(element.Id);
                    t.Commit();
                }

                return JsonConvert.SerializeObject(new { status = "success", message = $"Schedule '{name}' deleted" });
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- ROUTE: Remove Schedule Field ----
        public static string RemoveScheduleField(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string idStr = data["schedule_id"]?.ToString();
                string fieldName = data["field_name"]?.ToString();

                if (string.IsNullOrEmpty(idStr) || string.IsNullOrEmpty(fieldName))
                    return JsonConvert.SerializeObject(new { error = "schedule_id and field_name required" });

                Element element = GetElementById(doc, idStr);
                if (!(element is ViewSchedule schedule))
                    return JsonConvert.SerializeObject(new { error = "Schedule not found" });

                using (Transaction t = new Transaction(doc, "Remove Schedule Field"))
                {
                    t.Start();

                    ScheduleDefinition definition = schedule.Definition;

                    // Find and remove the field
                    int fieldIndex = -1;
                    for (int i = 0; i < definition.GetFieldCount(); i++)
                    {
                        ScheduleField field = definition.GetField(i);
                        if (field.GetName().Equals(fieldName, StringComparison.OrdinalIgnoreCase))
                        {
                            fieldIndex = i;
                            break;
                        }
                    }

                    if (fieldIndex < 0)
                        return JsonConvert.SerializeObject(new { error = $"Field '{fieldName}' not found" });

                    definition.RemoveField(fieldIndex);

                    t.Commit();

                    return JsonConvert.SerializeObject(new { status = "success", message = $"Field '{fieldName}' removed" });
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