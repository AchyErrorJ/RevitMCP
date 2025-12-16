using Autodesk.Revit.UI;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using RevitMCP.Handlers;
using RevitMCP.Routes;
using System;
using System.Diagnostics;

namespace RevitMCP
{
    // IExternalEventHandler is the magic interface that lets us talk to Revit from the outside
    public class RequestHandler : IExternalEventHandler
    {
        // A class to hold the data being passed between threads
        public class RequestData
        {
            public string Route { get; set; }
            public string JsonPayload { get; set; }
            // A "Promise" that lets the web server wait for the answer
            public System.Threading.Tasks.TaskCompletionSource<string> ResponseTask { get; set; }
        }

        public RequestData CurrentRequest { get; set; }

        // This method runs INSIDE the Revit context
        public void Execute(UIApplication app)
        {
            if (CurrentRequest == null) return;

            string responseJson = "";
            Stopwatch stopwatch = new Stopwatch();
            stopwatch.Start();

            try
            {
                // 1. Normalize the URL: Remove trailing slashes to avoid mismatch errors
                string currentRoute = CurrentRequest.Route.TrimEnd('/');

                LogStreamer.Log($"Executing route: {currentRoute}", "info");
                var doc = app.ActiveUIDocument.Document;

                // Log document info
                LogStreamer.Log($"Active document: {doc.Title}", "info");

                // Router Logic
                switch (currentRoute)
                {
                    // =========================================================
                    // 1. SYSTEM & STATUS
                    // =========================================================
                    case "/revit_mcp/status":
                        responseJson = Routes.StatusRoute.Status(doc);
                        break;
                    case "/revit_mcp/manifest":
                        responseJson = Routes.StatusRoute.GetManifest(doc);
                        break;
                    case "/revit_mcp/model_info":
                        responseJson = Routes.ModelRoute.GetModelInfo(doc);
                        break;

                    // =========================================================
                    // CAMERA EXPORT (for Channel Extractor UI)
                    // =========================================================
                    case "/revit_mcp/export_camera":
                        responseJson = Routes.CameraRoute.ExportCamera(doc);
                        break;

                    // =========================================================
                    // ELEMENT ID EXPORT (for per-element masking)
                    // =========================================================
                    case "/revit_mcp/export_element_ids":
                        LogStreamer.Log("Exporting element ID pass...", "info");
                        responseJson = Routes.ElementIdExportRoute.ExportElementIds(doc);
                        break;

                    // =========================================================
                    // SECTION BOX & SUN SETTINGS (for Renderer Sync)
                    // =========================================================
                    case "/revit_mcp/export_section_box":
                        responseJson = Routes.SectionBoxRoute.ExportSectionBox(doc);
                        break;

                    case "/revit_mcp/export_sun_settings":
                        responseJson = Routes.SunSettingsRoute.ExportSunSettings(doc);
                        break;

                    // =========================================================
                    // LIVE SYNC (Enscape-style real-time view sync)
                    // =========================================================
                    case "/revit_mcp/live_sync/start":
                        responseJson = LiveSyncManager.Start(app);
                        break;

                    case "/revit_mcp/live_sync/stop":
                        responseJson = LiveSyncManager.Stop();
                        break;

                    case "/revit_mcp/live_sync/status":
                        responseJson = LiveSyncManager.GetStatus();
                        break;

                    // =========================================================
                    // 2. SELECTION & GENERAL QUERY
                    // =========================================================
                    case "/revit_mcp/get_selection":
                        responseJson = Routes.ModelAdvancedRoute.GetSelection(app.ActiveUIDocument);
                        break;
                    case "/revit_mcp/select_elements":
                        responseJson = Routes.ModelAdvancedRoute.SelectElements(app.ActiveUIDocument, CurrentRequest.JsonPayload);
                        break;

                    case "/revit_mcp/list_elements":
                        responseJson = Routes.ElementsRoute.ListElementsByCategory(doc, CurrentRequest.JsonPayload);
                        break;

                    case "/revit_mcp/delete_elements":
                        responseJson = Routes.ElementsRoute.DeleteElements(doc, CurrentRequest.JsonPayload);
                        break;

                    case "/revit_mcp/search_types":
                        responseJson = Routes.SearchRoute.SearchTypes(doc, CurrentRequest.JsonPayload);
                        break;
                    
                    case "/revit_mcp/change_type":
                        LogStreamer.Log("Changing element type...", "info");
                        responseJson = Routes.ModelingRoutes.ChangeType(doc, CurrentRequest.JsonPayload);
                        break;

                    // =========================================================
                    // 3. DATUMS (Levels, Grids, Reference Planes)
                    // =========================================================
                    case "/revit_mcp/list_levels":
                        responseJson = Routes.ModelRoute.ListLevels(doc);
                        break;
                    case "/revit_mcp/create_level":
                    case "/revit_mcp/create_levels_batch":
                        LogStreamer.Log("Creating levels...", "info");
                        responseJson = Routes.LevelCreationRoute.CreateLevelsBatch(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/create_grids_batch":
                        LogStreamer.Log("Creating grids...", "info");
                        responseJson = Routes.DatumRoute.CreateGridsBatch(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/create_reference_plane":
                    case "/revit_mcp/family/create_ref_plane":
                        LogStreamer.Log("Creating reference plane...", "info");
                        responseJson = Routes.DatumRoute.CreateReferencePlane(doc, CurrentRequest.JsonPayload);
                        break;

                    // =========================================================
                    // 4. ARCHITECTURE (Walls, Floors, Roofs, Rooms)
                    // =========================================================
                    // DirectShape (Massing)
                    case "/revit_mcp/create_directshape_mass":
                        LogStreamer.Log("Creating DirectShape mass...", "info");
                        responseJson = Routes.ModelingRoutes.CreateExtrusion(doc, CurrentRequest.JsonPayload);
                        break;
                    // --- Walls ---
                    case "/revit_mcp/list_walls":
                        responseJson = Routes.WallsInfoRoute.ListWalls(doc);
                        break;
                    case "/revit_mcp/list_wall_types":
                        responseJson = Routes.WallsInfoRoute.ListWallTypes(doc);
                        break;
                    case "/revit_mcp/create_wall":
                        LogStreamer.Log("Creating single wall...", "info");
                        responseJson = Routes.WallsRoute.CreateWall(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/create_walls_batch":
                        LogStreamer.Log("Creating walls batch...", "info");
                        responseJson = Routes.WallsRoute.CreateWallsBatch(doc, CurrentRequest.JsonPayload);
                        break;
                    

                    // --- Floors ---
                    case "/revit_mcp/list_floor_types":
                        responseJson = Routes.FloorsRoute.ListFloorTypes(doc);
                        break;
                    case "/revit_mcp/create_floor":
                        LogStreamer.Log("Creating floor...", "info");
                        responseJson = Routes.FloorsRoute.CreateFloor(doc, CurrentRequest.JsonPayload);
                        break;

                    // --- Roofs ---
                    case "/revit_mcp/list_roof_types":
                        responseJson = Routes.RoofsRoute.ListRoofTypes(doc);
                        break;
                    case "/revit_mcp/create_roof":
                        LogStreamer.Log("Creating roof...", "info");
                        responseJson = Routes.RoofsRoute.CreateRoof(doc, CurrentRequest.JsonPayload);
                        break;

                    // --- Channel Rendering ---
                    case "/revit_mcp/export_view_for_channels":
                        LogStreamer.Log("Exporting view for channel rendering...", "info");
                        var channelPayload = JObject.Parse(CurrentRequest.JsonPayload);
                        var channelHandler = new ChannelExportHandler(doc);
                        var exportResult = channelHandler.ExportViewForChannels(
                            channelPayload["view_id"]?.ToString(),
                            channelPayload["format"]?.ToString() ?? "fbx"
                        );
                        responseJson = JsonConvert.SerializeObject(exportResult);
                        break;
                    // --- Rooms & Separation ---
                    case "/revit_mcp/create_room":
                        LogStreamer.Log("Creating single room...", "info");
                        responseJson = Routes.RoomsRoute.CreateRoom(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/create_rooms_batch":
                        LogStreamer.Log("Creating rooms batch...", "info");
                        responseJson = Routes.RoomsRoute.CreateRoomsBatch(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/create_separation_lines":
                        LogStreamer.Log("Creating separation lines...", "info");
                        responseJson = Routes.ModelLinesRoute.CreateSeparationLines(doc, CurrentRequest.JsonPayload);
                        break;

                    // =========================================================
                    // 5. COMPONENTS & FAMILIES (Doors, Windows, Furniture)
                    // =========================================================
                    case "/revit_mcp/list_families":
                        responseJson = Routes.PlacementRoute.ListFamilies(doc);
                        break;
                    case "/revit_mcp/load_family":
                        LogStreamer.Log("Loading family...", "info");
                        responseJson = Routes.FamilyLoadRoute.LoadFamily(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/place_family":
                        LogStreamer.Log("Placing family instance...", "info");
                        responseJson = Routes.PlacementRoute.PlaceFamily(doc, CurrentRequest.JsonPayload);
                        break;

                    // --- Hosted Elements (Doors/Windows) ---
                    case "/revit_mcp/place_door":
                    case "/revit_mcp/place_revit_door":
                        LogStreamer.Log("Placing door...", "info");
                        responseJson = Routes.PlacementRoute.PlaceHosted(doc, CurrentRequest.JsonPayload, "Door");
                        break;
                    case "/revit_mcp/place_window":
                    case "/revit_mcp/place_revit_window":
                        LogStreamer.Log("Placing window...", "info");
                        responseJson = Routes.PlacementRoute.PlaceHosted(doc, CurrentRequest.JsonPayload, "Window");
                        break;
                    case "/revit_mcp/place_hosted_batch":
                        LogStreamer.Log("Placing hosted elements batch...", "info");
                        responseJson = Routes.PlacementRoute.PlaceHostedBatch(doc, CurrentRequest.JsonPayload);
                        break;

                    // --- Component Type Lists ---
                    case "/revit_mcp/list_door_types":
                        responseJson = Routes.FamilyTypesRoute.ListDoorTypes(doc);
                        break;
                    case "/revit_mcp/list_window_types":
                        responseJson = Routes.FamilyTypesRoute.ListWindowTypes(doc);
                        break;
                    case "/revit_mcp/list_furniture_types":
                        responseJson = Routes.FamilyTypesRoute.ListFurnitureTypes(doc);
                        break;
                    case "/revit_mcp/list_ceiling_types":
                        responseJson = Routes.FamilyTypesRoute.ListCeilingTypes(doc);
                        break;

                    // =========================================================
                    // 6. VIEWS & SHEETS
                    // =========================================================
                    case "/revit_mcp/list_views":
                        responseJson = Routes.ViewsRoute.ListViews(doc);
                        break;
                    case "/revit_mcp/create_floor_plan":
                        responseJson = Routes.ViewsRoute.CreateFloorPlan(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/create_rcp":
                        responseJson = Routes.ViewsRoute.CreateRCP(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/create_section":
                        responseJson = Routes.ViewsRoute.CreateSection(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/create_elevation":
                        responseJson = Routes.ViewsRoute.CreateElevation(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/regenerate_view/":
                        responseJson = Routes.ViewsRoute.RegenerateView(doc, CurrentRequest.JsonPayload);
                        break;

                    // --- Sheets ---
                    case "/revit_mcp/list_sheets":
                        responseJson = Routes.SheetsRoute.ListSheets(doc);
                        break;
                    case "/revit_mcp/create_sheet":
                    case "/revit_mcp/create_sheets_batch":
                        LogStreamer.Log("Creating sheets...", "info");
                        responseJson = Routes.SheetsRoute.CreateSheetsBatch(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/place_view_on_sheet":
                    case "/revit_mcp/place_views_batch":
                        LogStreamer.Log("Placing views on sheets...", "info");
                        responseJson = Routes.SheetsRoute.PlaceViewsBatch(doc, CurrentRequest.JsonPayload);
                        break;

                    // =========================================================
                    // 7. ANNOTATION (Text, Tags, Dimensions)
                    // =========================================================
                    case "/revit_mcp/create_dimension":
                        LogStreamer.Log("Creating dimension...", "info");
                        responseJson = Routes.AnnotationsRoute.CreateDimension(doc, CurrentRequest.JsonPayload);
                        break;

                    // Text Notes
                    case "/revit_mcp/create_text_note":
                        LogStreamer.Log("Creating single text note...", "info");
                        responseJson = Routes.AnnotationsRoute.CreateTextNote(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/create_text_notes_batch":
                        LogStreamer.Log("Creating text notes batch...", "info");
                        responseJson = Routes.AnnotationsRoute.CreateTextNotesBatch(doc, CurrentRequest.JsonPayload);
                        break;

                    // Tags
                    case "/revit_mcp/create_tag":
                        LogStreamer.Log("Creating single tag...", "info");
                        responseJson = Routes.AnnotationsRoute.CreateTag(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/create_tags_batch":
                        LogStreamer.Log("Creating tags batch...", "info");
                        responseJson = Routes.AnnotationsRoute.CreateTagsBatch(doc, CurrentRequest.JsonPayload);
                        break;

                    // Schedules
                    case "/revit_mcp/create_schedule":
                        responseJson = Routes.SchedulesRoute.CreateSchedule(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/get_schedulable_fields":
                        responseJson = Routes.SchedulesRoute.GetSchedulableFields(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/add_schedule_field":
                        responseJson = Routes.SchedulesRoute.AddScheduleField(doc, CurrentRequest.JsonPayload);
                        break;

                    // =========================================================
                    // 8. ADVANCED MODELING & FAMILY EDITOR
                    // =========================================================

                    

                    // Parameters
                    case "/revit_mcp/get_element_parameters":
                        responseJson = Routes.ParametersRoute.GetElementParameters(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/set_parameter":
                        responseJson = Routes.ParametersRoute.SetParameter(doc, CurrentRequest.JsonPayload);
                        break;
                    
                    // Family Editor: List Templates
                    case "/revit_mcp/family/list_templates":
                        var templateResult = Routes.FamilySetupRoutes.ListTemplates(doc);
                        responseJson = JsonConvert.SerializeObject(templateResult);
                        break;

                    // Family Editor: Create New .rfa
                    case "/revit_mcp/family/create_new":
                        var setupData = Newtonsoft.Json.Linq.JObject.Parse(CurrentRequest.JsonPayload);
                        var createResult = Routes.FamilySetupRoutes.CreateNewFamily(doc, setupData);
                        responseJson = JsonConvert.SerializeObject(createResult);
                        break;

                    // Family Editor: Create Extrusion (Native)
                    case "/revit_mcp/family/create_extrusion":
                        LogStreamer.Log("Creating Family Extrusion...", "info");
                        responseJson = Routes.ModelingRoutes.CreateFamilyExtrusion(doc, CurrentRequest.JsonPayload);
                        break;

                    

                    // =========================================================
                    // DEFAULT CASE
                    // =========================================================
                    default:
                        LogStreamer.Log($"Unknown route: {currentRoute}", "warning");
                        responseJson = JsonConvert.SerializeObject(new { error = "Route not found: " + currentRoute });
                        break;
                }

                // Log successful completion with timing
                stopwatch.Stop();
                LogStreamer.Log($"Route completed in {stopwatch.ElapsedMilliseconds}ms", "metric");
                LogStreamer.Log($"Response sent for: {currentRoute}", "success");
            }
            catch (Exception ex)
            {
                stopwatch.Stop();
                LogStreamer.Log($"ERROR in {CurrentRequest.Route}: {ex.Message}", "error");
                responseJson = JsonConvert.SerializeObject(new { error = ex.Message, stack = ex.StackTrace });
            }
            finally
            {
                CurrentRequest.ResponseTask.SetResult(responseJson);
                CurrentRequest = null;
            }
        }

        public string GetName()
        {
            return "RevitMCP Handler";
        }
    }
}