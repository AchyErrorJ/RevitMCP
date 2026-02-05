# tool_modes.py
# Dynamic tool loading system for local LLM optimization
# Loads only relevant tools based on current task context

from typing import Dict, List, Set, Optional
import re

# =============================================================================
# TOOL MODE DEFINITIONS
# =============================================================================

TOOL_MODES = {
    "geometry": {
        "name": "Geometry Mode",
        "description": "Create walls, floors, roofs, rooms, and place elements",
        "icon": "cube",
        "tools": [
            # Creation
            "create_wall", "create_walls_batch", "create_floor", "create_roof",
            "create_roof_footprint", "create_room", "create_rooms_batch",
            "create_level", "create_levels_batch", "create_directshape_mass",
            # Placement
            "place_family", "place_door", "place_window", "place_hosted_batch",
            "load_family",
            # Listing (geometry related)
            "list_levels", "list_walls", "list_wall_types", "list_door_types",
            "list_window_types", "list_floor_types", "list_roof_types",
            "list_families", "list_furniture_types", "list_ceiling_types",
            # Discovery
            "analyze_geometry_bounds", "list_elements_by_category",
            "get_selected_elements", "select_elements",
            # Generation
            "generate_floor_plan_walls", "generate_layout_from_image",
        ],
        "triggers": [
            r"create.*(wall|floor|roof|room|house|building|layout)",
            r"place.*(door|window|furniture|family)",
            r"build.*",
            r"model.*",
            r"\d+\s*x\s*\d+",  # dimensions like "40x40"
            r"add.*(wall|floor|roof|room)",
        ]
    },

    "annotation": {
        "name": "Annotation Mode",
        "description": "Add dimensions, tags, text notes, and grids",
        "icon": "ruler",
        "tools": [
            # Dimensions & Tags
            "create_dimension", "create_dimensions_batch",
            "create_tag", "create_tags_batch", "tag_elements",
            "create_text_note",
            # Grids & Reference
            "create_grids_batch", "create_reference_plane",
            "create_room_separation_lines",
            # Listing
            "list_walls", "list_elements_by_category",
            "get_selected_elements", "select_elements",
        ],
        "triggers": [
            r"dimension", r"tag", r"annotate", r"label",
            r"grid", r"text.*note", r"add.*note",
        ]
    },

    "documentation": {
        "name": "Documentation Mode",
        "description": "Create views, sheets, and schedules",
        "icon": "file-text",
        "tools": [
            # Views
            "list_views", "create_floor_plan", "create_ceiling_plan",
            "create_section", "create_elevation",
            # Sheets
            "list_sheets", "create_sheet", "create_sheets_batch",
            "place_view_on_sheet", "place_views_batch",
            # Schedules
            "create_schedule", "list_schedules", "get_schedulable_fields",
            "add_schedule_fields", "set_schedule_filter", "set_schedule_grouping",
            "set_schedule_sorting", "get_schedule_data", "remove_schedule_field",
            "delete_schedule",
            # Export
            "export_camera",
        ],
        "triggers": [
            r"schedule", r"sheet", r"view", r"plan",
            r"section", r"elevation", r"document",
            r"export", r"print",
        ]
    },

    "assemblies": {
        "name": "Assembly Mode",
        "description": "Create and modify wall types, assemblies, and layer structures",
        "icon": "layers",
        "tools": [
            # Wall Types
            "list_wall_types", "list_wall_type_layers", "get_wall_type_layers",
            "create_wall_type", "duplicate_wall_type",
            # Assembly Views
            "create_assembly_view",
            # Parameters
            "get_element_parameters", "set_element_parameter",
            "change_type",
        ],
        "triggers": [
            r"wall.*type", r"assembly", r"layer",
            r"compound.*structure", r"duplicate.*type",
        ]
    },

    "physics": {
        "name": "Physics/Analysis Mode",
        "description": "Structural, thermal, acoustic, and lighting analysis",
        "icon": "zap",
        "tools": [
            # Structural
            "analyze_beam", "analyze_column", "analyze_floor_system",
            # Thermal
            "analyze_thermal_assembly", "calculate_heat_loss",
            # Lighting
            "analyze_daylighting", "calculate_electric_lighting",
            # Acoustic
            "analyze_wall_stc", "calculate_reverberation_time",
            # Materials & Assemblies
            "list_assembly_presets", "get_assembly_details",
            "list_materials", "estimate_fasteners",
            # IFC
            "check_ifc_support", "import_ifc_assemblies_tool",
        ],
        "triggers": [
            r"analy[sz]e", r"structural", r"thermal", r"heat.*loss",
            r"acoustic", r"stc", r"lighting", r"daylight",
            r"beam", r"column", r"joist", r"r-value",
        ]
    },

    "family_editor": {
        "name": "Family Editor Mode",
        "description": "Create and edit Revit families",
        "icon": "box",
        "tools": [
            # Family Management
            "list_family_templates", "create_new_family_document",
            "load_family_into_project", "open_family_file",
            "save_family", "get_family_document_status", "verify_family_document",
            # Geometry
            "create_family_extrusion", "create_family_void",
            "cut_solid_with_void", "create_family_blend",
            # Parameters
            "create_family_parameter", "set_family_parameter_value",
            "list_family_parameters",
            # Types
            "create_family_type", "list_family_types", "set_current_family_type",
            # Reference & Constraints
            "create_reference_plane_family", "create_family_dimension",
            "bind_dimension_to_parameter", "align_elements",
            "list_reference_planes",
            # Photo to Family
            "analyze_photo_for_family", "create_parametric_family_from_photo",
            "analyze_multiple_photos_for_family", "create_family_from_photo",
        ],
        "triggers": [
            r"family", r"create.*from.*photo", r"extrusion",
            r"parameter", r"template", r"\.rfa",
        ]
    },

    "data": {
        "name": "Data/Query Mode",
        "description": "Query model information, search, and status",
        "icon": "database",
        "tools": [
            # Status
            "get_revit_status", "get_status", "get_revit_model_info",
            "get_model_info", "get_server_manifest", "get_manifest",
            # Listing (all)
            "list_levels", "list_walls", "list_wall_types", "list_door_types",
            "list_window_types", "list_floor_types", "list_roof_types",
            "list_families", "list_views", "list_sheets", "list_elements",
            "list_elements_by_category", "list_schedules",
            # Selection
            "get_selected_elements", "select_elements",
            # Search
            "search_family_library", "index_family_library",
            # Parameters
            "get_element_parameters",
            # Documentation
            "get_tool_documentation", "list_documentation_topics",
            "list_available_tools",
        ],
        "triggers": [
            r"list", r"show", r"what", r"get", r"status",
            r"search", r"find", r"query",
        ]
    },

    "delete": {
        "name": "Delete Mode",
        "description": "Delete elements from the model",
        "icon": "trash",
        "tools": [
            "delete_element", "delete_elements", "delete_dimensions",
            "delete_schedule",
            # Need listing to find what to delete
            "list_elements_by_category", "get_selected_elements",
        ],
        "triggers": [
            r"delete", r"remove", r"clear",
        ]
    },
}

