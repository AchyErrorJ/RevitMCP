# RevitMCP Quick Start Guide

## Overview

RevitMCP connects AI assistants to Revit, enabling natural language control of Revit operations. With 122+ tools, you can create walls, rooms, dimensions, and complete floor plans with simple commands.

## Installation

1. Install the RevitMCP add-in in Revit
2. Start the RevitMCP server from the add-in toolbar
3. Connect your MCP client (Claude, etc.) to the server

## Quick Demo Commands

### Create a Complete Floor Plan

```
create_floor_plan_from_description("3 bedroom 2 bath house with garage")
```

This single command will:
- Generate room layout with smart sizing
- Create walls (exterior and interior)
- Add doors between rooms
- Create floor and roof
- Add professional 3-tier dimensions

### Document a View

```
document_view("Floor Plan - Level 1")
```

Creates a complete documentation package:
- Adds dimensions to all walls
- Tags rooms and doors
- Creates a sheet
- Places the view on the sheet

### Dimension Everything

```
auto_dimension_all()
```

Creates professional architectural dimensions:
- Tier 1 (3ft offset): Detail dimensions with openings
- Tier 2 (6ft offset): Wall centerlines
- Tier 3 (9ft offset): Overall dimensions

## Common Workflows

### 1. Create Room Layout

**Natural Language:**
```
"Create a 40x30 floor plan with 3 bedrooms, 2 bathrooms, open kitchen"
```

**What happens:**
1. Parses room requirements
2. Solves optimal room placement
3. Creates walls with proper types (exterior, interior, wet walls)
4. Adds doors at room connections
5. Creates floor plan view
6. Auto-dimensions everything

### 2. Add Partitions to Existing Space

```
"Create interior partitions within existing 50x40 space with office, conference room, and 2 work areas"
```

Creates only interior walls without affecting exterior geometry.

### 3. Create Sections Through Rooms

```
create_room_sections(all_rooms=True)
```

Generates section views through the center of each room.

### 4. Full Documentation Workflow

```
"Document Level 1"
```

Creates:
- Floor plan view
- Dimensions
- Room tags
- Door tags
- Sheet with placed view

## Tool Categories

### Geometry Tools (~30)
- `create_walls_batch` - Create multiple walls
- `create_floor` - Create floor slabs
- `create_roof_footprint` - Create roofs
- `create_doors_batch` - Insert doors
- `create_windows_batch` - Insert windows

### Annotation Tools (~20)
- `auto_dimension_walls` - 3-tier wall dimensions
- `auto_dimension_rooms` - Room width/depth
- `auto_dimension_openings` - Door/window positions
- `create_text_note` - Add text annotations
- `create_tag` - Tag elements

### Data Tools (~25)
- `list_walls` - Get all walls
- `list_rooms` - Get all rooms
- `get_element_info` - Element properties
- `list_levels` - Available levels
- `list_wall_types` - Available wall types

### View Tools (~15)
- `create_floor_plan` - Floor plan view
- `create_section` - Section view
- `create_elevation` - Elevation view
- `create_sheet` - Documentation sheet
- `place_view_on_sheet` - Place views

### High-Level Workflows (NEW)
- `create_floor_plan_from_description` - Complete floor plan from text
- `document_view` - Full documentation package
- `create_room_sections` - Sections through rooms
- `auto_dimension_all` - Complete dimensioning

## Error Recovery

If you see connection errors:
1. Ensure Revit is running
2. Check RevitMCP add-in is loaded
3. Click "Start Server" in add-in
4. Check firewall allows localhost:48884

If operations fail:
1. Check Revit for error dialogs
2. Ensure model isn't read-only
3. Try undoing and retrying

## Tips

- Use `list_*` tools to discover available elements
- Specify level names to target specific levels
- Use wall type names from `list_wall_types`
- Room solver works best with ~70% area utilization

## Support

Report issues at: https://github.com/anthropics/claude-code/issues
