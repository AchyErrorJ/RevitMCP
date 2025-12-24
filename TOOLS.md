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

## Templates

Templates are pre-built workflows triggered by natural language. See `server/templates.py` for full list.

### Example Triggers
- "create a 40x30 house" → House template
- "material schedule" → Material Schedule template
- "structural analysis" → Structural Analysis template
- "cd set" → Construction Document Set template

Run `/help` in chat to see all available templates.
