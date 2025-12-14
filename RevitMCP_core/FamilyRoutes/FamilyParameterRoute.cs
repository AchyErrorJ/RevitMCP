using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Newtonsoft.Json.Linq;

namespace RevitMCP.Routes
{
    public static class FamilyParameterRoute
    {
        // ---------------------------------------------------------
        // 1. CREATE FAMILY PARAMETER (Revit 2022+ API with ForgeTypeId)
        // ---------------------------------------------------------
        public static object CreateParameter(Document doc, JObject data)
        {
            if (!doc.IsFamilyDocument)
            {
                return new { status = "error", message = "Family parameters can only be created in the Family Editor." };
            }

            using (Transaction t = new Transaction(doc, "Create Family Parameter"))
            {
                t.Start();

                try
                {
                    string paramName = data["param_name"]?.ToString() ?? data["name"]?.ToString();
                    string paramTypeStr = data["param_type"]?.ToString() ?? "Length";
                    string groupStr = data["group"]?.ToString() ?? "PG_GEOMETRY";
                    bool isInstance = data["is_instance"]?.ToObject<bool>() ?? false;

                    if (string.IsNullOrEmpty(paramName))
                    {
                        return new { status = "error", message = "Parameter name is required." };
                    }

                    FamilyManager fm = doc.FamilyManager;

                    // Parse parameter type (ForgeTypeId for Revit 2022+)
                    ForgeTypeId specTypeId = ParseSpecTypeId(paramTypeStr);

                    // Parse parameter group (ForgeTypeId for Revit 2022+)
                    ForgeTypeId groupTypeId = ParseGroupTypeId(groupStr);

                    // Check if parameter already exists
                    FamilyParameter existingParam = fm.get_Parameter(paramName);
                    if (existingParam != null)
                    {
                        return new { status = "error", message = $"Parameter '{paramName}' already exists." };
                    }

                    // Create the parameter using new API
                    FamilyParameter newParam = fm.AddParameter(paramName, groupTypeId, specTypeId, isInstance);

                    t.Commit();

                    return new
                    {
                        status = "success",
                        message = $"Created family parameter: {paramName}",
                        param_name = paramName,
                        param_type = paramTypeStr,
                        is_instance = isInstance,
                        group = groupStr
                    };
                }
                catch (Exception ex)
                {
                    if (t.GetStatus() == TransactionStatus.Started) t.RollBack();
                    return new { status = "error", message = "Failed to create parameter: " + ex.Message };
                }
            }
        }

        // ---------------------------------------------------------
        // 2. SET FAMILY PARAMETER VALUE
        // ---------------------------------------------------------
        public static object SetParameterValue(Document doc, JObject data)
        {
            if (!doc.IsFamilyDocument)
            {
                return new { status = "error", message = "Family parameter values can only be set in the Family Editor." };
            }

            using (Transaction t = new Transaction(doc, "Set Family Parameter Value"))
            {
                t.Start();

                try
                {
                    string paramName = data["param_name"]?.ToString() ?? data["name"]?.ToString();
                    JToken valueToken = data["value"];

                    if (string.IsNullOrEmpty(paramName))
                    {
                        return new { status = "error", message = "Parameter name is required." };
                    }

                    FamilyManager fm = doc.FamilyManager;
                    FamilyParameter param = fm.get_Parameter(paramName);

                    if (param == null)
                    {
                        return new { status = "error", message = $"Parameter '{paramName}' not found." };
                    }

                    // Set value based on storage type
                    switch (param.StorageType)
                    {
                        case StorageType.Double:
                            double dVal = valueToken.ToObject<double>();
                            fm.Set(param, dVal);
                            break;
                        case StorageType.Integer:
                            int iVal = valueToken.ToObject<int>();
                            fm.Set(param, iVal);
                            break;
                        case StorageType.String:
                            string sVal = valueToken.ToString();
                            fm.Set(param, sVal);
                            break;
                        case StorageType.ElementId:
                            long idVal = valueToken.ToObject<long>();
                            fm.Set(param, new ElementId(idVal));
                            break;
                        default:
                            return new { status = "error", message = $"Unsupported storage type: {param.StorageType}" };
                    }

                    t.Commit();

                    return new
                    {
                        status = "success",
                        message = $"Set parameter '{paramName}' value",
                        param_name = paramName,
                        value = valueToken.ToString()
                    };
                }
                catch (Exception ex)
                {
                    if (t.GetStatus() == TransactionStatus.Started) t.RollBack();
                    return new { status = "error", message = "Failed to set parameter value: " + ex.Message };
                }
            }
        }

