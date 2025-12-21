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
            if (doc == null)
            {
                var noDocData = new
                {
                    status = "active",
                    message = "Revit MCP (C# Native) is running",
                    model = "No document open",
                    document_type = "none",
                    is_family_document = false,
                    available_tools = "None (open a document first)"
                };
                return JsonConvert.SerializeObject(noDocData);
            }

            bool isFamilyDoc = doc.IsFamilyDocument;
            var data = new
            {
                status = "active",
                message = "Revit MCP (C# Native) is running",
                model = doc.Title,
                document_type = isFamilyDoc ? "family" : "project",
                is_family_document = isFamilyDoc,
                available_tools = isFamilyDoc ? "Family Editor tools" : "Project tools"
            };
            return JsonConvert.SerializeObject(data);
        }

        public static string GetManifest(Document doc)
        {
            if (doc == null)
            {
                var noDocResult = new
                {
                    document_type = "none",
                    is_family_document = false,
                    project_tools = new Dictionary<string, List<string>>(),
                    family_editor_tools = new Dictionary<string, List<string>>(),
                    note = "No document open. Open a project (.rvt) or family (.rfa) file to access tools."
                };
                return JsonConvert.SerializeObject(noDocResult);
            }

            bool isFamilyDoc = doc.IsFamilyDocument;

            // Project tools - work in project documents
            var projectTools = new Dictionary<string, List<string>>
            {
                { "Core", new List<string> { "/status/", "/model_info/", "/get_selection/", "/select_elements/" } },
                { "Families", new List<string> { "/list_families/", "/place_family/", "/place_door/", "/place_window/", "/place_hosted_batch/", "/load_family/" } },
                { "Walls", new List<string> { "/list_walls/", "/list_wall_types/", "/create_wall/", "/create_walls_batch/", "/modify_wall_height/" } },
                { "Roofs", new List<string> { "/list_roof_types/", "/create_roof/" } },
                { "Floors", new List<string> { "/list_floor_types/", "/create_floor/" } },
                { "Views", new List<string> { "/list_views/", "/create_floor_plan/", "/create_rcp/", "/create_section/", "/create_elevation/" } },
                { "Sheets", new List<string> { "/list_sheets/", "/create_sheet/", "/create_sheets_batch/", "/place_view_on_sheet/", "/place_views_batch/" } },
                { "Levels", new List<string> { "/list_levels/", "/create_level/", "/create_levels_batch/" } },
                { "Grids", new List<string> { "/create_grids_batch/", "/create_reference_plane/" } },
                { "Annotations", new List<string> { "/create_dimension/", "/create_text_note/", "/create_tag/" } },
                { "Rooms", new List<string> { "/create_room/", "/create_rooms_batch/" } },
                { "Schedules", new List<string> { "/create_schedule/", "/get_schedulable_fields/", "/add_schedule_field/" } },
                { "Parameters", new List<string> { "/get_element_parameters/", "/set_parameter/" } },
                { "Search", new List<string> { "/search_types/", "/change_type/" } },
                { "Elements", new List<string> { "/list_elements/", "/delete_elements/" } },
                { "Modeling", new List<string> { "/create_extrusion/" } },
                { "ModelLines", new List<string> { "/create_separation_lines/" } }
            };

            // Family Editor tools - ONLY work when a family document (.rfa) is open
            var familyEditorTools = new Dictionary<string, List<string>>
            {
                { "FamilySetup", new List<string> { "/family/list_templates/", "/family/create_new/", "/family/open/" } },
                { "FamilyGeometry", new List<string> { "/family/create_extrusion/", "/family/create_void/", "/family/cut_solid/", "/family/create_blend/", "/family/create_sweep/" } },
                { "FamilyParameters", new List<string> { "/family/create_parameter/", "/family/set_parameter_value/", "/family/list_parameters/", "/family/create_type/", "/family/list_types/", "/family/set_current_type/" } },
                { "FamilyConstraints", new List<string> { "/family/create_dimension/", "/family/create_aligned_dimension/", "/family/align_elements/", "/family/lock_extrusion_end/", "/family/list_ref_planes/", "/family/bind_dimension/", "/family/create_ref_plane/" } },
                { "FamilyDocument", new List<string> { "/family/document_status/", "/family/verify/", "/family/save/", "/family/load_into_project/" } }
            };

            var result = new
            {
                document_type = isFamilyDoc ? "family" : "project",
                is_family_document = isFamilyDoc,
                project_tools = projectTools,
                family_editor_tools = familyEditorTools,
                note = isFamilyDoc
                    ? "Family document is open. Family Editor tools are available. Project tools will NOT work."
                    : "Project document is open. Project tools are available. Family Editor tools will NOT work (open a .rfa file first)."
            };

            return JsonConvert.SerializeObject(result);
        }
    }
}
