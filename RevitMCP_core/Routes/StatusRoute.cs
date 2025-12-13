using System;
using System.Collections.Generic;
using Autodesk.Revit.DB;
using Newtonsoft.Json;

namespace RevitMCP.Routes
{
    public static class StatusRoute
    {
        public static string Status(Document doc)
        {
            var data = new
            {
                status = "active",
                message = "Revit MCP (C# Native) is running",
                model = doc.Title
            };
            return JsonConvert.SerializeObject(data);
        }

        public static string GetManifest(Document doc)
        {
            // Returns a list of all registered capabilities/routes.
            var capabilities = new Dictionary<string, List<string>>
            {
                { "Core", new List<string> { "/status/", "/model_info/", "/list_levels/", "/list_views/", "/execute_code/" } },
                { "Families", new List<string> { "/list_families/", "/place_family/", "/place_door/", "/place_window/", "/place_hosted_batch/" } },
                { "Walls", new List<string> { "/list_walls/", "/list_wall_types/", "/create_wall/", "/create_walls_batch/", "/modify_wall_height/" } },
                { "Roofs", new List<string> { "/list_roof_types/", "/create_roof/" } },
                { "Floors", new List<string> { "/list_floor_types/", "/create_floor/" } },
                { "Views", new List<string> { "/list_views/", "/create_floor_plan/", "/create_rcp/", "/create_section/", "/create_elevation/" } },
                { "Sheets", new List<string> { "/list_sheets/", "/create_sheet/", "/create_sheets_batch/", "/place_view_on_sheet/", "/place_views_batch/" } },
                { "Datum", new List<string> { "/create_level/", "/create_levels_batch/", "/create_grids_batch/", "/create_reference_plane/" } },
                { "Annotations", new List<string> { "/create_dimension/", "/create_text_note/", "/create_tag/" } },
                { "Rooms", new List<string> { "/create_room/", "/create_rooms_batch/" } },
                { "Schedules", new List<string> { "/create_schedule/", "/get_schedulable_fields/", "/add_schedule_field/" } },
                { "Parameters", new List<string> { "/get_element_parameters/", "/set_parameter/" } },
                { "Modeling", new List<string> { "/create_extrusion/" } },
                { "ModelLines", new List<string> { "/create_separation_lines/" } }
            };
            return JsonConvert.SerializeObject(capabilities);
        }
    }
}