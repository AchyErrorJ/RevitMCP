using Autodesk.Revit.DB;
using Autodesk.Revit.UI;
using Newtonsoft.Json;
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;

namespace RevitMCP.Handlers
{
    public class CameraData
    {
        public double[] Eye { get; set; }
        public double[] Forward { get; set; }
        public double[] Up { get; set; }
        public bool IsPerspective { get; set; }
        public double FieldOfView { get; set; }  // Radians, for perspective
        public double[] OrthoBounds { get; set; } // [width, height] for orthographic
        public double NearClip { get; set; }
        public double FarClip { get; set; }
    }

    public class ViewExportResult
    {
        public string GeometryPath { get; set; }
        public CameraData Camera { get; set; }
        public Dictionary<string, int> MaterialMap { get; set; }  // Material name -> ID for channel extraction
        public double[] BoundingBox { get; set; }  // Scene bounds for depth normalization
    }

    public class ChannelExportHandler
    {
        private readonly Document _doc;
        private readonly string _tempDir;

        public ChannelExportHandler(Document doc)
        {
            _doc = doc;
            _tempDir = Path.Combine(Path.GetTempPath(), "RevitMCP", "ChannelExport");
            Directory.CreateDirectory(_tempDir);
        }

        
        public ViewExportResult ExportViewForChannels(string viewId, string format = "fbx")
        {
            var view = _doc.GetElement(new ElementId(int.Parse(viewId))) as View3D;
            if (view == null)
                throw new ArgumentException($"View {viewId} not found or not a 3D view");

            var timestamp = DateTime.Now.ToString("yyyyMMdd_HHmmss");
            var exportDir = Path.Combine(_tempDir, timestamp);
            Directory.CreateDirectory(exportDir);

            // Export geometry
            var geometryPath = ExportGeometry(view, exportDir, format);

            // Extract camera
            var camera = ExtractCamera(view);

            // Build material map for ID pass
            var materialMap = BuildMaterialMap(view);

            // Get scene bounds for depth normalization
            var bounds = GetVisibleBounds(view);

            return new ViewExportResult
            {
                GeometryPath = geometryPath,
                Camera = camera,
                MaterialMap = materialMap,
                BoundingBox = bounds
            };
        }

        private string ExportGeometry(View3D view, string exportDir, string format)
        {
            var filename = $"geometry.{format}";
            var fullPath = Path.Combine(exportDir, filename);

            switch (format.ToLower())
            {
                case "fbx":
                    ExportFBX(view, exportDir, filename);
                    break;
                case "obj":
                    ExportOBJ(view, exportDir);
                    break;
                default:
                    throw new ArgumentException($"Unsupported format: {format}");
            }

            return fullPath;
        }

        private void ExportFBX(View3D view, string folder, string filename)
        {
            var options = new FBXExportOptions();

            var viewSet = new ViewSet();
            viewSet.Insert(view);

            _doc.Export(folder, Path.GetFileNameWithoutExtension(filename), viewSet, options);
        }

