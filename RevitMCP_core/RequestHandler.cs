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
                var doc = app.ActiveUIDocument?.Document;

                // Log document info
                if (doc != null)
                    LogStreamer.Log($"Active document: {doc.Title}", "info");
                else
                    LogStreamer.Log("No active document", "warning");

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
                    // VIEW EXPORT (render current view as image)
                    // =========================================================
                    case "/revit_mcp/export_view":
                        LogStreamer.Log("Exporting view as image...", "info");
                        responseJson = Routes.ViewExportRoute.ExportView(doc, CurrentRequest.JsonPayload);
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

                    // --- Stairs ---
                    case "/revit_mcp/list_stair_types":
                        responseJson = Routes.StairsRoute.ListStairTypes(doc);
                        break;
                    case "/revit_mcp/list_stairs":
                        responseJson = Routes.StairsRoute.ListStairs(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/create_u_shaped_stair":
                        LogStreamer.Log("Creating U-shaped stair...", "info");
                        responseJson = Routes.StairsRoute.CreateUShapedStair(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/create_stair_by_run":
                        LogStreamer.Log("Creating straight stair...", "info");
                        responseJson = Routes.StairsRoute.CreateStairByRun(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/create_l_shaped_stair":
                        LogStreamer.Log("Creating L-shaped stair...", "info");
                        responseJson = Routes.StairsRoute.CreateLShapedStair(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/create_spiral_stair":
                        LogStreamer.Log("Creating spiral stair...", "info");
                        responseJson = Routes.StairsRoute.CreateSpiralStair(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/create_stair_by_sketch":
                        LogStreamer.Log("Creating stair from sketch...", "info");
                        responseJson = Routes.StairsRoute.CreateStairBySketch(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/get_stair_info":
                        responseJson = Routes.StairsRoute.GetStairInfo(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/modify_stair_properties":
                        LogStreamer.Log("Modifying stair properties...", "info");
                        responseJson = Routes.StairsRoute.ModifyStairProperties(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/add_stair_landing":
                        LogStreamer.Log("Adding stair landing...", "info");
                        responseJson = Routes.StairsRoute.AddStairLanding(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/check_stair_code":
                        responseJson = Routes.StairsRoute.CheckStairCodeCompliance(doc, CurrentRequest.JsonPayload);
                        break;

                    // --- Railings ---
                    case "/revit_mcp/list_railing_types":
                        responseJson = Routes.StairsRoute.ListRailingTypes(doc);
                        break;
                    case "/revit_mcp/list_railings":
                        responseJson = Routes.StairsRoute.ListRailings(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/create_railing":
                        LogStreamer.Log("Creating railing...", "info");
                        responseJson = Routes.StairsRoute.CreateRailing(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/create_railing_on_floor":
                        LogStreamer.Log("Creating railing on floor edge...", "info");
                        responseJson = Routes.StairsRoute.CreateRailingOnFloorEdge(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/modify_railing":
                        LogStreamer.Log("Modifying railing...", "info");
                        responseJson = Routes.StairsRoute.ModifyRailing(doc, CurrentRequest.JsonPayload);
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

                    // --- PDF Export ---
                    case "/revit_mcp/export_pdf":
                        LogStreamer.Log("Exporting views to PDF...", "info");
                        responseJson = Routes.ViewExportRoute.ExportPdf(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/export_sheets_to_pdf":
                        LogStreamer.Log("Exporting sheets to PDF...", "info");
                        responseJson = Routes.ViewExportRoute.ExportSheetsToPdf(doc, CurrentRequest.JsonPayload);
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
                    case "/revit_mcp/list_schedules":
                        responseJson = Routes.SchedulesRoute.ListSchedules(doc);
                        break;
                    case "/revit_mcp/get_schedule_data":
                        responseJson = Routes.SchedulesRoute.GetScheduleData(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/set_schedule_filter":
                        responseJson = Routes.SchedulesRoute.SetScheduleFilter(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/set_schedule_sorting":
                        responseJson = Routes.SchedulesRoute.SetScheduleSorting(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/set_schedule_grouping":
                        responseJson = Routes.SchedulesRoute.SetScheduleGrouping(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/delete_schedule":
                        responseJson = Routes.SchedulesRoute.DeleteSchedule(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/remove_schedule_field":
                        responseJson = Routes.SchedulesRoute.RemoveScheduleField(doc, CurrentRequest.JsonPayload);
                        break;

                    // Wall Types & Assemblies
                    case "/revit_mcp/create_wall_type":
                        responseJson = Routes.WallTypesRoute.CreateWallType(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/get_wall_type_layers":
                        responseJson = Routes.WallTypesRoute.GetWallTypeLayers(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/duplicate_wall_type":
                        responseJson = Routes.WallTypesRoute.DuplicateWallType(doc, CurrentRequest.JsonPayload);
                        break;
                    case "/revit_mcp/create_assembly_view":
                        responseJson = Routes.WallTypesRoute.CreateAssemblyView(doc, CurrentRequest.JsonPayload);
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

                    // Family Editor: Create New .rfa (uses UIApplication for proper activation)
                    case "/revit_mcp/family/create_new":
                        var setupData = Newtonsoft.Json.Linq.JObject.Parse(CurrentRequest.JsonPayload);
                        var createResult = Routes.FamilySetupRoutes.CreateNewFamily(app, setupData);
                        responseJson = JsonConvert.SerializeObject(createResult);
                        break;

                    // Family Editor: Open Family File
                    case "/revit_mcp/family/open":
                        var openData = JObject.Parse(CurrentRequest.JsonPayload);
                        var openResult = Routes.FamilySetupRoutes.OpenFamilyFile(app, openData);
                        responseJson = JsonConvert.SerializeObject(openResult);
                        break;

                    // Family Editor: Create Extrusion (Native)
                    case "/revit_mcp/family/create_extrusion":
                        LogStreamer.Log("Creating Family Extrusion...", "info");
                        responseJson = Routes.ModelingRoutes.CreateFamilyExtrusion(doc, CurrentRequest.JsonPayload);
                        break;

                    // =========================================================
                    // FAMILY PARAMETERS
                    // =========================================================
                    case "/revit_mcp/family/create_parameter":
                        LogStreamer.Log("Creating family parameter...", "info");
                        var paramData = JObject.Parse(CurrentRequest.JsonPayload);
                        var paramResult = Routes.FamilyParameterRoute.CreateParameter(doc, paramData);
                        responseJson = JsonConvert.SerializeObject(paramResult);
                        break;

                    case "/revit_mcp/family/set_parameter_value":
                        LogStreamer.Log("Setting family parameter value...", "info");
                        var setParamData = JObject.Parse(CurrentRequest.JsonPayload);
                        var setParamResult = Routes.FamilyParameterRoute.SetParameterValue(doc, setParamData);
                        responseJson = JsonConvert.SerializeObject(setParamResult);
                        break;

                    case "/revit_mcp/family/list_parameters":
                        LogStreamer.Log("Listing family parameters...", "info");
                        var listParamResult = Routes.FamilyParameterRoute.ListParameters(doc);
                        responseJson = JsonConvert.SerializeObject(listParamResult);
                        break;

                    case "/revit_mcp/family/create_type":
                        LogStreamer.Log("Creating family type...", "info");
                        var typeData = JObject.Parse(CurrentRequest.JsonPayload);
                        var typeResult = Routes.FamilyParameterRoute.CreateType(doc, typeData);
                        responseJson = JsonConvert.SerializeObject(typeResult);
                        break;

                    case "/revit_mcp/family/list_types":
                        LogStreamer.Log("Listing family types...", "info");
                        var listTypesResult = Routes.FamilyParameterRoute.ListTypes(doc);
                        responseJson = JsonConvert.SerializeObject(listTypesResult);
                        break;

                    case "/revit_mcp/family/set_current_type":
                        LogStreamer.Log("Setting current family type...", "info");
                        var setTypeData = JObject.Parse(CurrentRequest.JsonPayload);
                        var setTypeResult = Routes.FamilyParameterRoute.SetCurrentType(doc, setTypeData);
                        responseJson = JsonConvert.SerializeObject(setTypeResult);
                        break;

                    // =========================================================
                    // FAMILY VOIDS & ADVANCED GEOMETRY
                    // =========================================================
                    case "/revit_mcp/family/create_void":
                        LogStreamer.Log("Creating void extrusion...", "info");
                        var voidData = JObject.Parse(CurrentRequest.JsonPayload);
                        var voidResult = Routes.FamilyVoidRoute.CreateVoidExtrusion(doc, voidData);
                        responseJson = JsonConvert.SerializeObject(voidResult);
                        break;

                    case "/revit_mcp/family/cut_solid":
                        LogStreamer.Log("Cutting solid with void...", "info");
                        var cutData = JObject.Parse(CurrentRequest.JsonPayload);
                        var cutResult = Routes.FamilyVoidRoute.CutSolidWithVoid(doc, cutData);
                        responseJson = JsonConvert.SerializeObject(cutResult);
                        break;

                    case "/revit_mcp/family/create_blend":
                        LogStreamer.Log("Creating blend...", "info");
                        var blendData = JObject.Parse(CurrentRequest.JsonPayload);
                        var blendResult = Routes.FamilyVoidRoute.CreateBlend(doc, blendData);
                        responseJson = JsonConvert.SerializeObject(blendResult);
                        break;

                    case "/revit_mcp/family/create_sweep":
                        LogStreamer.Log("Creating sweep...", "info");
                        var sweepData = JObject.Parse(CurrentRequest.JsonPayload);
                        var sweepResult = Routes.FamilyVoidRoute.CreateSweep(doc, sweepData);
                        responseJson = JsonConvert.SerializeObject(sweepResult);
                        break;

                    // =========================================================
                    // FAMILY CONSTRAINTS & DIMENSIONS
                    // =========================================================
                    case "/revit_mcp/family/create_dimension":
                        LogStreamer.Log("Creating family dimension...", "info");
                        var dimData = JObject.Parse(CurrentRequest.JsonPayload);
                        var dimResult = Routes.FamilyConstraintRoute.CreateDimension(doc, dimData);
                        responseJson = JsonConvert.SerializeObject(dimResult);
                        break;

                    case "/revit_mcp/family/create_aligned_dimension":
                        LogStreamer.Log("Creating aligned dimension...", "info");
                        var alignDimData = JObject.Parse(CurrentRequest.JsonPayload);
                        var alignDimResult = Routes.FamilyConstraintRoute.CreateAlignedDimension(doc, alignDimData);
                        responseJson = JsonConvert.SerializeObject(alignDimResult);
                        break;

                    case "/revit_mcp/family/align_elements":
                        LogStreamer.Log("Aligning elements...", "info");
                        var alignData = JObject.Parse(CurrentRequest.JsonPayload);
                        var alignResult = Routes.FamilyConstraintRoute.AlignElements(doc, alignData);
                        responseJson = JsonConvert.SerializeObject(alignResult);
                        break;

                    case "/revit_mcp/family/lock_extrusion_end":
                        LogStreamer.Log("Locking extrusion end...", "info");
                        var lockData = JObject.Parse(CurrentRequest.JsonPayload);
                        var lockResult = Routes.FamilyConstraintRoute.LockExtrusionEnd(doc, lockData);
                        responseJson = JsonConvert.SerializeObject(lockResult);
                        break;

                    case "/revit_mcp/family/list_ref_planes":
                        LogStreamer.Log("Listing reference planes...", "info");
                        var refPlanesResult = Routes.FamilyConstraintRoute.ListReferencePlanes(doc);
                        responseJson = JsonConvert.SerializeObject(refPlanesResult);
                        break;

                    case "/revit_mcp/family/bind_dimension":
                        LogStreamer.Log("Binding dimension to parameter...", "info");
                        var bindData = JObject.Parse(CurrentRequest.JsonPayload);
                        var bindResult = Routes.FamilyConstraintRoute.BindDimensionToParameter(doc, bindData);
                        responseJson = JsonConvert.SerializeObject(bindResult);
                        break;

                    // =========================================================
                    // FAMILY DOCUMENT MANAGEMENT
                    // =========================================================
                    case "/revit_mcp/family/document_status":
                        LogStreamer.Log("Getting document status...", "info");
                        var docStatusResult = Routes.FamilyDocumentRoute.GetDocumentStatus(doc);
                        responseJson = JsonConvert.SerializeObject(docStatusResult);
                        break;

                    case "/revit_mcp/family/verify":
                        LogStreamer.Log("Verifying family document...", "info");
                        var verifyResult = Routes.FamilyDocumentRoute.VerifyFamilyDocument(doc);
                        responseJson = JsonConvert.SerializeObject(verifyResult);
                        break;

                    case "/revit_mcp/family/save":
                        LogStreamer.Log("Saving family...", "info");
                        var saveData = JObject.Parse(CurrentRequest.JsonPayload);
                        var saveResult = Routes.FamilyDocumentRoute.SaveFamily(doc, saveData);
                        responseJson = JsonConvert.SerializeObject(saveResult);
                        break;

                    case "/revit_mcp/family/load_into_project":
                        LogStreamer.Log("Loading family into project...", "info");
                        var loadData = JObject.Parse(CurrentRequest.JsonPayload);
                        var loadResult = Routes.FamilyDocumentRoute.LoadFamilyIntoProject(app, loadData);
                        responseJson = JsonConvert.SerializeObject(loadResult);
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