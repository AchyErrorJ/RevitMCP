using Autodesk.Revit.DB;
using Autodesk.Revit.UI;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;

namespace RevitMCP.Routes
{
    public static class ViewExportRoute
    {
        private const string DEFAULT_DIR = @"C:\Users\jerro\Desktop\channel_test";
        private const string PDF_DIR = @"C:\temp";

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

        /// <summary>
        /// Export views to PDF format
        /// </summary>
        public static string ExportPdf(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                
                JArray viewIdsArr = (JArray)data["view_ids"];
                string outputPath = data["output_path"]?.ToString();
                string paperSize = data["paper_size"]?.ToString() ?? "Letter";
                string orientation = data["orientation"]?.ToString() ?? "Auto";
                bool combineIntoSingle = data["combine_into_single"]?.Value<bool>() ?? true;

                if (viewIdsArr == null || viewIdsArr.Count == 0)
                    return JsonConvert.SerializeObject(new { error = "view_ids array required" });

                if (string.IsNullOrEmpty(outputPath))
                    outputPath = Path.Combine(PDF_DIR, $"export_{DateTime.Now:yyyyMMdd_HHmmss}.pdf");

                // Ensure directory exists
                Directory.CreateDirectory(Path.GetDirectoryName(outputPath));

                // Collect views to export
                List<View> viewsToExport = new List<View>();
                foreach (JToken idToken in viewIdsArr)
                {
                    ElementId viewId;
#if R2024_OR_GREATER
                    viewId = new ElementId(idToken.Value<long>());
#else
                    viewId = new ElementId(idToken.Value<int>());
#endif
                    View view = doc.GetElement(viewId) as View;
                    if (view != null)
                        viewsToExport.Add(view);
                }

                if (viewsToExport.Count == 0)
                    return JsonConvert.SerializeObject(new { error = "No valid views found" });

                // Set up PDF export options
                PDFExportOptions pdfOptions = new PDFExportOptions
                {
                    FileName = outputPath,
                    Combine = combineIntoSingle,
                    StopOnError = false
                };

                // Set paper size
                switch (paperSize.ToLower())
                {
                    case "letter":
                        pdfOptions.PaperFormat = PaperFormat.Letter;
                        break;
                    case "tabloid":
                        pdfOptions.PaperFormat = PaperFormat.Tabloid;
                        break;
                    case "a0":
                        pdfOptions.PaperFormat = PaperFormat.A0;
                        break;
                    case "a1":
                        pdfOptions.PaperFormat = PaperFormat.A1;
                        break;
                    case "a2":
                        pdfOptions.PaperFormat = PaperFormat.A2;
                        break;
                    case "a3":
                        pdfOptions.PaperFormat = PaperFormat.A3;
                        break;
                    case "a4":
                        pdfOptions.PaperFormat = PaperFormat.A4;
                        break;
                    default:
                        pdfOptions.PaperFormat = PaperFormat.Letter;
                        break;
                }

                // Set orientation
                switch (orientation.ToLower())
                {
                    case "portrait":
                        pdfOptions.PaperOrientation = PageOrientationType.Portrait;
                        break;
                    case "landscape":
                        pdfOptions.PaperOrientation = PageOrientationType.Landscape;
                        break;
                    default:
                        pdfOptions.PaperOrientation = PageOrientationType.Auto;
                        break;
                }

                // Export
                using (Transaction t = new Transaction(doc, "Export PDF"))
                {
                    t.Start();
                    
                    try
                    {
                        // Create view set
                        ViewSet viewSet = new ViewSet();
                        foreach (View v in viewsToExport)
                            viewSet.Insert(v);

                        doc.Export(outputPath, viewSet, pdfOptions);
                        t.Commit();
                    }
                    catch
                    {
                        t.RollBack();
                        throw;
                    }
                }

                // Verify file exists
                string actualPath = outputPath;
                if (!File.Exists(actualPath))
                {
                    // Revit might have created with different name
                    string dir = Path.GetDirectoryName(outputPath);
                    string baseName = Path.GetFileNameWithoutExtension(outputPath);
                    var pdfFiles = Directory.GetFiles(dir, $"{baseName}*.pdf");
                    if (pdfFiles.Length > 0)
                        actualPath = pdfFiles[0];
                }

                return JsonConvert.SerializeObject(new
                {
                    status = "success",
                    path = actualPath,
                    views_exported = viewsToExport.Count,
                    paper_size = paperSize,
                    orientation = orientation,
                    file_exists = File.Exists(actualPath)
                });
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Export sheets to PDF format
        /// </summary>
        public static string ExportSheetsToPdf(Document doc, string jsonPayload)
        {
            try
            {
                JObject data = JObject.Parse(jsonPayload);
                
                JArray sheetIdsArr = (JArray)data["sheet_ids"];
                string outputPath = data["output_path"]?.ToString();
                string namingPattern = data["naming_pattern"]?.ToString() ?? "{sheet_number}_{sheet_name}";
                bool combineIntoSingle = data["combine_into_single"]?.Value<bool>() ?? true;

                if (sheetIdsArr == null || sheetIdsArr.Count == 0)
                    return JsonConvert.SerializeObject(new { error = "sheet_ids array required" });

                if (string.IsNullOrEmpty(outputPath))
                    outputPath = Path.Combine(PDF_DIR, $"sheets_{DateTime.Now:yyyyMMdd_HHmmss}.pdf");

                // Ensure directory exists
                Directory.CreateDirectory(Path.GetDirectoryName(outputPath));

                // Collect sheets and their views
                List<ViewSheet> sheetsToExport = new List<ViewSheet>();
                List<View> viewsToExport = new List<View>();

                foreach (JToken idToken in sheetIdsArr)
                {
                    ElementId sheetId;
#if R2024_OR_GREATER
                    sheetId = new ElementId(idToken.Value<long>());
#else
                    sheetId = new ElementId(idToken.Value<int>());
#endif
                    ViewSheet sheet = doc.GetElement(sheetId) as ViewSheet;
                    if (sheet != null)
                    {
                        sheetsToExport.Add(sheet);
                        // Get all views on this sheet
                        foreach (ElementId viewId in sheet.GetAllPlacedViews())
                        {
                            View view = doc.GetElement(viewId) as View;
                            if (view != null)
                                viewsToExport.Add(view);
                        }
                    }
                }

                if (viewsToExport.Count == 0)
                    return JsonConvert.SerializeObject(new { error = "No views found on sheets" });

                // Set up PDF export options
                PDFExportOptions pdfOptions = new PDFExportOptions
                {
                    FileName = outputPath,
                    Combine = combineIntoSingle,
                    StopOnError = false,
                    PaperFormat = PaperFormat.Letter,
                    PaperOrientation = PageOrientationType.Auto
                };

                // Export
                using (Transaction t = new Transaction(doc, "Export Sheets to PDF"))
                {
                    t.Start();
                    
                    try
                    {
                        ViewSet viewSet = new ViewSet();
                        foreach (View v in viewsToExport)
                            viewSet.Insert(v);

                        doc.Export(outputPath, viewSet, pdfOptions);
                        t.Commit();
                    }
                    catch
                    {
                        t.RollBack();
                        throw;
                    }
                }

                return JsonConvert.SerializeObject(new
                {
                    status = "success",
                    path = outputPath,
                    sheets_exported = sheetsToExport.Count,
                    views_exported = viewsToExport.Count,
                    file_exists = File.Exists(outputPath)
                });
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { error = ex.Message });
            }
        }
    }
}