        private void ExportOBJ(View3D view, string folder)
        {
            var objPath = Path.Combine(folder, "geometry.obj");
            var mtlPath = Path.Combine(folder, "geometry.mtl");

            var objWriter = new StreamWriter(objPath);
            var mtlWriter = new StreamWriter(mtlPath);

            objWriter.WriteLine($"mtllib geometry.mtl");

            var vertexOffset = 1;
            var materials = new Dictionary<string, int>();

            var collector = new FilteredElementCollector(_doc, view.Id)
                .WhereElementIsNotElementType();

            foreach (var element in collector)
            {
                var geo = element.get_Geometry(new Options { View = view });
                if (geo == null) continue;

                vertexOffset = WriteGeometryToObj(geo, objWriter, mtlWriter, materials, vertexOffset);
            }

            objWriter.Close();
            mtlWriter.Close();

            // ADD THIS LINE - Export camera alongside OBJ
            ExportCameraData(view, folder);
        }
        private void ExportCameraData(View3D view, string outputDir)
        {
            var camera = new Dictionary<string, object>();

            var viewOrientation = view.GetOrientation();

            camera["Eye"] = new double[] {
        viewOrientation.EyePosition.X,
        viewOrientation.EyePosition.Y,
        viewOrientation.EyePosition.Z
    };
            camera["Forward"] = new double[] {
        viewOrientation.ForwardDirection.X,
        viewOrientation.ForwardDirection.Y,
        viewOrientation.ForwardDirection.Z
    };
            camera["Up"] = new double[] {
        viewOrientation.UpDirection.X,
        viewOrientation.UpDirection.Y,
        viewOrientation.UpDirection.Z
    };

            camera["IsPerspective"] = view.IsPerspective;

            if (view.IsPerspective)
            {
                // Default FOV ~45 degrees - Revit doesn't expose this directly
                camera["FieldOfView"] = 0.785;
            }
            else
            {
                // Orthographic - get scale from crop box
                var cropBox = view.CropBox;
                camera["OrthoWidth"] = cropBox.Max.X - cropBox.Min.X;
                camera["OrthoHeight"] = cropBox.Max.Y - cropBox.Min.Y;
            }

            // Save as JSON alongside OBJ
            string jsonPath = Path.Combine(outputDir, "camera.json");
            string json = JsonConvert.SerializeObject(camera, Formatting.Indented);
            File.WriteAllText(jsonPath, json);
        }
        private int WriteGeometryToObj(GeometryElement geo, StreamWriter obj, StreamWriter mtl,
            Dictionary<string, int> materials, int vertexOffset)
        {
            foreach (var geoObj in geo)
            {
                if (geoObj is Solid solid && solid.Faces.Size > 0)
                {
                    foreach (Face face in solid.Faces)
                    {
                        var mesh = face.Triangulate();
                        if (mesh == null) continue;

                        // Get material
                        var matId = face.MaterialElementId;
                        var matName = "default";
                        if (matId != ElementId.InvalidElementId)
                        {
                            var mat = _doc.GetElement(matId) as Material;
                            if (mat != null)
                                matName = SanitizeMaterialName(mat.Name);
                        }

                        if (!materials.ContainsKey(matName))
                        {
                            materials[matName] = materials.Count;
                            WriteMaterial(mtl, matName, matId);
                        }

                        obj.WriteLine($"usemtl {matName}");

                        // Write vertices
                        for (int i = 0; i < mesh.NumTriangles; i++)
                        {
                            var tri = mesh.get_Triangle(i);
                            for (int j = 0; j < 3; j++)
                            {
                                var v = tri.get_Vertex(j);
                                obj.WriteLine($"v {v.X} {v.Y} {v.Z}");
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
                    vertexOffset = WriteGeometryToObj(instance.GetInstanceGeometry(), obj, mtl, materials, vertexOffset);
                }
            }

            return vertexOffset;
        }

        private void WriteMaterial(StreamWriter mtl, string name, ElementId matId)
        {
            mtl.WriteLine($"newmtl {name}");

            if (matId != ElementId.InvalidElementId)
            {
                var mat = _doc.GetElement(matId) as Material;
                if (mat != null)
                {
                    var color = mat.Color;
                    mtl.WriteLine($"Kd {color.Red / 255.0} {color.Green / 255.0} {color.Blue / 255.0}");
                }
            }
            else
            {
                mtl.WriteLine("Kd 0.8 0.8 0.8");
            }

            mtl.WriteLine();
        }

        private CameraData ExtractCamera(View3D view)
        {
            var orientation = view.GetOrientation();
            var camera = new CameraData
            {
                Eye = XYZToArray(orientation.EyePosition),
                Forward = XYZToArray(orientation.ForwardDirection),
                Up = XYZToArray(orientation.UpDirection),
                IsPerspective = view.IsPerspective
            };

            if (view.IsPerspective)
            {
                // Revit doesn't expose FOV reliably - use standard 50mm equivalent
                camera.FieldOfView = Math.PI / 4; // 45 degrees
            }
            else
            {
                // Orthographic - get view bounds
                var cropBox = view.CropBox;
                camera.OrthoBounds = new double[]
                {
                    cropBox.Max.X - cropBox.Min.X,
                    cropBox.Max.Y - cropBox.Min.Y
                };
            }

            // Clip planes from section box if active
            if (view.IsSectionBoxActive)
            {
                var sectionBox = view.GetSectionBox();
                camera.NearClip = 0.1;
                camera.FarClip = sectionBox.Max.DistanceTo(sectionBox.Min);
            }
            else
            {
                camera.NearClip = 0.1;
                camera.FarClip = 10000; // Large default
            }

            return camera;
        }

        private Dictionary<string, int> BuildMaterialMap(View3D view)
        {
            var map = new Dictionary<string, int>();
            var collector = new FilteredElementCollector(_doc, view.Id)
                .WhereElementIsNotElementType();

            var id = 0;
            foreach (var element in collector)
            {
                var matIds = element.GetMaterialIds(false);
                foreach (var matId in matIds)
                {
                    var mat = _doc.GetElement(matId) as Material;
                    if (mat != null && !map.ContainsKey(mat.Name))
                    {
                        map[mat.Name] = id++;
                    }
                }
            }

            return map;
        }

        private double[] GetVisibleBounds(View3D view)
        {
            var collector = new FilteredElementCollector(_doc, view.Id)
                .WhereElementIsNotElementType();

            BoundingBoxXYZ combinedBounds = null;

            foreach (var element in collector)
            {
                var bbox = element.get_BoundingBox(view);
                if (bbox == null) continue;

                if (combinedBounds == null)
                {
                    combinedBounds = new BoundingBoxXYZ
                    {
                        Min = bbox.Min,
                        Max = bbox.Max
                    };
                }
                else
                {
                    combinedBounds.Min = new XYZ(
                        Math.Min(combinedBounds.Min.X, bbox.Min.X),
                        Math.Min(combinedBounds.Min.Y, bbox.Min.Y),
                        Math.Min(combinedBounds.Min.Z, bbox.Min.Z)
                    );
                    combinedBounds.Max = new XYZ(
                        Math.Max(combinedBounds.Max.X, bbox.Max.X),
                        Math.Max(combinedBounds.Max.Y, bbox.Max.Y),
                        Math.Max(combinedBounds.Max.Z, bbox.Max.Z)
                    );
                }
            }

            if (combinedBounds == null)
                return new double[] { 0, 0, 0, 100, 100, 100 };

            return new double[]
            {
                combinedBounds.Min.X, combinedBounds.Min.Y, combinedBounds.Min.Z,
                combinedBounds.Max.X, combinedBounds.Max.Y, combinedBounds.Max.Z
            };
        }

        private double[] XYZToArray(XYZ xyz) => new double[] { xyz.X, xyz.Y, xyz.Z };

        private string SanitizeMaterialName(string name)
        {
            return new string(name.Where(c => char.IsLetterOrDigit(c) || c == '_').ToArray());
        }
    }
}