using Autodesk.Revit.DB;
using Newtonsoft.Json;
using System;

namespace RevitMCP.Routes
{
    public static class SunSettingsRoute
    {
        /// <summary>
        /// Exports sun and shadow settings from the active 3D view.
        /// Includes sun position, shadow settings, and date/time info.
        /// </summary>
        public static string ExportSunSettings(Document doc)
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

                // Get sun and shadow settings
                var sunSettings = view.SunAndShadowSettings;

                object sunData = null;
                if (sunSettings != null)
                {
                    // Get sun direction using SunDirectionXY (available in most Revit versions)
                    double azimuth = 180;  // Default: south
                    double altitude = 45;  // Default: 45 degrees

                    try
                    {
                        // Use Azimuth property if available (in radians, from East going CCW)
                        // Convert to degrees from North going CW (standard convention)
                        var sunAzimuthRad = sunSettings.Azimuth;
                        azimuth = 90 - (sunAzimuthRad * 180.0 / Math.PI);
                        if (azimuth < 0) azimuth += 360;

                        // Use Altitude property (in radians)
                        altitude = sunSettings.Altitude * 180.0 / Math.PI;
                    }
                    catch
                    {
                        // Properties not available in this version, use defaults
                    }

                    sunData = new
                    {
                        azimuth = Math.Round(azimuth, 2),
                        altitude = Math.Round(altitude, 2),
                        // Date and time settings
                        startTime = sunSettings.StartDateAndTime.ToString("yyyy-MM-dd HH:mm:ss"),
                        endTime = sunSettings.EndDateAndTime.ToString("yyyy-MM-dd HH:mm:ss"),
                        activeFrame = sunSettings.ActiveFrame,
                        numberOfFrames = sunSettings.NumberOfFrames
                    };
                }

                // Get project location for geographic sun calculation
                object locationData = null;
                try
                {
                    var projectLocation = doc.ActiveProjectLocation;
                    var siteLocation = projectLocation?.GetSiteLocation();

                    if (siteLocation != null)
                    {
                        locationData = new
                        {
                            latitude = Math.Round(siteLocation.Latitude * (180.0 / Math.PI), 4),
                            longitude = Math.Round(siteLocation.Longitude * (180.0 / Math.PI), 4),
                            timeZone = siteLocation.TimeZone
                        };
                    }
                }
                catch
                {
                    // Location not available
                }

                var result = new
                {
                    status = "ok",
                    viewName = view.Name,
                    sun = sunData,
                    location = locationData,
                    timestamp = DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss")
                };

                return JsonConvert.SerializeObject(result, Formatting.Indented);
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
