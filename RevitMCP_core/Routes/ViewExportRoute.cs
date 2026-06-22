using Autodesk.Revit.DB;
using Autodesk.Revit.UI;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using DBView = Autodesk.Revit.DB.View;

namespace RevitMCP.Routes
{
    public static class ViewExportRoute
    {
        private const string DEFAULT_DIR = @"C:\Users\jerro\Desktop\channel_test";
        private const string PDF_DIR = @"C:\temp";

        /// <summary>
        /// Export the current view as a PNG image.
        /// </summary>
        public static string ExportView(Document doc, string jsonPayload)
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

                doc.ExportImage(imgExportOptions);

                string actualPath = outputPath;
                var files = Directory.GetFiles(DEFAULT_DIR, $"{baseName}*.png");

                if (files.Length > 0)
                {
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

                    if (File.Exists(outputPath) && newestFile != outputPath)
                        File.Delete(outputPath);
                    if (newestFile != outputPath)
                        File.Move(newestFile, outputPath);
                    actualPath = outputPath;
                }

                if (!File.Exists(actualPath))
                {
                    return JsonConvert.SerializeObject(new { status = "error", message = "Image export failed" });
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
                return JsonConvert.SerializeObject(new { status = "error", message = ex.Message });
            }
        }

        /// <summary>
        /// Export views to PDF format (stub - API changed in Revit 2024+)
        /// </summary>
        public static string ExportPdf(Document doc, string jsonPayload)
        {
            return JsonConvert.SerializeObject(new
            {
                status = "not_implemented",
                message = "PDF export API changed in Revit 2024+. Use Print dialog or implement new PDFExport API."
            });
        }

        /// <summary>
        /// Export sheets to PDF format (stub - API changed in Revit 2024+)
        /// </summary>
        public static string ExportSheetsToPdf(Document doc, string jsonPayload)
        {
            return JsonConvert.SerializeObject(new
            {
                status = "not_implemented",
                message = "PDF export API changed in Revit 2024+. Use Print dialog or implement new PDFExport API."
            });
        }
    }
}
