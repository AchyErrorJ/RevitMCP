using Autodesk.Revit.DB;
using Autodesk.Revit.UI;
using Autodesk.Revit.UI.Events;
using Newtonsoft.Json;
using System;
using System.Net.Http;
using System.Text;
using System.Threading.Tasks;

namespace RevitMCP
{
    /// <summary>
    /// Manages live sync between Revit and the Python render server.
    /// Uses Revit's Idling event to continuously push camera/view updates.
    /// </summary>
    public static class LiveSyncManager
    {
        private static UIApplication _uiApp;
        private static bool _isEnabled = false;
        private static DateTime _lastUpdate = DateTime.MinValue;
        private static string _lastCameraHash = "";
        private static readonly HttpClient _httpClient = new HttpClient();

        // Configuration
        private static readonly int UPDATE_INTERVAL_MS = 100;  // 10 updates/sec max
        private static string PYTHON_SERVER_URL => $"{ServerConfig.RenderServerUrl}/api/live_sync";

        public static bool IsEnabled => _isEnabled;

        /// <summary>
        /// Start live sync - subscribes to Idling event
        /// </summary>
        public static string Start(UIApplication uiApp)
        {
            if (_isEnabled)
            {
                return JsonConvert.SerializeObject(new { status = "ok", message = "Live sync already running" });
            }

            try
            {
                _uiApp = uiApp;
                _uiApp.Idling += OnIdling;
                _isEnabled = true;
                _lastUpdate = DateTime.Now;

                return JsonConvert.SerializeObject(new
                {
                    status = "ok",
                    message = "Live sync started",
                    updateRate = $"{1000 / UPDATE_INTERVAL_MS} updates/sec"
                });
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { status = "error", message = ex.Message });
            }
        }

        /// <summary>
        /// Stop live sync - unsubscribes from Idling event
        /// </summary>
        public static string Stop()
        {
            if (!_isEnabled)
            {
                return JsonConvert.SerializeObject(new { status = "ok", message = "Live sync not running" });
            }

            try
            {
                if (_uiApp != null)
                {
                    _uiApp.Idling -= OnIdling;
                }
                _isEnabled = false;

                return JsonConvert.SerializeObject(new { status = "ok", message = "Live sync stopped" });
            }
            catch (Exception ex)
            {
                return JsonConvert.SerializeObject(new { status = "error", message = ex.Message });
            }
        }

        /// <summary>
        /// Get current status
        /// </summary>
        public static string GetStatus()
        {
            return JsonConvert.SerializeObject(new
            {
                status = "ok",
                enabled = _isEnabled,
                lastUpdate = _lastUpdate.ToString("HH:mm:ss.fff")
            });
        }

        /// <summary>
        /// Called on every Revit idle - throttled camera export
        /// </summary>
        private static void OnIdling(object sender, IdlingEventArgs e)
        {
            if (!_isEnabled) return;

            // Throttle updates
            var now = DateTime.Now;
            if ((now - _lastUpdate).TotalMilliseconds < UPDATE_INTERVAL_MS)
            {
                return;
            }

            try
            {
                var uiApp = sender as UIApplication;
                var doc = uiApp?.ActiveUIDocument?.Document;
                var view = doc?.ActiveView as View3D;

                if (view == null) return;

                // Get current camera data
                var cameraData = GetCameraData(view);
                var cameraHash = GetHash(cameraData);

                // Only send if camera changed
                if (cameraHash != _lastCameraHash)
                {
                    _lastCameraHash = cameraHash;
                    _lastUpdate = now;

                    // Add section box data
                    var syncData = new
                    {
                        camera = cameraData,
                        sectionBox = GetSectionBoxData(view),
                        viewName = view.Name,
                        timestamp = now.ToString("HH:mm:ss.fff")
                    };

                    // Fire and forget - don't block Revit
                    _ = PushToServerAsync(syncData);
                }
            }
            catch
            {
                // Don't crash Revit on errors
            }
        }

        private static object GetCameraData(View3D view)
        {
            var orientation = view.GetOrientation();

            // Convert to mm for Python side
            const double FEET_TO_MM = 304.8;

            return new
            {
                eye = new double[] {
                    orientation.EyePosition.X * FEET_TO_MM,
                    orientation.EyePosition.Y * FEET_TO_MM,
                    orientation.EyePosition.Z * FEET_TO_MM
                },
                forward = new double[] {
                    orientation.ForwardDirection.X,
                    orientation.ForwardDirection.Y,
                    orientation.ForwardDirection.Z
                },
                up = new double[] {
                    orientation.UpDirection.X,
                    orientation.UpDirection.Y,
                    orientation.UpDirection.Z
                },
                isPerspective = view.IsPerspective,
                fov = view.IsPerspective ? 0.785 : 0
            };
        }

        private static object GetSectionBoxData(View3D view)
        {
            if (!view.IsSectionBoxActive) return null;

            try
            {
                var box = view.GetSectionBox();
                var transform = box.Transform;

                const double FEET_TO_MM = 304.8;

                var minWorld = transform.OfPoint(box.Min);
                var maxWorld = transform.OfPoint(box.Max);

                return new
                {
                    enabled = true,
                    min = new double[] { minWorld.X * FEET_TO_MM, minWorld.Y * FEET_TO_MM, minWorld.Z * FEET_TO_MM },
                    max = new double[] { maxWorld.X * FEET_TO_MM, maxWorld.Y * FEET_TO_MM, maxWorld.Z * FEET_TO_MM }
                };
            }
            catch
            {
                return null;
            }
        }

        private static string GetHash(object data)
        {
            var json = JsonConvert.SerializeObject(data);
            return json.GetHashCode().ToString();
        }

        private static async Task PushToServerAsync(object data)
        {
            try
            {
                var json = JsonConvert.SerializeObject(data);
                var content = new StringContent(json, Encoding.UTF8, "application/json");
                await _httpClient.PostAsync(PYTHON_SERVER_URL, content);
            }
            catch
            {
                // Server might not be running - ignore
            }
        }
    }
}
