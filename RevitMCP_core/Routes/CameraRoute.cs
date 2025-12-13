using Autodesk.Revit.DB;
using Newtonsoft.Json;
using System;
using System.Collections.Generic;
using System.IO;

namespace RevitMCP.Routes
{
    public static class CameraRoute
    {
        // Add this line at the top of the class
        private const string DEFAULT_PATH = @"C:\Users\jerro\Desktop\channel_test\camera.json";

        public static string ExportCamera(Document doc)
        {
            try
            {
                var view = doc.ActiveView as View3D;

                if (view == null)
                {
                    return JsonConvert.SerializeObject(new
                    {
                        status = "error",
                        message = "Active view is not a 3D view. Please switch to a 3D view first.",
                        activeViewType = doc.ActiveView?.ViewType.ToString() ?? "null"
                    });
                }

                var orientation = view.GetOrientation();

                var camera = new Dictionary<string, object>
                {
                    ["Eye"] = new double[] {
                        orientation.EyePosition.X,
                        orientation.EyePosition.Y,
                        orientation.EyePosition.Z
                    },
                    ["Forward"] = new double[] {
                        orientation.ForwardDirection.X,
                        orientation.ForwardDirection.Y,
                        orientation.ForwardDirection.Z
                    },
                    ["Up"] = new double[] {
                        orientation.UpDirection.X,
                        orientation.UpDirection.Y,
                        orientation.UpDirection.Z
                    },
                    ["IsPerspective"] = view.IsPerspective,
                    ["FieldOfView"] = 0.785,
                    ["ViewName"] = view.Name,
                    ["Timestamp"] = DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss")
                };

                var dir = Path.GetDirectoryName(DEFAULT_PATH);
                if (!string.IsNullOrEmpty(dir) && !Directory.Exists(dir))
                {
                    Directory.CreateDirectory(dir);
                }

                var json = JsonConvert.SerializeObject(camera, Formatting.Indented);
                File.WriteAllText(DEFAULT_PATH, json);

                // Return both status AND the camera data directly
                return JsonConvert.SerializeObject(new
                {
                    status = "ok",
                    message = $"Camera exported from '{view.Name}'",
                    path = DEFAULT_PATH,
                    viewName = view.Name,
                    timestamp = DateTime.Now.ToString("HH:mm:ss"),
                    // Include actual camera data in response
                    camera = camera
                });
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new
                {
                    status = "error",
                    message = ex.Message
                });
            }
        }
    }
}