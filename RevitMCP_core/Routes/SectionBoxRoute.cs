using Autodesk.Revit.DB;
using Newtonsoft.Json;
using System;

namespace RevitMCP.Routes
{
    public static class SectionBoxRoute
    {
        /// <summary>
        /// Exports the section box from the active 3D view.
        /// Returns bounds in Revit internal units (feet).
        /// </summary>
        public static string ExportSectionBox(Document doc)
        {
            try
            {
                var view = doc.ActiveView as View3D;

                if (view == null)
                {
                    return JsonConvert.SerializeObject(new
                    {
                        status = "error",
                        message = "Active view is not a 3D view.",
                        activeViewType = doc.ActiveView?.ViewType.ToString()
                    });
                }

                if (!view.IsSectionBoxActive)
                {
                    return JsonConvert.SerializeObject(new
                    {
                        status = "ok",
                        enabled = false,
                        viewName = view.Name,
                        message = "No section box active on this view"
                    });
                }

                var sectionBox = view.GetSectionBox();
                var transform = sectionBox.Transform;

                // Get world-space bounds by transforming the local bounds
                var minLocal = sectionBox.Min;
                var maxLocal = sectionBox.Max;

                // Transform to world coordinates
                var minWorld = transform.OfPoint(minLocal);
                var maxWorld = transform.OfPoint(maxLocal);

                // Convert from feet to mm (matches mesh export units)
                const double FEET_TO_MM = 304.8;

                var result = new
                {
                    status = "ok",
                    enabled = true,
                    viewName = view.Name,
                    // World bounds in mm (for Python renderer)
                    min = new double[] {
                        minWorld.X * FEET_TO_MM,
                        minWorld.Y * FEET_TO_MM,
                        minWorld.Z * FEET_TO_MM
                    },
                    max = new double[] {
                        maxWorld.X * FEET_TO_MM,
                        maxWorld.Y * FEET_TO_MM,
                        maxWorld.Z * FEET_TO_MM
                    },
                    // Also include feet for reference
                    minFeet = new double[] { minWorld.X, minWorld.Y, minWorld.Z },
                    maxFeet = new double[] { maxWorld.X, maxWorld.Y, maxWorld.Z },
                    timestamp = DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss")
                };

                return JsonConvert.SerializeObject(result, Formatting.Indented);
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
