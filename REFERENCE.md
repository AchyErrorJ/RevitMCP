# RevitMCP Reference Guide

Quick reference for all templates, commands, and tools available in AriA (RevitMCP).

---

## Table of Contents

1. [Templates (Voice Commands)](#templates-voice-commands)
2. [Direct Commands](#direct-commands)
3. [Tool Modules](#tool-modules)
4. [Smart Tool Selector Keywords](#smart-tool-selector-keywords)

---

## Templates (Voice Commands)

Templates are pre-built workflows that execute multiple tools in sequence. Use natural language to trigger them.

### Geometry Creation

| Template | Triggers | Description |
|----------|----------|-------------|
| **House/Structure** | `house`, `building`, `structure` | Create a basic building shell with walls. Add dimensions like "40x30 house" |
| **Room Layout** | `X bed Y bath`, `room layout:` | Create floor plan with rooms. Examples: "35x25 2 bed 1 bath", "room layout: entry, kitchen, living" |
| **Foundation** | `foundation`, `footing`, `weeping tile`, `foundation wall` | Create foundation walls and footings below grade |
| **Interior Fit-Out** | `fit out`, `fit-out`, `fitout`, `partition interior`, `subdivide shell` | Add interior partitions to existing shell |
| **Partition Within Existing** | `within existing`, `inside existing`, `partition existing`, `subdivide` | Create partitions inside existing walls |

### Discovery & Analysis

| Template | Triggers | Description |
|----------|----------|-------------|
| **Geometry Discovery** | `analyze geometry`, `discover geometry`, `find geometry`, `existing walls`, `building footprint` | Analyze existing model geometry and bounds |
| **Window Discovery** | `find windows`, `window locations`, `list windows`, `dimension windows` | Get window positions grouped by host wall |
| **Door Discovery** | `find doors`, `door locations`, `list doors`, `dimension doors` | Get door positions grouped by host wall |
| **Window Geometry** | `window geometry`, `window details`, `window sill`, `window head` | Get detailed window geometry including sill/head heights |
| **Type Discovery** | `list types`, `available types`, `show types`, `what types` | List available element types (walls, doors, windows, etc.) |

### Schedules

| Template | Triggers | Description |
|----------|----------|-------------|
| **Material Schedule** | `material schedule`, `material takeoff`, `materials list`, `material quantities` | Create material takeoff schedule |
| **Door/Window Schedule** | `door schedule`, `window schedule`, `opening schedule` | Create door and/or window schedules |
| **Room Finish Schedule** | `finish schedule`, `room finishes`, `room finish schedule` | Create room finish legend |

### Analysis

| Template | Triggers | Description |
|----------|----------|-------------|
| **Structural Analysis** | `structural analysis`, `analyze structure`, `frame analysis`, `beam check`, `column check` | Analyze beams, columns, and fastener requirements |
| **Thermal Analysis** | `thermal analysis`, `heat loss`, `r-value`, `thermal performance`, `envelope analysis` | Analyze thermal performance and heat loss |
| **Lighting Analysis** | `lighting analysis`, `daylight analysis`, `daylighting`, `lux levels`, `illumination` | Analyze natural and electric lighting |
| **Acoustic Analysis** | `acoustic analysis`, `acoustics`, `stc rating`, `reverberation`, `rt60` | Analyze sound transmission and reverb |

### Documentation

| Template | Triggers | Description |
|----------|----------|-------------|
| **CD Set** | `cd set`, `construction documents`, `drawing set`, `documentation package` | Create complete drawing set (plans, elevations, sections, sheets) |
| **Floor Plan Documentation** | `document floor plan`, `annotate floor`, `document level` | Create annotated floor plan with dimensions and tags |
| **Dimension** | `dimension`, `dim`, `measure` | Auto-dimension walls, rooms, and openings |
| **Elevation Dimension** | `dimension elevation`, `elevation dims`, `dim elevation` | Add dimensions to elevation views |
| **Tagging** | `tag`, `annotate`, `label` | Auto-tag elements (walls, doors, windows, rooms) |

### Detail & Assembly

| Template | Triggers | Description |
|----------|----------|-------------|
| **List Assemblies** | `list assemblies`, `available assemblies`, `wall assemblies` | Show available construction assemblies |
| **Explosion View** | `explosion view`, `explode wall`, `exploded view`, `show layers` | Create exploded view of wall assembly |
| **Section Detail** | `section detail`, `wall section`, `detail section` | Generate construction section detail |

### Vision & AI

| Template | Triggers | Description |
|----------|----------|-------------|
| **Family from Photo** | `create family from image/photo`, `build family from picture` | Create Revit family from uploaded photo |
| **Sketch to Walls** | `sketch`, `drawing`, `traced` + `walls/layout/floor plan` | Convert sketch image to Revit walls |
| **Render Pipeline** | `render pipeline`, `ai render`, `extract channels`, `channel extraction` | AI-enhanced rendering with depth/normal extraction |

### Room Creation

| Template | Triggers | Description |
|----------|----------|-------------|
| **Room Creation** | `create rooms`, `add rooms`, `place rooms`, `room boundaries` | Create room elements with separation lines |

### Stairs & Railings

| Template | Triggers | Description |
|----------|----------|-------------|
| **Straight Stair** | `straight stair`, `create stair`, `add stair`, `stair run` | Create a straight-run stair between levels |
| **U-Shaped Stair** | `u-shaped stair`, `u stair`, `switchback stair` | Create a U-shaped stair with landing |
| **L-Shaped Stair** | `l-shaped stair`, `l stair`, `corner stair`, `90 degree stair` | Create an L-shaped stair with corner landing |
| **Spiral Stair** | `spiral stair`, `curved stair`, `circular stair`, `winding stair` | Create a spiral/curved stair |
| **Stair Info** | `stair info`, `stair details`, `stair properties` | Get detailed stair information |
| **Code Check** | `code check`, `stair code`, `ibc stair`, `check compliance` | Check stair against building code |
| **Railing** | `railing`, `guardrail`, `handrail`, `add railing` | Create railings along path or stair |
| **Railing on Floor** | `railing on floor`, `floor railing`, `edge railing` | Create railing on floor edge |

### System & Configuration

| Template | Triggers | Description |
|----------|----------|-------------|
| **Status** | `status`, `info`, `model info`, `revit status`, `health` | Check Revit connection status |
| **Help** | `help`, `what can you do`, `list tools`, `available tools`, `capabilities` | Show available tools and templates |
| **Model Config** | `show models`, `model config`, `configure models`, `test models` | View/configure LLM model settings |

---

## Direct Commands

These commands bypass LLM planning and execute immediately:

### Status & Info
- `status`, `revit status` - Check Revit connection
- `model info` - Get current model information
- `manifest` - Get server manifest
- `system info`, `how many tools`, `tool count` - Get tool count and categories

### Discovery
- `list walls` - List all walls
- `list levels` - List all levels
- `list views` - List all views
- `list sheets` - List all sheets
- `list families` - List loaded families
- `list schedules` - List schedules

### Type Discovery
- `list wall types` - Available wall types
- `list door types` - Available door types
- `list window types` - Available window types
- `list floor types` - Available floor types
- `list roof types` - Available roof types

### Tools & Modes
- `list tools`, `available tools`, `show tools` - List all tools
- `list categories` - List tool categories
- `help`, `what can you do` - Show capabilities
- `list modes`, `show modes` - List available modes
- `current mode` - Show current mode
- `switch to X mode` - Change mode

### Selection
- `get selection`, `what is selected` - Get selected elements

---

## Tool Modules

Tools are organized into modules. Total: ~282 tools.

### Core Modules (Always Loaded)

#### geometry_tools
Basic geometry creation and manipulation:
- `create_wall`, `create_walls_batch`, `list_walls`, `list_wall_types`
- `create_floor`, `create_floor_opening`, `list_floors`, `list_floor_types`
- `create_roof`, `list_roof_types`
- `create_level`, `create_levels_batch`, `list_levels`
- `place_door`, `list_door_types`, `list_doors`
- `place_window`, `list_window_types`, `list_windows`
- `create_grid`, `create_grids_batch`, `list_grids`
- `create_room`, `list_rooms`, `get_room_boundaries`
- `delete_elements`, `move_element`, `copy_element`, `rotate_element`

#### annotation_tools
Dimensioning, tagging, and text:
- `create_dimension`, `create_aligned_dimension`
- `tag_element`, `tag_all_in_view`, `list_tag_types`
- `create_text_note`, `list_text_types`

#### data_tools
Data management and knowledge base:
- `get_element_parameters`, `set_element_parameter`, `list_parameters`
- Knowledge base queries and caching

#### agent_tools
Agent workflow and vision processing:
- `generate_layout_from_image` - Vision-based floor plan generation
- `create_family_from_photo` - Photo to family workflow
- `analyze_geometry_bounds` - Calculate building bounds

#### documentation_tools
View and sheet creation:
- `create_floor_plan`, `create_section`, `create_elevation`, `create_3d_view`
- `create_sheet`, `create_sheets_batch`, `list_sheets`, `place_view_on_sheet`
- `list_views`, `list_view_templates`, `apply_view_template`

### Extended Modules

#### family_editor_tools
Family creation and editing

#### physics_tools (~12 tools)
Structural and thermal analysis:
- `analyze_beam`, `analyze_column`, `estimate_fasteners`
- `analyze_thermal_assembly`, `calculate_heat_loss`, `get_assembly_details`
- `list_assembly_presets`

#### camera_tools (1 tool)
Camera and view positioning

#### channel_extractor_tools (4 tools)
Render channel extraction:
- `export_view_for_channels`, `render_channels_from_view`
- `enhance_render`

#### auto_dimensions (4 tools)
Automatic dimensioning:
- `auto_dimension_all` - Dimension everything
- `auto_dimension_walls` - Dimension walls only
- `auto_dimension_rooms` - Dimension rooms only
- `auto_dimension_openings` - Dimension doors/windows

#### demo_workflows (3 tools)
Demo and testing workflows

#### export_tools (14 tools)
File export:
- `export_dwg`, `export_dwg_sheets`, `list_dwg_export_setups`
- `export_pdf`, `export_sheets_to_pdf`, `print_to_pdf`
- `export_ifc`, `export_ifc_with_mapping`
- `export_image`, `export_images_batch`
- `export_fbx`
- `export_schedule_to_csv`, `export_schedule_to_excel`

#### stair_tools (18 tools)
Stairs and railings:
- `list_stair_types`, `list_stairs`, `list_railing_types`, `list_railings`
- `create_stair_by_run`, `create_stair_by_sketch`
- `create_u_shaped_stair`, `create_l_shaped_stair`, `create_spiral_stair`
- `modify_stair_properties`, `get_stair_info`, `add_stair_landing`
- `create_railing`, `create_railing_on_floor_edge`, `modify_railing`
- `check_stair_code_compliance`

#### curtain_wall_tools (24 tools)
Curtain walls, mullions, and panels:
- `create_curtain_wall`, `create_curved_curtain_wall`, `list_curtain_wall_types`, `list_curtain_walls`
- `add_curtain_grid_line`, `add_curtain_grid_lines_batch`
- `add_mullion`, `add_all_mullions`, `change_mullion_type`, `list_mullion_types`
- `change_curtain_panel_type`, `replace_panel_with_door`, `list_curtain_panel_types`
- `create_curtain_system_by_face`
- `modify_curtain_wall`, `get_curtain_wall_info`

#### structural_tools (22 tools)
Beams, columns, braces, foundations:
- `create_beam`, `create_beams_batch`, `create_beam_system`, `list_beam_types`, `modify_beam`
- `create_column`, `create_columns_batch`, `create_columns_at_grids`, `list_column_types`
- `create_brace`, `create_x_bracing`, `list_brace_types`
- `create_isolated_foundation`, `create_wall_foundation`, `create_slab_foundation`, `list_foundation_types`
- `list_structural_elements`

#### import_tools (24 tools)
CAD, image, and model import:
- `import_cad`, `link_cad`, `list_linked_cad`, `reload_cad_link`, `get_cad_layers`
- `import_image`, `link_image`
- `import_ifc`
- `link_revit`, `list_revit_links`, `reload_revit_link`
- `link_point_cloud`, `list_point_clouds`, `set_point_cloud_visibility`

#### view_filter_tools (26 tools)
View filters and visibility:
- `create_rule_filter`, `create_parameter_filter`, `list_view_filters`
- `add_filter_to_view`, `remove_filter_from_view`
- `set_filter_overrides`, `set_category_overrides`, `set_element_override`
- `set_category_visibility`, `hide_elements_in_view`, `isolate_elements_in_view`
- `list_view_templates`, `apply_view_template`, `create_view_template_from_view`

#### detail_tools (26 tools)
Detail lines and drafting:
- `create_detail_line`, `create_detail_lines_batch`, `create_detail_polyline`
- `create_detail_arc`, `create_detail_rectangle`
- `create_filled_region`, `create_filled_region_with_openings`, `list_filled_region_types`
- `place_detail_component`, `list_detail_components`
- `create_drafting_view`, `list_drafting_views`
- `list_line_styles`, `change_line_style`
- `offset_detail_line`, `trim_extend_detail_line`

#### tool_selector (4 tools)
Smart tool selection for local LLMs:
- `get_system_info` - Quick system info (tool count, categories)
- `select_tools` - Find relevant tools for a query
- `list_tool_categories` - List all categories
- `get_tools_in_category` - Get tools in a specific category

---

## Smart Tool Selector Keywords

The tool selector maps keywords to relevant tools. Use these keywords in your queries to get the right tools:

### Geometry
| Keyword | Tools Selected |
|---------|---------------|
| `wall`, `walls` | create_wall, create_walls_batch, list_walls, list_wall_types, modify_wall |
| `floor`, `slab` | create_floor, create_floor_opening, list_floors, list_floor_types |
| `roof` | create_roof, list_roof_types, create_roof_opening |
| `level`, `elevation` | create_level, create_levels_batch, list_levels, create_elevation |

### Doors & Windows
| Keyword | Tools Selected |
|---------|---------------|
| `door` | place_door, list_door_types, list_doors |
| `window` | place_window, list_window_types, list_windows |
| `opening` | place_door, place_window, create_floor_opening, create_wall_opening |

### Structural
| Keyword | Tools Selected |
|---------|---------------|
| `beam`, `framing`, `joist` | create_beam, create_beams_batch, create_beam_system, list_beam_types, modify_beam |
| `column` | create_column, create_columns_batch, create_columns_at_grids, list_column_types |
| `brace` | create_brace, create_x_bracing, list_brace_types |
| `structural` | create_beam, create_column, create_brace, list_structural_elements, analyze_beam |
| `foundation`, `footing` | create_isolated_foundation, create_wall_foundation, create_slab_foundation, list_foundation_types |

### Stairs & Railings
| Keyword | Tools Selected |
|---------|---------------|
| `stair`, `stairs` | create_stair_by_run, create_u_shaped_stair, create_l_shaped_stair, create_spiral_stair, list_stair_types, list_stairs |
| `railing`, `handrail` | create_railing, create_railing_on_floor_edge, list_railing_types, list_railings |

### Curtain Walls
| Keyword | Tools Selected |
|---------|---------------|
| `curtain`, `curtain wall`, `storefront`, `glazing` | create_curtain_wall, create_curved_curtain_wall, add_curtain_grid_line, add_all_mullions, list_curtain_wall_types |
| `mullion` | add_mullion, add_all_mullions, change_mullion_type, list_mullion_types |
| `panel` | change_curtain_panel_type, replace_panel_with_door, list_curtain_panel_types |

### Export
| Keyword | Tools Selected |
|---------|---------------|
| `export` | export_dwg, export_pdf, export_ifc, export_image, export_fbx |
| `dwg` | export_dwg, export_dwg_sheets, list_dwg_export_setups |
| `pdf` | export_pdf, export_sheets_to_pdf, print_to_pdf |
| `ifc` | export_ifc, export_ifc_with_mapping |
| `image`, `png`, `render` | export_image, export_images_batch, export_fbx |

### Import
| Keyword | Tools Selected |
|---------|---------------|
| `import`, `cad`, `dwg import`, `xref` | import_cad, link_cad, list_linked_cad, reload_cad_link, get_cad_layers |
| `link` | link_cad, link_revit, link_point_cloud, list_revit_links |
| `point cloud` | link_point_cloud, list_point_clouds, set_point_cloud_visibility |

### Views & Sheets
| Keyword | Tools Selected |
|---------|---------------|
| `view`, `plan`, `section`, `3d`, `perspective` | list_views, create_floor_plan, create_section, create_elevation, create_3d_view |
| `sheet`, `titleblock` | create_sheet, create_sheets_batch, list_sheets, place_view_on_sheet, list_titleblocks |

### Schedules
| Keyword | Tools Selected |
|---------|---------------|
| `schedule`, `takeoff`, `quantity` | create_schedule, add_schedule_fields, set_schedule_sorting, list_schedules, export_schedule_to_csv |

### Annotation
| Keyword | Tools Selected |
|---------|---------------|
| `dimension` | create_dimension, auto_dimension_all, create_aligned_dimension |
| `tag` | tag_element, tag_all_in_view, list_tag_types |
| `text`, `annotation` | create_text_note, list_text_types, create_dimension, tag_element |

### Filters & Visibility
| Keyword | Tools Selected |
|---------|---------------|
| `filter` | create_rule_filter, create_parameter_filter, add_filter_to_view, list_view_filters, set_filter_overrides |
| `visibility`, `hide`, `isolate` | set_category_visibility, hide_elements_in_view, isolate_elements_in_view |
| `override` | set_filter_overrides, set_category_overrides, set_element_override |
| `template` | list_view_templates, apply_view_template, create_view_template_from_view |

### Detail
| Keyword | Tools Selected |
|---------|---------------|
| `detail`, `detail line` | create_detail_line, create_detail_arc, create_filled_region, place_detail_component, create_drafting_view |
| `filled region` | create_filled_region, create_filled_region_with_openings, list_filled_region_types |
| `drafting`, `line style` | create_drafting_view, list_drafting_views, list_line_styles, change_line_style |

### Rooms & Areas
| Keyword | Tools Selected |
|---------|---------------|
| `room` | create_room, list_rooms, get_room_boundaries |
| `area` | create_area, list_areas |
| `grid` | create_grid, create_grids_batch, list_grids |

### Parameters
| Keyword | Tools Selected |
|---------|---------------|
| `parameter`, `property` | get_element_parameters, set_element_parameter, list_parameters |

### Analysis
| Keyword | Tools Selected |
|---------|---------------|
| `analyze`, `structural analysis` | analyze_beam, analyze_column, analyze_thermal_assembly, calculate_heat_loss, estimate_fasteners |
| `thermal`, `heat loss`, `r-value` | analyze_thermal_assembly, calculate_heat_loss, get_assembly_details |

### Families
| Keyword | Tools Selected |
|---------|---------------|
| `family`, `load` | load_family, list_families, list_family_types |
| `type` | list_wall_types, list_door_types, list_window_types, list_floor_types |

### General Operations
| Keyword | Tools Selected |
|---------|---------------|
| `delete` | delete_elements, delete_element |
| `move` | move_element, move_elements |
| `copy` | copy_element, copy_elements |
| `rotate` | rotate_element |
| `select` | get_selected_elements, select_elements |
| `undo` | undo_last |

### Meta / System
| Keyword | Tools Selected |
|---------|---------------|
| `how many`, `tools`, `info`, `help`, `capabilities`, `what can` | get_system_info, select_tools, list_tool_categories |
| `status` | get_system_info, get_revit_status |

---

## Core Tools (Always Available)

These 17 tools are always loaded for quick access:

1. `get_system_info` - Tool count and categories
2. `select_tools` - Find tools for a query
3. `list_tool_categories` - Browse categories
4. `list_levels` - Get model levels
5. `list_walls` - Get all walls
6. `list_views` - Get all views
7. `list_wall_types` - Wall type options
8. `list_door_types` - Door type options
9. `list_window_types` - Window type options
10. `list_floor_types` - Floor type options
11. `list_families` - Loaded families
12. `get_element_parameters` - Element properties
13. `get_revit_status` - Connection status
14. `create_wall` - Create single wall
15. `create_floor` - Create floor
16. `create_level` - Create level
17. `place_door` - Place door
18. `place_window` - Place window

---

*Generated for RevitMCP v1.0 - ~282 tools across 15 categories*