        // ---------------------------------------------------------
        // 3. LIST FAMILY PARAMETERS
        // ---------------------------------------------------------
        public static object ListParameters(Document doc)
        {
            if (!doc.IsFamilyDocument)
            {
                return new { status = "error", message = "This operation is only available in the Family Editor." };
            }

            try
            {
                FamilyManager fm = doc.FamilyManager;
                var parameters = new List<object>();

                foreach (FamilyParameter param in fm.Parameters)
                {
                    object currentValue = null;
                    try
                    {
                        switch (param.StorageType)
                        {
                            case StorageType.Double:
                                currentValue = fm.CurrentType?.AsDouble(param);
                                break;
                            case StorageType.Integer:
                                currentValue = fm.CurrentType?.AsInteger(param);
                                break;
                            case StorageType.String:
                                currentValue = fm.CurrentType?.AsString(param);
                                break;
                            case StorageType.ElementId:
                                currentValue = fm.CurrentType?.AsElementId(param)?.Value;
                                break;
                        }
                    }
                    catch { }

                    parameters.Add(new
                    {
                        name = param.Definition.Name,
                        storage_type = param.StorageType.ToString(),
                        is_instance = param.IsInstance,
                        is_shared = param.IsShared,
                        is_reporting = param.IsReporting,
                        can_assign_formula = param.CanAssignFormula,
                        current_value = currentValue
                    });
                }

                return new
                {
                    status = "success",
                    count = parameters.Count,
                    current_type = fm.CurrentType?.Name,
                    parameters = parameters
                };
            }
            catch (Exception ex)
            {
                return new { status = "error", message = "Failed to list parameters: " + ex.Message };
            }
        }

        // ---------------------------------------------------------
        // 4. CREATE FAMILY TYPE
        // ---------------------------------------------------------
        public static object CreateType(Document doc, JObject data)
        {
            if (!doc.IsFamilyDocument)
            {
                return new { status = "error", message = "Family types can only be created in the Family Editor." };
            }

            using (Transaction t = new Transaction(doc, "Create Family Type"))
            {
                t.Start();

                try
                {
                    string typeName = data["type_name"]?.ToString() ?? data["name"]?.ToString();

                    if (string.IsNullOrEmpty(typeName))
                    {
                        return new { status = "error", message = "Type name is required." };
                    }

                    FamilyManager fm = doc.FamilyManager;

                    // Check if type already exists
                    foreach (FamilyType ft in fm.Types)
                    {
                        if (ft.Name == typeName)
                        {
                            return new { status = "error", message = $"Type '{typeName}' already exists." };
                        }
                    }

                    // Create the new type
                    FamilyType newType = fm.NewType(typeName);
                    fm.CurrentType = newType;

                    t.Commit();

                    return new
                    {
                        status = "success",
                        message = $"Created family type: {typeName}",
                        type_name = typeName
                    };
                }
                catch (Exception ex)
                {
                    if (t.GetStatus() == TransactionStatus.Started) t.RollBack();
                    return new { status = "error", message = "Failed to create type: " + ex.Message };
                }
            }
        }

        // ---------------------------------------------------------
        // 5. LIST FAMILY TYPES
        // ---------------------------------------------------------
        public static object ListTypes(Document doc)
        {
            if (!doc.IsFamilyDocument)
            {
                return new { status = "error", message = "This operation is only available in the Family Editor." };
            }