# Core tools always available in every mode
CORE_TOOLS = {
    "get_revit_status", "get_status", "list_levels",
    "list_available_tools", "get_server_manifest",
}


# =============================================================================
# MODE MANAGER CLASS
# =============================================================================

class ToolModeManager:
    """Manages tool visibility based on current mode"""

    def __init__(self):
        self.current_mode: Optional[str] = None
        self.active_tools: Set[str] = set()
        self._load_all_tools()

    def _load_all_tools(self):
        """Load all tools (default state)"""
        self.active_tools = set()
        for mode_config in TOOL_MODES.values():
            self.active_tools.update(mode_config["tools"])
        self.active_tools.update(CORE_TOOLS)

    def set_mode(self, mode_name: str) -> Dict:
        """Set the active tool mode"""
        if mode_name == "all":
            self._load_all_tools()
            self.current_mode = None
            return {
                "status": "success",
                "mode": "all",
                "message": "All tools enabled",
                "tool_count": len(self.active_tools)
            }

        if mode_name not in TOOL_MODES:
            return {
                "status": "error",
                "message": f"Unknown mode: {mode_name}",
                "available_modes": list(TOOL_MODES.keys())
            }

        mode_config = TOOL_MODES[mode_name]
        self.current_mode = mode_name
        self.active_tools = set(mode_config["tools"]) | CORE_TOOLS

        return {
            "status": "success",
            "mode": mode_name,
            "name": mode_config["name"],
            "description": mode_config["description"],
            "tool_count": len(self.active_tools),
            "tools": sorted(list(self.active_tools))
        }

    def add_mode(self, mode_name: str) -> Dict:
        """Add a mode's tools to current active tools (stacking)"""
        if mode_name not in TOOL_MODES:
            return {"status": "error", "message": f"Unknown mode: {mode_name}"}

        mode_config = TOOL_MODES[mode_name]
        self.active_tools.update(mode_config["tools"])

        return {
            "status": "success",
            "message": f"Added {mode_config['name']} tools",
            "tool_count": len(self.active_tools)
        }

    def detect_mode(self, user_message: str) -> Optional[str]:
        """Detect appropriate mode from user message"""
        message_lower = user_message.lower()

        # Check each mode's triggers
        mode_scores = {}
        for mode_name, mode_config in TOOL_MODES.items():
            score = 0
            for trigger in mode_config.get("triggers", []):
                if re.search(trigger, message_lower):
                    score += 1
            if score > 0:
                mode_scores[mode_name] = score

        if mode_scores:
            # Return mode with highest score
            best_mode = max(mode_scores, key=mode_scores.get)
            return best_mode

        return None

    def auto_set_mode(self, user_message: str) -> Dict:
        """Automatically detect and set mode based on user message"""
        detected_mode = self.detect_mode(user_message)

        if detected_mode:
            result = self.set_mode(detected_mode)
            result["auto_detected"] = True
            return result

        # No specific mode detected - use all tools
        self._load_all_tools()
        return {
            "status": "success",
            "mode": "all",
            "message": "No specific mode detected, all tools available",
            "auto_detected": True,
            "tool_count": len(self.active_tools)
        }

    def is_tool_active(self, tool_name: str) -> bool:
        """Check if a tool is currently active"""
        return tool_name in self.active_tools

    def get_active_tools(self) -> List[str]:
        """Get list of currently active tools"""
        return sorted(list(self.active_tools))

    def get_modes(self) -> Dict:
        """Get all available modes with their info"""
        modes = {}
        for mode_name, mode_config in TOOL_MODES.items():
            modes[mode_name] = {
                "name": mode_config["name"],
                "description": mode_config["description"],
                "icon": mode_config.get("icon", "tool"),
                "tool_count": len(mode_config["tools"]),
                "is_active": self.current_mode == mode_name
            }
        return {
            "current_mode": self.current_mode or "all",
            "modes": modes,
            "active_tool_count": len(self.active_tools)
        }

    def get_mode_tools(self, mode_name: str) -> List[str]:
        """Get tools for a specific mode"""
        if mode_name not in TOOL_MODES:
            return []
        return TOOL_MODES[mode_name]["tools"]


