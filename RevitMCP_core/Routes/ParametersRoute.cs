using System;
using System.Collections.Generic;
using Autodesk.Revit.DB;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace RevitMCP.Routes
{
    public static class ParametersRoute
    {
        // ---- ROUTE 1: Get Element Parameters ----
        public static string GetElementParameters(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string idStr = data["element_id"]?.ToString();

                if (string.IsNullOrEmpty(idStr))
                    return JsonConvert.SerializeObject(new { error = "element_id required" });

                // 1. Find Element
                ElementId eid;
#if R2024_OR_GREATER
                    if (!long.TryParse(idStr, out long idLong)) return JsonConvert.SerializeObject(new { error = "Invalid Element ID" });
                    eid = new ElementId(idLong);
#else
                if (!int.TryParse(idStr, out int idInt)) return JsonConvert.SerializeObject(new { error = "Invalid Element ID" });
                eid = new ElementId(idInt);
#endif

                Element element = doc.GetElement(eid);
                if (element == null)
                    return JsonConvert.SerializeObject(new { error = "Element not found" });

                // 2. Extract Parameters
                var paramsData = new Dictionary<string, string>();

                foreach (Parameter param in element.Parameters)
                {
                    try
                    {
                        if (param.Definition == null) continue;

                        string name = param.Definition.Name;
                        string valStr = null;

                        // Try to get the formatted value first
                        try { valStr = param.AsValueString(); } catch { }

                        // Fallback to raw value if formatted is null/empty
                        if (string.IsNullOrEmpty(valStr))
                        {
                            switch (param.StorageType)
                            {
                                case StorageType.String:
                                    valStr = param.AsString();
                                    break;
                                case StorageType.Double:
                                    valStr = param.AsDouble().ToString();
                                    break;
                                case StorageType.Integer:
                                    valStr = param.AsInteger().ToString();
                                    break;
                                case StorageType.ElementId:
                                    valStr = param.AsElementId().ToString();
                                    break;
                            }
                        }

                        if (param.IsReadOnly)
                            name += " (ReadOnly)";

                        // Add to dictionary (handle duplicate names by appending IDs if necessary, though rare for instance params)
                        if (!paramsData.ContainsKey(name))
                        {
                            paramsData.Add(name, valStr ?? "<null>");
                        }
                    }
                    catch { continue; }
                }

                return JsonConvert.SerializeObject(new
                {
                    id = Utils.GetSafeId(element),
                    parameters = paramsData
                });
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- ROUTE 2: Set Parameter ----
        public static string SetParameter(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string idStr = data["element_id"]?.ToString();
                string paramName = data["param_name"]?.ToString();
                JToken valueToken = data["value"];

                if (string.IsNullOrEmpty(idStr) || string.IsNullOrEmpty(paramName) || valueToken == null)
                    return JsonConvert.SerializeObject(new { error = "Missing args (element_id, param_name, value)" });

                // 1. Find Element
                ElementId eid;
#if R2024_OR_GREATER
                    if (!long.TryParse(idStr, out long idLong)) return JsonConvert.SerializeObject(new { error = "Invalid ID" });
                    eid = new ElementId(idLong);
#else
                if (!int.TryParse(idStr, out int idInt)) return JsonConvert.SerializeObject(new { error = "Invalid ID" });
                eid = new ElementId(idInt);
#endif

                Element element = doc.GetElement(eid);
                if (element == null)
                    return JsonConvert.SerializeObject(new { error = "Element not found" });

                // 2. Find Parameter
                Parameter param = element.LookupParameter(paramName);
                if (param == null)
                    return JsonConvert.SerializeObject(new { error = $"Parameter '{paramName}' not found" });

                if (param.IsReadOnly)
                    return JsonConvert.SerializeObject(new { error = "Parameter is Read Only" });

                // 3. Set Value
                using (Transaction t = new Transaction(doc, "Set Param C#"))
                {
                    t.Start();
                    string msg = "Updated";

                    try
                    {
                        switch (param.StorageType)
                        {
                            case StorageType.String:
                                param.Set(valueToken.ToString());
                                msg = "Set string";
                                break;

                            case StorageType.Double:
                                param.Set((double)valueToken);
                                msg = "Set number";
                                break;

                            case StorageType.Integer:
                                int intVal;
                                string valStr = valueToken.ToString().ToLower();
                                // Handle booleans passed as strings
                                if (valStr == "true") intVal = 1;
                                else if (valStr == "false") intVal = 0;
                                else intVal = (int)valueToken;

                                param.Set(intVal);
                                msg = "Set integer";
                                break;

                            case StorageType.ElementId:
                                ElementId newId;
                                string idValStr = valueToken.ToString();
#if R2024_OR_GREATER
                                    if (long.TryParse(idValStr, out long newIdLong)) newId = new ElementId(newIdLong);
                                    else newId = ElementId.InvalidElementId;
#else
                                if (int.TryParse(idValStr, out int newIdInt)) newId = new ElementId(newIdInt);
                                else newId = ElementId.InvalidElementId;
#endif
                                param.Set(newId);
                                msg = "Set ID";
                                break;

                            default:
                                throw new Exception("Unsupported parameter storage type");
                        }
                    }
                    catch (Exception setEx)
                    {
                        t.RollBack();
                        return JsonConvert.SerializeObject(new { error = $"Failed to set value: {setEx.Message}" });
                    }

                    t.Commit();
                    return JsonConvert.SerializeObject(new { status = "success", message = msg, id = Utils.GetSafeId(element) });
                }
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }
    }
}