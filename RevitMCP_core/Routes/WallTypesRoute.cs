using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace RevitMCP.Routes
{
    public static class WallTypesRoute
    {
        // ---- ROUTE: Create Wall Type ----
        public static string CreateWallType(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string name = data["name"]?.ToString();
                JArray layersArr = (JArray)data["layers"];

                if (string.IsNullOrEmpty(name) || layersArr == null || layersArr.Count == 0)
                    return JsonConvert.SerializeObject(new { error = "name and layers required" });

                using (Transaction t = new Transaction(doc, "Create Wall Type"))
                {
                    t.Start();

                    // Find a basic wall type to duplicate
                    WallType sourceType = new FilteredElementCollector(doc)
                        .OfClass(typeof(WallType))
                        .Cast<WallType>()
                        .FirstOrDefault(wt => wt.Kind == WallKind.Basic);

                    if (sourceType == null)
                        return JsonConvert.SerializeObject(new { error = "No basic wall type found to duplicate" });

                    // Duplicate the wall type
                    WallType newType = sourceType.Duplicate(name) as WallType;
                    if (newType == null)
                        return JsonConvert.SerializeObject(new { error = "Failed to create wall type" });

                    // Get the compound structure
                    CompoundStructure cs = newType.GetCompoundStructure();
                    if (cs == null)
                        return JsonConvert.SerializeObject(new { error = "Cannot modify this wall type structure" });

                    // Build new layers
                    List<CompoundStructureLayer> newLayers = new List<CompoundStructureLayer>();

                    foreach (JToken layerData in layersArr)
                    {
                        string function = layerData["function"]?.ToString() ?? "Structure";
                        string materialName = layerData["material"]?.ToString();
                        double thickness = layerData["thickness"] != null ? (double)layerData["thickness"] : 0.5;

                        // Map function string to MaterialFunctionAssignment
                        MaterialFunctionAssignment funcAssign = MaterialFunctionAssignment.Structure;
                        switch (function.ToLower())
                        {
                            case "structure": funcAssign = MaterialFunctionAssignment.Structure; break;
                            case "thermal": funcAssign = MaterialFunctionAssignment.Insulation; break;
                            case "finish": funcAssign = MaterialFunctionAssignment.Finish1; break;
                            case "substrate": funcAssign = MaterialFunctionAssignment.Substrate; break;
                            case "membrane": funcAssign = MaterialFunctionAssignment.Membrane; break;
                        }

                        // Find material
                        ElementId materialId = ElementId.InvalidElementId;
                        if (!string.IsNullOrEmpty(materialName))
                        {
                            Material mat = new FilteredElementCollector(doc)
                                .OfClass(typeof(Material))
                                .Cast<Material>()
                                .FirstOrDefault(m => m.Name.Equals(materialName, StringComparison.OrdinalIgnoreCase));
                            if (mat != null) materialId = mat.Id;
                        }

                        CompoundStructureLayer layer = new CompoundStructureLayer(thickness, funcAssign, materialId);
                        newLayers.Add(layer);
                    }

                    // Set the new layers
                    cs.SetLayers(newLayers);
                    newType.SetCompoundStructure(cs);

                    t.Commit();

                    return JsonConvert.SerializeObject(new
                    {
                        status = "success",
                        wall_type = new
                        {
                            id = Utils.GetSafeId(newType),
                            name = newType.Name,
                            layer_count = newLayers.Count
                        }
                    });
                }
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- ROUTE: Get Wall Type Layers ----
        public static string GetWallTypeLayers(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string typeName = data["wall_type_name"]?.ToString();

                if (string.IsNullOrEmpty(typeName))
                    return JsonConvert.SerializeObject(new { error = "wall_type_name required" });

                WallType wallType = new FilteredElementCollector(doc)
                    .OfClass(typeof(WallType))
                    .Cast<WallType>()
                    .FirstOrDefault(wt => wt.Name.Equals(typeName, StringComparison.OrdinalIgnoreCase));

                if (wallType == null)
                    return JsonConvert.SerializeObject(new { error = $"Wall type '{typeName}' not found" });

                CompoundStructure cs = wallType.GetCompoundStructure();
                if (cs == null)
                    return JsonConvert.SerializeObject(new { error = "Wall type has no compound structure" });

                var layers = new List<object>();
                foreach (CompoundStructureLayer layer in cs.GetLayers())
                {
                    string materialName = "";
                    if (layer.MaterialId != ElementId.InvalidElementId)
                    {
                        Material mat = doc.GetElement(layer.MaterialId) as Material;
                        materialName = mat?.Name ?? "";
                    }

                    layers.Add(new
                    {
                        function = layer.Function.ToString(),
                        material = materialName,
                        thickness = layer.Width,
                        thickness_inches = layer.Width * 12
                    });
                }

                return JsonConvert.SerializeObject(new
                {
                    status = "success",
                    wall_type = typeName,
                    total_thickness = cs.GetWidth(),
                    total_thickness_inches = cs.GetWidth() * 12,
                    layers = layers
                });
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- ROUTE: Duplicate Wall Type ----
        public static string DuplicateWallType(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string sourceName = data["source_name"]?.ToString();
                string newName = data["new_name"]?.ToString();
                JArray overrides = (JArray)data["layer_overrides"];

                if (string.IsNullOrEmpty(sourceName) || string.IsNullOrEmpty(newName))
                    return JsonConvert.SerializeObject(new { error = "source_name and new_name required" });

                WallType sourceType = new FilteredElementCollector(doc)
                    .OfClass(typeof(WallType))
                    .Cast<WallType>()
                    .FirstOrDefault(wt => wt.Name.Equals(sourceName, StringComparison.OrdinalIgnoreCase));

                if (sourceType == null)
                    return JsonConvert.SerializeObject(new { error = $"Source wall type '{sourceName}' not found" });

                using (Transaction t = new Transaction(doc, "Duplicate Wall Type"))
                {
                    t.Start();

                    WallType newType = sourceType.Duplicate(newName) as WallType;
                    if (newType == null)
                        return JsonConvert.SerializeObject(new { error = "Failed to duplicate wall type" });

                    // Apply overrides if provided
                    if (overrides != null && overrides.Count > 0)
                    {
                        CompoundStructure cs = newType.GetCompoundStructure();
                        if (cs != null)
                        {
                            var layers = cs.GetLayers().ToList();

                            foreach (JToken ovr in overrides)
                            {
                                int index = ovr["index"] != null ? (int)ovr["index"] : -1;
                                if (index >= 0 && index < layers.Count)
                                {
                                    var layer = layers[index];

                                    // Override thickness
                                    if (ovr["thickness"] != null)
                                    {
                                        double newThickness = (double)ovr["thickness"];
                                        layers[index] = new CompoundStructureLayer(
                                            newThickness,
                                            layer.Function,
                                            layer.MaterialId
                                        );
                                    }

                                    // Override material
                                    if (ovr["material"] != null)
                                    {
                                        string matName = ovr["material"].ToString();
                                        Material mat = new FilteredElementCollector(doc)
                                            .OfClass(typeof(Material))
                                            .Cast<Material>()
                                            .FirstOrDefault(m => m.Name.Equals(matName, StringComparison.OrdinalIgnoreCase));

                                        if (mat != null)
                                        {
                                            layers[index] = new CompoundStructureLayer(
                                                layers[index].Width,
                                                layers[index].Function,
                                                mat.Id
                                            );
                                        }
                                    }
                                }
                            }

                            cs.SetLayers(layers);
                            newType.SetCompoundStructure(cs);
                        }
                    }

                    t.Commit();

                    return JsonConvert.SerializeObject(new
                    {
                        status = "success",
                        wall_type = new
                        {
                            id = Utils.GetSafeId(newType),
                            name = newType.Name
                        }
                    });
                }
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        // ---- ROUTE: Create Assembly View ----
        public static string CreateAssemblyView(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                string idStr = data["element_id"]?.ToString();
                JArray viewTypes = (JArray)data["view_types"];

                if (string.IsNullOrEmpty(idStr))
                    return JsonConvert.SerializeObject(new { error = "element_id required" });

                Element element = GetElementById(doc, idStr);
                if (element == null)
                    return JsonConvert.SerializeObject(new { error = "Element not found" });

                using (Transaction t = new Transaction(doc, "Create Assembly View"))
                {
                    t.Start();

                    // Create assembly from element
                    ICollection<ElementId> memberIds = new List<ElementId> { element.Id };
                    AssemblyInstance assembly = AssemblyInstance.Create(doc, memberIds, element.Category.Id);

                    if (assembly == null)
                        return JsonConvert.SerializeObject(new { error = "Failed to create assembly" });

                    // Generate assembly name
                    assembly.AssemblyTypeName = $"Assembly_{element.Name}_{DateTime.Now:yyyyMMdd_HHmmss}";

                    doc.Regenerate();

                    // Create requested view types
                    List<object> createdViews = new List<object>();

                    if (viewTypes == null || viewTypes.Count == 0)
                    {
                        viewTypes = new JArray { "detail", "section" };
                    }

                    foreach (JToken vt in viewTypes)
                    {
                        string viewType = vt.ToString().ToLower();
                        Autodesk.Revit.DB.View view = null;

                        switch (viewType)
                        {
                            case "detail":
                                try
                                {
                                    view = AssemblyViewUtils.CreateDetailSection(doc, assembly.Id, AssemblyDetailViewOrientation.DetailSectionA);
                                }
                                catch { /* Silently continue if view creation fails */ }
                                break;
                            case "section":
                                try
                                {
                                    view = AssemblyViewUtils.CreateDetailSection(doc, assembly.Id, AssemblyDetailViewOrientation.HorizontalDetail);
                                }
                                catch { /* Silently continue if view creation fails */ }
                                break;
                            case "3d":
                                try
                                {
                                    view = AssemblyViewUtils.Create3DOrthographic(doc, assembly.Id);
                                }
                                catch { /* Silently continue if view creation fails */ }
                                break;
                        }

                        if (view != null)
                        {
                            createdViews.Add(new { type = viewType, id = Utils.GetSafeId(view), name = view.Name });
                        }
                    }

                    t.Commit();

                    return JsonConvert.SerializeObject(new
                    {
                        status = "success",
                        assembly = new
                        {
                            id = Utils.GetSafeId(assembly),
                            name = assembly.AssemblyTypeName
                        },
                        views = createdViews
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
