using Autodesk.Revit.DB;
using Autodesk.Revit.UI;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using System;
using System.IO;

namespace RevitMCP.Routes
{
    public static class ViewExportRoute
    {
        private const string DEFAULT_DIR = @"C:\Users\jerro\Desktop\channel_test";

        /// <summary>
        /// Export the current view as a PNG image.
        /// Uses Revit's built-in image export which respects section boxes, visibility, etc.
        /// </summary>
        public static string ExportView(Document doc, string jsonPayload)
        {
            try
            {
                var view = doc.ActiveView as View3D;
                if (view == null)
                {
                    // Try to use any active view
                    view = doc.ActiveView as View3D;
                    if (view == null)
                    {
                        return JsonConvert.SerializeObject(new
                        {
                            status = "error",
                            message = "Active view is not a 3D view"
                        });
                    }
                }

                // Parse options from payload
                int width = 1920;
                int height = 1080;
                string format = "png";

                if (!string.IsNullOrEmpty(jsonPayload))
                {
                    try
                    {
                        var options = JObject.Parse(jsonPayload);
                        width = options["width"]?.Value<int>() ?? 1920;
                        height = options["height"]?.Value<int>() ?? 1080;
                        format = options["format"]?.Value<string>() ?? "png";
                    }
                    catch { }
                }

                Directory.CreateDirectory(DEFAULT_DIR);
                string baseName = "revit_view";
                string outputPath = Path.Combine(DEFAULT_DIR, $"{baseName}.{format}");

                // Set up image export options
                var imgExportOptions = new ImageExportOptions
                {
                    ZoomType = ZoomFitType.FitToPage,
                    PixelSize = Math.Max(width, height),
                    ImageResolution = ImageResolution.DPI_150,
                    FitDirection = FitDirectionType.Horizontal,
                    ExportRange = ExportRange.CurrentView,
                    HLRandWFViewsFileType = ImageFileType.PNG,
                    ShadowViewsFileType = ImageFileType.PNG,
                    FilePath = Path.Combine(DEFAULT_DIR, baseName)
                };

                // Set pixel size based on dimensions
                if (width > height)
                {
                    imgExportOptions.FitDirection = FitDirectionType.Horizontal;
                    imgExportOptions.PixelSize = width;
                }
                else
                {
                    imgExportOptions.FitDirection = FitDirectionType.Vertical;
                    imgExportOptions.PixelSize = height;
                }

                // Export the image
                doc.ExportImage(imgExportOptions);

                // Revit appends view name to filename, find the actual output
                string actualPath = outputPath;
                string searchPattern = $"{baseName}*.png";
                var files = Directory.GetFiles(DEFAULT_DIR, searchPattern);

                if (files.Length > 0)
                {
                    // Get the most recent file
                    string newestFile = files[0];
                    DateTime newestTime = File.GetLastWriteTime(newestFile);

                    foreach (var file in files)
                    {
                        var fileTime = File.GetLastWriteTime(file);
                        if (fileTime > newestTime)
                        {
                            newestTime = fileTime;
                            newestFile = file;
                        }
                    }

                    // Rename to standard name
                    if (File.Exists(outputPath) && newestFile != outputPath)
                    {
                        File.Delete(outputPath);
                    }
                    if (newestFile != outputPath)
                    {
                        File.Move(newestFile, outputPath);
                    }
                    actualPath = outputPath;
                }

                // Verify the file exists
                if (!File.Exists(actualPath))
                {
                    return JsonConvert.SerializeObject(new
                    {
                        status = "error",
                        message = "Image export failed - file not created"
                    });
                }

                var fileInfo = new FileInfo(actualPath);

                return JsonConvert.SerializeObject(new
                {
                    status = "ok",
                    message = $"Exported view at {width}x{height}",
                    path = actualPath,
                    viewName = view.Name,
                    fileSize = fileInfo.Length,
                    width = width,
                    height = height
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
    }
}
