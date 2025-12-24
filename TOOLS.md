# RevitMCP Tool Reference

Quick reference for the most commonly used tools. For complete tool list, run:
```bash
python server/run_all_tests.py --list
```

---

## Geometry Tools

### `create_wall`
Create a single wall between two points.

```json
{
  "start_point": [0, 0, 0],
  "end_point": [20, 0, 0],
  "level_name": "Level 1",
  "height": 10.0,
  "wall_type": "Generic - 8\""
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `start_point` | [x,y,z] | Yes | Start point in feet |
| `end_point` | [x,y,z] | Yes | End point in feet |
| `level_name` | string | Yes | Base level name |
| `height` | float | No | Wall height in feet (default: 10) |
| `wall_type` | string | No | Wall type name |

---

### `create_walls_batch`
Create multiple walls in one transaction (faster).

```json
{
  "walls": [
    {"start_point": [0,0,0], "end_point": [20,0,0], "level_name": "Level 1", "height": 10},
    {"start_point": [20,0,0], "end_point": [20,15,0], "level_name": "Level 1", "height": 10}
  ]
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `walls` | array | Yes | Array of wall definitions (same format as create_wall) |

---

### `create_floor`
Create a floor slab from boundary points.

```json
{
  "points": [[0,0,0], [20,0,0], [20,15,0], [0,15,0]],
  "level_name": "Level 1",
  "floor_type": "Generic - 12\""
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `points` | array | Yes | Boundary points (closed loop) |
| `level_name` | string | Yes | Level for floor placement |
| `floor_type` | string | No | Floor type name |

---

### `create_level`
Create a new level at specified elevation.

```json
{
  "elevation": 10.0,
  "name": "Level 2"
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `elevation` | float | Yes | Elevation in feet |
| `name` | string | No | Level name (auto-generated if not provided) |

---

### `create_levels_batch`
Create multiple levels at once.

```json
{
  "levels": [
    {"name": "Ground Floor", "elevation": 0.0},
    {"name": "First Floor", "elevation": 10.0},
    {"name": "Roof", "elevation": 20.0}
  ]
}
```

---

### `place_door` / `place_window`
Place a door or window in a host wall.

```json
{
  "host_id": 12345,
  "point": [10, 0, 3],
  "family_name": "Single-Flush",
  "type_name": "36\" x 84\""
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `host_id` | int | Yes | Element ID of host wall |
| `point` | [x,y,z] | Yes | Location point |
| `family_name` | string | No | Door/window family |
| `type_name` | string | No | Type within family |

---

### `place_hosted_batch`
Place multiple doors/windows in one transaction.

```json
{
  "placements": [
    {"host_id": 123, "point": [5,0,3], "category": "Doors", "family_name": "Single-Flush"},
    {"host_id": 456, "point": [10,0,4], "category": "Windows", "family_name": "Fixed"}
  ]
}
```

---

## Discovery Tools

### `list_walls`
Get all walls in the model.

```json
{}
```

**Returns:** Array of wall objects with id, location, type, level, length.

---

### `list_levels`
Get all levels in the model.

```json
{}
```

**Returns:** Array of level objects with id, name, elevation.

---

### `list_views`
Get all views in the model.

```json
{
  "view_type": "FloorPlan"
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `view_type` | string | No | Filter by type: FloorPlan, Elevation, Section, ThreeD |

---

### `list_wall_types` / `list_door_types` / `list_window_types`
Get available types for element category.

```json
{}
```

**Returns:** Array of type names available in the model.

---

### `get_element_parameters`
Get all parameters for an element.

```json
{
  "element_id": 12345
}
```

**Returns:** Object with parameter names and values.

---

## Annotation Tools

### `create_floor_plan`
Create a floor plan view for a level.

```json
{
  "level_name": "Level 1",
  "view_name": "Level 1 - Working"
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `level_name` | string | Yes | Level to create plan for |
| `view_name` | string | No | Custom view name |

---

### `create_section`
Create a section view.

```json
{
  "start_point": [0, 10, 0],
  "end_point": [40, 10, 0],
  "height": 15.0,
  "view_name": "Section A-A"
}
```

---

### `create_elevation`
Create an elevation view.

```json
{
  "point": [20, 0, 0],
  "view_name": "South Elevation",
  "scale": 48
}
```

---

### `create_sheet`
Create a drawing sheet.

```json
{
  "name": "Floor Plans",
  "number": "A101",
  "titleblock": "E1 30x42 Horizontal"
}
```

---

### `place_view_on_sheet`
Place a view on a sheet.

```json
{
  "sheet_id": 12345,
  "view_id": 67890,
  "point": [1.5, 1.0, 0]
}
```

---

### `auto_dimension_all`
Automatically dimension all walls on a level.

```json
{
  "level_name": "Level 1"
}
```

---

## Schedule Tools

### `create_schedule`
Create a new schedule.

```json
{
  "category_name": "Walls",
  "name": "Wall Schedule"
}
```

---

### `add_schedule_fields`
Add fields/columns to a schedule.

```json
{
  "schedule_id": 12345,
  "parameter_names": ["Type", "Length", "Area", "Volume"]
}
```

---

### `set_schedule_sorting`
Set schedule sort order.

```json
{
  "schedule_id": 12345,
  "field_name": "Type",
  "ascending": true
}
```

---

## Physics Analysis Tools

### `analyze_beam`
Structural analysis for a beam.

```json
{
  "span_ft": 12.0,
  "tributary_width_ft": 8.0,
  "dead_load_psf": 15.0,
  "live_load_psf": 40.0,
  "material": "wood_spf",
  "depth_in": 9.25,
  "width_in": 3.5
}
```

**Returns:** Pass/fail status, stress analysis, deflection check, utilization ratio.

---

### `analyze_thermal_assembly`
Thermal performance analysis.

```json
{
  "assembly_name": "ext_wall_2x6",
  "interior_temp_f": 70.0,
  "exterior_temp_f": 0.0,
  "relative_humidity_pct": 40.0
}
```

**Returns:** R-value, U-factor, temperature profile, condensation risk.

---

### `calculate_heat_loss`
Whole-building heat loss calculation.

```json
{
  "climate_zone": 5,
  "floor_area_sqft": 1200.0,
  "wall_area_sqft": 800.0,
  "roof_area_sqft": 1200.0,
  "window_area_sqft": 150.0,
  "volume_cuft": 10800.0
}
```

**Returns:** Total BTU/hr, component breakdown, recommendations.

---

## Status Tools

### `get_revit_status`
Check if Revit is connected and responsive.

```json
{}
```

**Returns:** Connection status, Revit version, current document name.

---

### `get_server_manifest`
Get server capabilities and version.

```json
{}
```

**Returns:** Server version, available tools count, MCP protocol version.

---

## Error Handling

All tools return JSON with consistent structure:

**Success:**
```json
{
  "status": "success",
  "data": { ... },
  "message": "Operation completed"
}
```

**Error:**
```json
{
  "status": "error",
  "error_type": "INVALID_INPUT",
  "message": "Wall type 'Invalid' not found",
  "recovery": "Use list_wall_types to see available types"
}
```

### Error Types
| Type | Description |
|------|-------------|
| `CONNECTION` | Cannot connect to Revit |
| `NOT_FOUND` | Element or type not found |
| `INVALID_INPUT` | Bad parameter value |
| `REVIT_ERROR` | Revit API error |
| `TIMEOUT` | Operation timed out |
| `PERMISSION` | Access denied |

---

## Export Tools

### `export_dwg`
Export views to DWG format.

```json
{
  "view_ids": [12345, 67890],
  "output_folder": "C:/Exports",
  "dwg_version": "AutoCAD2018",
  "file_naming": "view_name"
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `view_ids` | array | Yes | List of view element IDs |
| `output_folder` | string | Yes | Destination folder path |
| `dwg_version` | string | No | AutoCAD2018, AutoCAD2013, AutoCAD2010 |
| `file_naming` | string | No | view_name, sheet_number, or custom |

---

### `export_pdf`
Export views to PDF format.

```json
{
  "view_ids": [12345],
  "output_path": "C:/Exports/plans.pdf",
  "combine_into_single": true,
  "paper_size": "ARCH_D",
  "color_mode": "Color"
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `view_ids` | array | Yes | List of view element IDs |
| `output_path` | string | Yes | Output file or folder path |
| `combine_into_single` | bool | No | True for single PDF (default) |
| `paper_size` | string | No | Letter, Legal, Tabloid, ARCH_D, A4, A3, etc. |
| `color_mode` | string | No | Color, Grayscale, BlackWhite |

---

### `export_ifc`
Export model to IFC format for BIM coordination.

```json
{
  "output_path": "C:/Exports/model.ifc",
  "ifc_version": "IFC4",
  "export_base_quantities": true
}
```

---

### `export_image`
Export a view to an image file.

```json
{
  "view_id": 12345,
  "output_path": "C:/Exports/view.png",
  "image_format": "PNG",
  "resolution": 300
}
```

---

## Structural Tools

### `create_beam`
Create a structural beam between two points.

```json
{
  "start_point": [0, 0, 10],
  "end_point": [20, 0, 10],
  "level_name": "Level 1",
  "beam_type": "W12x26",
  "structural_usage": "Girder"
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `start_point` | [x,y,z] | Yes | Start point in feet |
| `end_point` | [x,y,z] | Yes | End point in feet |
| `level_name` | string | Yes | Reference level |
| `beam_type` | string | No | Beam type name (e.g., "W12x26", "2x10") |
| `structural_usage` | string | No | Girder, Joist, Purlin, Other |

---

### `create_column`
Create a structural column.

```json
{
  "location": [10, 10, 0],
  "base_level_name": "Level 1",
  "top_level_name": "Level 2",
  "column_type": "W10x49",
  "rotation": 0.0
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `location` | [x,y,z] | Yes | Column location in feet |
| `base_level_name` | string | Yes | Base level name |
| `top_level_name` | string | No | Top level (or use height) |
| `height` | float | No | Column height if no top level |
| `column_type` | string | No | Column type name |

---

### `create_beam_system`
Create a joist system within a boundary.

```json
{
  "boundary_points": [[0,0,10], [20,0,10], [20,15,10], [0,15,10]],
  "level_name": "Level 1",
  "beam_type": "2x10",
  "direction_point": [10, 15, 10],
  "spacing": 1.33
}
```

---

### `list_beam_types` / `list_column_types`
Get available structural framing types.

```json
{}
```

**Returns:** Array of type names with section properties.

---

## Stair & Railing Tools

### `create_stair_by_run`
Create a straight-run stair between levels.

```json
{
  "base_level_name": "Level 1",
  "top_level_name": "Level 2",
  "start_point": [5, 0, 0],
  "end_point": [5, 12, 0],
  "width": 3.0,
  "include_railing": true
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `base_level_name` | string | Yes | Base level name |
| `top_level_name` | string | Yes | Top level name |
| `start_point` | [x,y,z] | Yes | Starting point |
| `end_point` | [x,y,z] | Yes | Direction of run |
| `width` | float | No | Stair width in feet (default 3.0) |
| `include_railing` | bool | No | Add railings (default true) |

---

### `create_u_shaped_stair` / `create_l_shaped_stair`
Create multi-run stairs with landings.

```json
{
  "base_level_name": "Level 1",
  "top_level_name": "Level 2",
  "start_point": [0, 0, 0],
  "first_run_direction": "Y",
  "width": 3.5
}
```

---

### `create_railing`
Create a railing along a path.

```json
{
  "path_points": [[0,0,0], [10,0,0], [10,10,0]],
  "level_name": "Level 1",
  "railing_type_name": "Handrail - Pipe"
}
```

---

## Curtain Wall Tools

### `create_curtain_wall`
Create a linear curtain wall.

```json
{
  "start_point": [0, 0, 0],
  "end_point": [30, 0, 0],
  "level_name": "Level 1",
  "height": 15.0,
  "curtain_wall_type": "Storefront"
}
```

---

### `add_curtain_grid_line`
Add a grid line to a curtain wall.

```json
{
  "curtain_wall_id": 12345,
  "direction": "vertical",
  "position": 0.5
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `curtain_wall_id` | int | Yes | Curtain wall element ID |
| `direction` | string | Yes | "horizontal" or "vertical" |
| `position` | float | Yes | Position (0.0-1.0 ratio or feet) |

---

### `add_mullion` / `add_all_mullions`
Add mullions to curtain wall grid lines.

```json
{
  "curtain_wall_id": 12345,
  "horizontal_mullion_type": "2.5\" x 5\" Rectangular",
  "vertical_mullion_type": "2.5\" x 5\" Rectangular"
}
```

---

### `change_curtain_panel_type`
Change a panel's type (glass, spandrel, door).

```json
{
  "panel_id": 12345,
  "new_panel_type": "System Panel - Spandrel"
}
```

---

## Import Tools

### `import_cad` / `link_cad`
Import or link a CAD file (DWG, DXF, DGN).

```json
{
  "file_path": "C:/CAD/site_plan.dwg",
  "view_id": 12345,
  "import_units": "Feet",
  "positioning": "Origin",
  "current_view_only": true
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `file_path` | string | Yes | Path to CAD file |
| `view_id` | int | Yes | Target view element ID |
| `import_units` | string | No | Auto, Feet, Inches, Meters, etc. |
| `positioning` | string | No | Origin, Center, Manual |
| `current_view_only` | bool | No | Show in current view only |

---

### `link_point_cloud`
Link a point cloud file (RCP, RCS, E57).

```json
{
  "file_path": "C:/Scans/building.rcp",
  "positioning": "Auto"
}
```

---

### `link_revit`
Link another Revit model.

```json
{
  "file_path": "C:/Models/structural.rvt",
  "positioning": "SharedCoordinates"
}
```

---

## View Filter Tools

### `create_rule_filter`
Create a rule-based view filter.

```json
{
  "name": "Exterior Walls",
  "categories": ["Walls"],
  "rules": [
    {"parameter": "Function", "operator": "equals", "value": "Exterior"}
  ]
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `name` | string | Yes | Filter name |
| `categories` | array | Yes | Categories to filter |
| `rules` | array | Yes | Filter rules (see below) |

**Rule operators:** equals, not_equals, contains, greater_than, less_than, begins_with, ends_with

---

### `set_filter_overrides`
Set graphic overrides for a filter in a view.

```json
{
  "view_id": 12345,
  "filter_id": 67890,
  "projection_color": [255, 0, 0],
  "surface_color": [255, 200, 200],
  "transparency": 50
}
```

---

### `set_category_visibility`
Toggle category visibility in a view.

```json
{
  "view_id": 12345,
  "category_name": "Furniture",
  "visible": false
}
```

---

### `hide_elements_in_view` / `isolate_elements_in_view`
Hide or isolate specific elements.

```json
{
  "view_id": 12345,
  "element_ids": [111, 222, 333]
}
```

---

## Detail Tools

### `create_detail_line`
Create a detail line in a view.

```json
{
  "view_id": 12345,
  "start_point": [0, 0],
  "end_point": [5, 0],
  "line_style": "Wide Lines"
}
```

---

### `create_filled_region`
Create a filled region.

```json
{
  "view_id": 12345,
  "boundary_points": [[0,0], [5,0], [5,3], [0,3]],
  "region_type": "Solid Black"
}
```

---

### `create_drafting_view`
Create a new drafting view.

```json
{
  "name": "Detail 1",
  "scale": 48
}
```

---

### `place_detail_component`
Place a detail component.

```json
{
  "view_id": 12345,
  "family_name": "Break Line",
  "type_name": "Break Line",
  "location": [2.5, 1.5],
  "rotation": 0
}
```

---

## Templates

Templates are pre-built workflows triggered by natural language. See `server/templates.py` for full list.

### Example Triggers
- "create a 40x30 house" → House template
- "material schedule" → Material Schedule template
- "structural analysis" → Structural Analysis template
- "cd set" → Construction Document Set template

Run `/help` in chat to see all available templates.
