using Autodesk.Revit.DB;
using Newtonsoft.Json;
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;

namespace RevitMCP.Routes
{
    public static class ElementIdExportRoute
    {
        private const string DEFAULT_DIR = @"C:\Users\jerro\Desktop\channel_test";

        /// <summary>
        /// Export geometry with unique colors per element for element ID pass.
        /// Each element gets an RGB color based on its ElementId hash.
        /// </summary>
        public static string ExportElementIds(Document doc)
        {
            try
            {
                var view = doc.ActiveView as View3D;
                if (view == null)
                {
                    return JsonConvert.SerializeObject(new
                    {
                        status = "error",
                        message = "Active view is not a 3D view"
                    });
                }

                Directory.CreateDirectory(DEFAULT_DIR);

                var objPath = Path.Combine(DEFAULT_DIR, "element_ids.obj");
                var mtlPath = Path.Combine(DEFAULT_DIR, "element_ids.mtl");
                var mapPath = Path.Combine(DEFAULT_DIR, "element_id_map.json");

                var elementColorMap = new Dictionary<string, ElementColorInfo>();

                using (var objWriter = new StreamWriter(objPath))
                using (var mtlWriter = new StreamWriter(mtlPath))
                {
                    objWriter.WriteLine("# Element ID pass - each element has unique color");
                    objWriter.WriteLine($"mtllib element_ids.mtl");

                    var vertexOffset = 1;

                    var collector = new FilteredElementCollector(doc, view.Id)
                        .WhereElementIsNotElementType();

                    foreach (var element in collector)
                    {
                        var geo = element.get_Geometry(new Options { View = view });
                        if (geo == null) continue;

                        // Generate unique color from ElementId (Revit 2025+ uses .Value instead of .IntegerValue)
                        var elementId = element.Id.Value;
                        var color = ElementIdToColor(elementId);
                        var colorName = $"elem_{elementId}";

                        // Write material if not already written
                        if (!elementColorMap.ContainsKey(colorName))
                        {
                            mtlWriter.WriteLine($"newmtl {colorName}");
                            mtlWriter.WriteLine($"Kd {color.R / 255.0:F4} {color.G / 255.0:F4} {color.B / 255.0:F4}");
                            mtlWriter.WriteLine();

                            elementColorMap[colorName] = new ElementColorInfo
                            {
                                ElementId = elementId,
                                Category = element.Category?.Name ?? "Unknown",
                                Name = element.Name ?? $"Element {elementId}",
                                Color = new int[] { color.R, color.G, color.B }
                            };
                        }

                        // Write geometry with this material
                        vertexOffset = WriteElementGeometry(geo, objWriter, colorName, vertexOffset);
                    }
                }

                // Save element ID to color mapping
                var mapJson = JsonConvert.SerializeObject(elementColorMap, Formatting.Indented);
                File.WriteAllText(mapPath, mapJson);

                return JsonConvert.SerializeObject(new
                {
                    status = "ok",
                    message = $"Exported {elementColorMap.Count} elements with unique colors",
                    objPath = objPath,
                    mtlPath = mtlPath,
                    mapPath = mapPath,
                    elementCount = elementColorMap.Count,
                    viewName = view.Name
                });
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new
                {
                    status = "error",
                    message = ex.Message,
                    stackTrace = ex.StackTrace
                });
            }
        }

        private static (int R, int G, int B) ElementIdToColor(long elementId)
        {
            // Use hash to generate unique RGB color
            // Avoid black (0,0,0) as it's used for background
            var hash = (elementId * 2654435761L) % (256 * 256 * 256);
            var r = (int)Math.Max(1, (hash >> 16) & 0xFF);
            var g = (int)Math.Max(1, (hash >> 8) & 0xFF);
            var b = (int)Math.Max(1, hash & 0xFF);
            return (r, g, b);
        }

        private static int WriteElementGeometry(GeometryElement geo, StreamWriter obj,
            string materialName, int vertexOffset)
        {
            obj.WriteLine($"usemtl {materialName}");

            foreach (var geoObj in geo)
            {
                if (geoObj is Solid solid && solid.Faces.Size > 0)
                {
                    foreach (Face face in solid.Faces)
                    {
                        var mesh = face.Triangulate();
                        if (mesh == null) continue;

                        // Write vertices
                        for (int i = 0; i < mesh.NumTriangles; i++)
                        {
                            var tri = mesh.get_Triangle(i);
                            for (int j = 0; j < 3; j++)
                            {
                                var v = tri.get_Vertex(j);
                                obj.WriteLine($"v {v.X:F6} {v.Y:F6} {v.Z:F6}");
                            }
                        }

                        // Write faces
                        for (int i = 0; i < mesh.NumTriangles; i++)
                        {
                            var idx = vertexOffset + (i * 3);
                            obj.WriteLine($"f {idx} {idx + 1} {idx + 2}");
                        }

                        vertexOffset += mesh.NumTriangles * 3;
                    }
                }
                else if (geoObj is GeometryInstance instance)
                {
                    vertexOffset = WriteElementGeometry(instance.GetInstanceGeometry(), obj, materialName, vertexOffset);
                }
            }

            return vertexOffset;
        }

        private class ElementColorInfo
        {
            public long ElementId { get; set; }
            public string Category { get; set; }
            public string Name { get; set; }
            public int[] Color { get; set; }
        }
    }
}