# =============================================================================
# COMPLETE ENDPOINT MAP (EXPANDED)
# =============================================================================
# Maps tool names to their C# API endpoints
# Python-side tools (physics, QBD, etc.) are handled by the orchestrator directly

COMPLETE_ENDPOINT_MAP = {
    # === GEOMETRY TOOLS ===
    "create_wall": "/revit_mcp/create_wall",
    "create_walls_batch": "/revit_mcp/create_walls_batch",
    "create_floor": "/revit_mcp/create_floor",
    "create_roof": "/revit_mcp/create_roof",
    "create_roof_footprint": "/revit_mcp/create_roof",
    "create_room": "/revit_mcp/create_room",
    "create_rooms_batch": "/revit_mcp/create_rooms_batch",
    "create_level": "/revit_mcp/create_level",
    "create_levels_batch": "/revit_mcp/create_levels_batch",
    "create_directshape_mass": "/revit_mcp/create_directshape_mass",
    "place_family": "/revit_mcp/place_family",
    "place_door": "/revit_mcp/place_door",
    "place_window": "/revit_mcp/place_window",
    "place_hosted_batch": "/revit_mcp/place_hosted_batch",
    "load_family": "/revit_mcp/load_family",

    # === STRUCTURAL TOOLS ===
    "create_beam": "/revit_mcp/structural/create_beam",
    "create_beams_batch": "/revit_mcp/structural/create_beams_batch",
    "create_beam_system": "/revit_mcp/structural/create_beam_system",
    "create_column": "/revit_mcp/structural/create_column",
    "create_columns_batch": "/revit_mcp/structural/create_columns_batch",
    "create_columns_at_grids": "/revit_mcp/structural/create_columns_at_grids",
    "create_brace": "/revit_mcp/structural/create_brace",
    "create_x_bracing": "/revit_mcp/structural/create_x_bracing",
    "list_beam_types": "/revit_mcp/structural/list_beam_types",
    "list_column_types": "/revit_mcp/structural/list_column_types",
    "list_brace_types": "/revit_mcp/structural/list_brace_types",
    "list_structural_elements": "/revit_mcp/structural/list_elements",
    "modify_beam": "/revit_mcp/structural/modify_beam",
    "create_isolated_foundation": "/revit_mcp/structural/create_foundation",
    "create_wall_foundation": "/revit_mcp/structural/create_wall_foundation",
    "create_slab_foundation": "/revit_mcp/structural/create_slab_foundation",
    "list_foundation_types": "/revit_mcp/structural/list_foundation_types",

    # === STAIR TOOLS ===
    "create_stair_by_run": "/revit_mcp/stairs/create_by_run",
    "create_u_shaped_stair": "/revit_mcp/stairs/create_u_shaped",
    "create_l_shaped_stair": "/revit_mcp/stairs/create_l_shaped",
    "create_spiral_stair": "/revit_mcp/stairs/create_spiral",
    "list_stair_types": "/revit_mcp/stairs/list_types",
    "list_stairs": "/revit_mcp/stairs/list",
    "create_railing": "/revit_mcp/stairs/create_railing",
    "create_railing_on_floor_edge": "/revit_mcp/stairs/create_railing_on_edge",
    "list_railing_types": "/revit_mcp/stairs/list_railing_types",
    "list_railings": "/revit_mcp/stairs/list_railings",
    "add_stair_landing": "/revit_mcp/stairs/add_landing",

    # === CURTAIN WALL TOOLS ===
    "create_curtain_wall": "/revit_mcp/curtain/create_wall",
    "create_curved_curtain_wall": "/revit_mcp/curtain/create_curved",
    "list_curtain_wall_types": "/revit_mcp/curtain/list_types",
    "list_curtain_walls": "/revit_mcp/curtain/list",
    "add_curtain_grid_line": "/revit_mcp/curtain/add_grid_line",
    "add_curtain_grid_lines_evenly": "/revit_mcp/curtain/add_grid_lines_evenly",
    "add_mullion": "/revit_mcp/curtain/add_mullion",
    "add_all_mullions": "/revit_mcp/curtain/add_all_mullions",
    "list_mullion_types": "/revit_mcp/curtain/list_mullion_types",
    "change_mullion_type": "/revit_mcp/curtain/change_mullion_type",
    "change_curtain_panel_type": "/revit_mcp/curtain/change_panel_type",
    "replace_panel_with_door": "/revit_mcp/curtain/replace_panel_with_door",
    "list_curtain_panel_types": "/revit_mcp/curtain/list_panel_types",
    "create_curtain_system_by_face": "/revit_mcp/curtain/create_by_face",

    # === EXPORT TOOLS ===
    "export_dwg": "/revit_mcp/export/dwg",
    "export_dwg_sheets": "/revit_mcp/export/dwg_sheets",
    "list_dwg_export_setups": "/revit_mcp/export/list_dwg_setups",
    "export_pdf": "/revit_mcp/export/pdf",
    "export_sheets_to_pdf": "/revit_mcp/export/sheets_to_pdf",
    "print_to_pdf": "/revit_mcp/export/print_pdf",
    "export_ifc": "/revit_mcp/export/ifc",
    "export_ifc_with_mapping": "/revit_mcp/export/ifc_mapped",
    "export_image": "/revit_mcp/export/image",
    "export_images_batch": "/revit_mcp/export/images_batch",
    "export_fbx": "/revit_mcp/export/fbx",

    # === IMPORT TOOLS ===
    "import_cad": "/revit_mcp/import/cad",
    "link_cad": "/revit_mcp/import/link_cad",
    "list_linked_cad": "/revit_mcp/import/list_linked_cad",
    "reload_cad_link": "/revit_mcp/import/reload_cad",
    "get_cad_layers": "/revit_mcp/import/cad_layers",
    "link_revit": "/revit_mcp/import/link_revit",
    "list_revit_links": "/revit_mcp/import/list_revit_links",
    "link_point_cloud": "/revit_mcp/import/link_point_cloud",
    "list_point_clouds": "/revit_mcp/import/list_point_clouds",
    "set_point_cloud_visibility": "/revit_mcp/import/point_cloud_visibility",
    "import_image": "/revit_mcp/import/image",
    "import_ifc": "/revit_mcp/import/ifc",

    # === VIEW FILTER TOOLS ===
    "create_rule_filter": "/revit_mcp/filters/create_rule",
    "create_parameter_filter": "/revit_mcp/filters/create_parameter",
    "add_filter_to_view": "/revit_mcp/filters/add_to_view",
    "list_view_filters": "/revit_mcp/filters/list",
    "set_filter_overrides": "/revit_mcp/filters/set_overrides",
    "set_category_visibility": "/revit_mcp/filters/category_visibility",
    "set_category_overrides": "/revit_mcp/filters/category_overrides",
    "set_element_override": "/revit_mcp/filters/element_override",
    "hide_elements_in_view": "/revit_mcp/filters/hide_elements",
    "isolate_elements_in_view": "/revit_mcp/filters/isolate_elements",
    "list_view_templates": "/revit_mcp/filters/list_templates",
    "apply_view_template": "/revit_mcp/filters/apply_template",
    "create_view_template_from_view": "/revit_mcp/filters/create_template",

    # === DETAIL TOOLS ===
    "create_detail_line": "/revit_mcp/detail/create_line",
    "create_detail_lines_batch": "/revit_mcp/detail/create_lines_batch",
    "create_detail_polyline": "/revit_mcp/detail/create_polyline",
    "create_detail_arc": "/revit_mcp/detail/create_arc",
    "create_filled_region": "/revit_mcp/detail/create_filled_region",
    "create_filled_region_with_openings": "/revit_mcp/detail/create_filled_region_openings",
    "list_filled_region_types": "/revit_mcp/detail/list_filled_region_types",
    "list_line_styles": "/revit_mcp/detail/list_line_styles",
    "change_line_style": "/revit_mcp/detail/change_line_style",
    "place_detail_component": "/revit_mcp/detail/place_component",
    "create_drafting_view": "/revit_mcp/detail/create_drafting_view",
    "list_drafting_views": "/revit_mcp/detail/list_drafting_views",

    # === DATA/LISTING TOOLS ===
    "list_levels": "/revit_mcp/list_levels",
    "list_walls": "/revit_mcp/list_walls",
    "list_wall_types": "/revit_mcp/list_wall_types",
    "list_door_types": "/revit_mcp/list_door_types",
    "list_window_types": "/revit_mcp/list_window_types",
    "list_floor_types": "/revit_mcp/list_floor_types",
    "list_roof_types": "/revit_mcp/list_roof_types",
    "list_families": "/revit_mcp/list_families",
    "list_ceiling_types": "/revit_mcp/list_ceiling_types",
    "list_furniture_types": "/revit_mcp/list_furniture_types",
    "list_views": "/revit_mcp/list_views",
    "list_sheets": "/revit_mcp/list_sheets",
    "list_elements": "/revit_mcp/list_elements",
    "list_elements_by_category": "/revit_mcp/list_elements",
    "list_wall_ids": "/revit_mcp/list_elements",
    "list_door_ids": "/revit_mcp/list_elements",
    "list_window_ids": "/revit_mcp/list_elements",
    "list_dimensions": "/revit_mcp/list_elements",

    # === STATUS/INFO TOOLS ===
    "get_status": "/revit_mcp/status",
    "get_revit_status": "/revit_mcp/status",
    "get_revit_model_info": "/revit_mcp/model_info",
    "get_model_info": "/revit_mcp/model_info",
    "get_server_manifest": "/revit_mcp/manifest",
    "get_manifest": "/revit_mcp/manifest",
    "get_selected_elements": "/revit_mcp/get_selection",
    "select_elements": "/revit_mcp/select_elements",
    "get_element_parameters": "/revit_mcp/get_element_parameters",
    "set_element_parameter": "/revit_mcp/set_parameter",
    "change_type": "/revit_mcp/change_type",

    # === ANNOTATION TOOLS ===
    "create_tag": "/revit_mcp/create_tags_batch",
    "create_tags_batch": "/revit_mcp/create_tags_batch",
    "tag_elements": "/revit_mcp/create_tags_batch",
    "create_text_note": "/revit_mcp/create_text_notes_batch",
    "create_dimension": "/revit_mcp/create_dimension",
    "create_dimensions_batch": "/revit_mcp/create_dimensions_batch",
    "create_grids_batch": "/revit_mcp/create_grids_batch",
    "create_reference_plane": "/revit_mcp/create_reference_plane",
    "create_room_separation_lines": "/revit_mcp/create_room_separation_lines",

    # === VIEW TOOLS ===
    "create_floor_plan": "/revit_mcp/create_floor_plan",
    "create_ceiling_plan": "/revit_mcp/create_ceiling_plan",
    "create_section": "/revit_mcp/create_section",
    "create_elevation": "/revit_mcp/create_elevation",

    # === SHEET TOOLS ===
    "create_sheet": "/revit_mcp/create_sheet",
    "create_sheets_batch": "/revit_mcp/create_sheets_batch",
    "place_view_on_sheet": "/revit_mcp/place_view_on_sheet",
    "place_views_batch": "/revit_mcp/place_views_batch",

    # === SCHEDULE TOOLS ===
    "create_schedule": "/revit_mcp/create_schedule",
    "list_schedules": "/revit_mcp/list_schedules",
    "get_schedulable_fields": "/revit_mcp/get_schedulable_fields",
    "add_schedule_fields": "/revit_mcp/add_schedule_field",
    "set_schedule_filter": "/revit_mcp/set_schedule_filter",
    "set_schedule_grouping": "/revit_mcp/set_schedule_grouping",
    "set_schedule_sorting": "/revit_mcp/set_schedule_sorting",
    "get_schedule_data": "/revit_mcp/get_schedule_data",
    "remove_schedule_field": "/revit_mcp/remove_schedule_field",
    "delete_schedule": "/revit_mcp/delete_schedule",

    # === ASSEMBLY/WALL TYPE TOOLS ===
    "list_wall_type_layers": "/revit_mcp/get_wall_type_layers",
    "get_wall_type_layers": "/revit_mcp/get_wall_type_layers",
    "create_wall_type": "/revit_mcp/create_wall_type",
    "duplicate_wall_type": "/revit_mcp/duplicate_wall_type",
    "create_assembly_view": "/revit_mcp/create_assembly_view",

    # === DELETE TOOLS ===
    "delete_element": "/revit_mcp/delete_elements",
    "delete_elements": "/revit_mcp/delete_elements",
    "delete_dimensions": "/revit_mcp/delete_elements",

    # === GENERATION TOOLS ===
    "generate_floor_plan_walls": "/revit_mcp/generate_floor_plan_walls",

    # === CAMERA/EXPORT ===
    "export_camera": "/revit_mcp/export_camera",

    # === FAMILY EDITOR TOOLS ===
    "list_family_templates": "/revit_mcp/family/list_templates",
    "create_new_family_document": "/revit_mcp/family/create_new",
    "create_family_extrusion": "/revit_mcp/family/create_extrusion",
    "load_family_into_project": "/revit_mcp/family/load_into_project",
    "create_reference_plane_family": "/revit_mcp/family/create_ref_plane",
    "create_family_parameter": "/revit_mcp/family/create_parameter",
    "set_family_parameter_value": "/revit_mcp/family/set_parameter_value",
    "list_family_parameters": "/revit_mcp/family/list_parameters",
    "create_family_type": "/revit_mcp/family/create_type",
    "list_family_types": "/revit_mcp/family/list_types",
    "set_current_family_type": "/revit_mcp/family/set_current_type",
    "create_family_void": "/revit_mcp/family/create_void",
    "cut_solid_with_void": "/revit_mcp/family/cut_solid",
    "create_family_blend": "/revit_mcp/family/create_blend",
    "create_family_dimension": "/revit_mcp/family/create_dimension",
    "bind_dimension_to_parameter": "/revit_mcp/family/bind_dimension",
    "align_elements": "/revit_mcp/family/align_elements",
    "list_reference_planes": "/revit_mcp/family/list_ref_planes",
    "open_family_file": "/revit_mcp/family/open",
    "get_family_document_status": "/revit_mcp/family/document_status",
    "verify_family_document": "/revit_mcp/family/verify",
    "save_family": "/revit_mcp/family/save",

    # === PHYSICS/ANALYSIS TOOLS (handled internally, no C# endpoint) ===
    # These are computed in Python, not routed to C#

    # === SEARCH/LIBRARY TOOLS ===
    "search_family_library": "/revit_mcp/search_family_library",
    "index_family_library": "/revit_mcp/index_family_library",
}


# Global instance
_mode_manager = None

def get_mode_manager() -> ToolModeManager:
    """Get or create the global mode manager instance"""
    global _mode_manager
    if _mode_manager is None:
        _mode_manager = ToolModeManager()
    return _mode_manager