            try
            {
                FamilyManager fm = doc.FamilyManager;
                var types = new List<object>();

                foreach (FamilyType ft in fm.Types)
                {
                    types.Add(new
                    {
                        name = ft.Name
                    });
                }

                return new
                {
                    status = "success",
                    count = types.Count,
                    current_type = fm.CurrentType?.Name,
                    types = types
                };
            }
            catch (Exception ex)
            {
                return new { status = "error", message = "Failed to list types: " + ex.Message };
            }
        }

        // ---------------------------------------------------------
        // 6. SET CURRENT TYPE
        // ---------------------------------------------------------
        public static object SetCurrentType(Document doc, JObject data)
        {
            if (!doc.IsFamilyDocument)
            {
                return new { status = "error", message = "This operation is only available in the Family Editor." };
            }

            using (Transaction t = new Transaction(doc, "Set Current Type"))
            {
                t.Start();

                try
                {
                    string typeName = data["type_name"]?.ToString() ?? data["name"]?.ToString();

                    if (string.IsNullOrEmpty(typeName))
                    {
                        return new { status = "error", message = "Type name is required." };
                    }

                    FamilyManager fm = doc.FamilyManager;

                    // Find the type
                    FamilyType targetType = null;
                    foreach (FamilyType ft in fm.Types)
                    {
                        if (ft.Name == typeName)
                        {
                            targetType = ft;
                            break;
                        }
                    }

                    if (targetType == null)
                    {
                        return new { status = "error", message = $"Type '{typeName}' not found." };
                    }

                    fm.CurrentType = targetType;

                    t.Commit();

                    return new
                    {
                        status = "success",
                        message = $"Set current type to: {typeName}",
                        current_type = typeName
                    };
                }
                catch (Exception ex)
                {
                    if (t.GetStatus() == TransactionStatus.Started) t.RollBack();
                    return new { status = "error", message = "Failed to set current type: " + ex.Message };
                }
            }
        }

        // ---------------------------------------------------------
        // HELPER: Parse Spec Type (Revit 2022+ ForgeTypeId)
        // ---------------------------------------------------------
        private static ForgeTypeId ParseSpecTypeId(string typeStr)
        {
            switch (typeStr.ToLower())
            {
                case "length":
                    return SpecTypeId.Length;
                case "area":
                    return SpecTypeId.Area;
                case "volume":
                    return SpecTypeId.Volume;
                case "angle":
                    return SpecTypeId.Angle;
                case "number":
                case "real":
                    return SpecTypeId.Number;
                case "integer":
                    return SpecTypeId.Int.Integer;
                case "text":
                case "string":
                    return SpecTypeId.String.Text;
                case "yesno":
                case "boolean":
                    return SpecTypeId.Boolean.YesNo;
                case "material":
                    return SpecTypeId.Reference.Material;
                case "url":
                    return SpecTypeId.String.Url;
                default:
                    return SpecTypeId.Length; // Default to Length
            }
        }

        // ---------------------------------------------------------
        // HELPER: Parse Group Type (Revit 2022+ ForgeTypeId)
        // ---------------------------------------------------------
        private static ForgeTypeId ParseGroupTypeId(string groupStr)
        {
            switch (groupStr.ToUpper())
            {
                case "PG_GEOMETRY":
                case "GEOMETRY":
                case "DIMENSIONS":
                    return GroupTypeId.Geometry;
                case "PG_IDENTITY_DATA":
                case "IDENTITY":
                case "IDENTITY_DATA":
                    return GroupTypeId.IdentityData;
                case "PG_CONSTRAINTS":
                case "CONSTRAINTS":
                    return GroupTypeId.Constraints;
                case "PG_MATERIALS":
                case "MATERIALS":
                    return GroupTypeId.Materials;
                case "PG_CONSTRUCTION":
                case "CONSTRUCTION":
                    return GroupTypeId.Construction;
                case "PG_GRAPHICS":
                case "GRAPHICS":
                    return GroupTypeId.Graphics;
                case "PG_TEXT":
                case "TEXT":
                    return GroupTypeId.Text;
                case "PG_DATA":
                case "DATA":
                case "OTHER":
                    return GroupTypeId.Data;
                default:
                    return GroupTypeId.Geometry; // Default
            }
        }
    }
}
