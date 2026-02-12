"""
Multi-Pass Auto-Dimension with Reference Planes for RevitMCP
========================================================================

Improves auto-dimensioning with:
1. Reference planes instead of floor plan views (better control)
2. Multi-pass approach (structural → rooms → details)
3. Clear spacing and organization to avoid clutter
4. Better error handling and user feedback

Tools:
- auto_dimension_walls_refplane: Multi-pass wall dimensioning with reference planes
- auto_dimension_all_refplane: Complete multi-pass dimensioning
"""

import httpx
import json
from typing import List, Optional, Dict, Any
from mcp.server.fastmcp import Context
from .registry import mcp, register_tool
from .error_helpers import format_error_response, ErrorCategory

REVIT_API_URL = "http://localhost:48884/revit_mcp"


# =============================================================================
# REFERENCE PLANE MANAGEMENT
# =============================================================================

async def get_or_create_reference_plane(
    plane_name: str,
    level_name: str,
    plane_type: str = "floorPlan"  # floorPlan, ceilingPlan, elevation, section
) -> Optional[int]:
    """
    Get existing reference plane or create a new one.

    Args:
        plane_name: Name for the reference plane
        level_name: Level to create plane on
        plane_type: Type of reference plane

    Returns:
        Plane ID if successful, None otherwise
    """
    # First, try to find existing plane
    planes_response = await revit_get("/list_reference_planes")

    if isinstance(planes_response, dict):
        planes = planes_response.get("planes", planes_response.get("reference_planes", []))
    else:
        planes = planes_response

    # Look for matching plane
    for plane in planes:
        if plane.get("name") == plane_name and plane.get("level_name") == level_name:
            return plane.get("id")

    # Not found, create new reference plane
    print(f"   [DIM-RP] Creating reference plane '{plane_name}' on level '{level_name}'")

    create_response = await revit_post("/create_reference_plane", {
        "plane_name": plane_name,
        "level_name": level_name,
        "plane_type": plane_type
    })

    if create_response.get("status") == "error":
        print(f"   [DIM-RP] ERROR creating reference plane: {create_response.get('message')}")
        return None

    return create_response.get("id") or create_response.get("plane_id")


async def revit_get(endpoint: str) -> dict:
    """GET request to Revit server with improved error handling."""
    url = f"{REVIT_API_URL}{endpoint}"
    if not url.endswith("/"):
        url += "/"
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.get(url, timeout=30.0)
            resp.raise_for_status()
            return resp.json()
        except httpx.ConnectError as e:
            return format_error_response(e, f"GET {endpoint}")
        except httpx.TimeoutException as e:
            return format_error_response(e, f"GET {endpoint} (timeout)")
        except Exception as e:
            return {"status": "error", "message": str(e)}


async def revit_post(endpoint: str, payload: Any) -> dict:
    """POST request to Revit server with improved error handling."""
    url = f"{REVIT_API_URL}{endpoint}"
    if not url.endswith("/"):
        url += "/"
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(url, json=payload, timeout=45.0)
            resp.raise_for_status()
            return resp.json()
        except httpx.ConnectError as e:
            return format_error_response(e, f"POST {endpoint}")
        except httpx.TimeoutException as e:
            return format_error_response(e, f"POST {endpoint} (timeout)")
        except Exception as e:
            return {"status": "error", "message": str(e)}


def format_response(response: Any) -> str:
    """Standard formatter for tool output."""
    if isinstance(response, dict):
        return json.dumps(response, indent=2)
    return str(response)


# =============================================================================
# MULTI-PASS DIMENSIONING
# =============================================================================

@mcp.tool()
@register_tool
async def auto_dimension_walls_refplane(
    level_name: Optional[str] = None,
    include_interior: bool = True,
    use_reference_planes: bool = True,
    tier_1_offset: float = 3.0,
    tier_2_offset: float = 6.0,
    tier_3_offset: float = 9.0,
    ctx: Context = None
) -> str:
    """
    Multi-pass wall dimensioning using reference planes for professional results.

    Multi-pass approach:
    - Pass 1: Structural tier (exterior walls only) - furthest offset
    - Pass 2: All walls tier (all walls on same level) - mid offset
    - Pass 3: Detail tier (walls + openings) - closest offset

    Each pass uses its own reference plane for clean organization.

    Args:
        level_name: Level to dimension (default: lowest level)
        include_interior: Include interior walls in Pass 2 (default: True)
        use_reference_planes: Use reference planes instead of floor plan views (recommended)
        tier_1_offset: Structural tier offset in feet (default: 9.0 - furthest)
        tier_2_offset: All-walls tier offset in feet (default: 6.0)
        tier_3_offset: Detail tier offset in feet (default: 3.0 - closest)

    Returns:
        Summary of dimensions created with plane IDs for easy adjustment
    """
    results = {
        "success": True,
        "level": level_name,
        "passes_executed": [],
        "dimensions_created": [],
        "reference_planes": [],
        "errors": []
    }

    # Get level info if not specified
    if not level_name:
        levels_response = await revit_get("/list_levels")
        levels = levels_response if isinstance(levels_response, list) else levels_response.get("levels", [])
        if levels:
            sorted_levels = sorted(levels, key=lambda x: x.get("elevation", 0))
            level_name = sorted_levels[0].get("name", "Level 1")
            results["level"] = level_name

    # Get all walls
    walls_response = await revit_post("/list_walls")
    all_walls = walls_response if isinstance(walls_response, list) else walls_response.get("walls", [])

    # Filter walls by level
    level_lower = level_name.lower().strip()
    walls = [w for w in all_walls if w.get("level", w.get("level_name", "")).lower().strip() == level_lower]

    if not walls:
        return format_response({"success": False, "error": f"No walls found on {level_name}"})

    results["walls_found"] = len(walls)

    # Group walls by orientation
    def group_walls_by_orientation(walls: List[Dict]) -> Dict[str, List[Dict]]:
        horizontal = []
        vertical = []

        for wall in walls:
            start = wall.get("start_point", wall.get("start", [0, 0, 0]))
            end = wall.get("end_point", wall.get("end", [0, 0, 0]))
            dx = abs(end[0] - start[0])
            dy = abs(end[1] - start[1])

            wall_data = {
                "id": wall.get("id") or wall.get("element_id"),
                "start": start,
                "end": end,
                "is_exterior": wall.get("is_exterior", False)
            }

            if dx > dy:
                wall_data["y_pos"] = (start[1] + end[1]) / 2
                horizontal.append(wall_data)
            else:
                wall_data["x_pos"] = (start[0] + end[0]) / 2
                vertical.append(wall_data)

        horizontal.sort(key=lambda w: w["y_pos"])
        vertical.sort(key=lambda w: w["x_pos"])

        return {"horizontal": horizontal, "vertical": vertical}

    def calculate_extents(walls: List[Dict]) -> Dict[str, float]:
        """Calculate bounding box of walls."""
        if not walls:
            return {"min_x": 0, "max_x": 100, "min_y": 0, "max_y": 100}

        all_points = []
        for wall in walls:
            start = wall.get("start_point", wall.get("start", [0, 0, 0]))
            end = wall.get("end_point", wall.get("end", [0, 0, 0]))
            all_points.extend([start, end])

        xs = [p[0] for p in all_points]
        ys = [p[1] for p in all_points]

        return {
            "min_x": min(xs),
            "max_x": max(xs),
            "min_y": min(ys),
            "max_y": max(ys)
        }

    grouped = group_walls_by_orientation(walls)
    extents = calculate_extents(walls)

    # Get doors and windows for detail dimensions
    doors_response = await revit_post("/list_elements", {"category_name": "Doors", "level_name": level_name})
    windows_response = await revit_post("/list_elements", {"category_name": "Windows", "level_name": level_name})

    doors = doors_response if isinstance(doors_response, list) else doors_response.get("elements", doors_response.get("doors", []))
    windows = windows_response if isinstance(windows_response, list) else windows_response.get("elements", windows_response.get("windows", []))

    door_ids = [d.get("id") or d.get("element_id") for d in doors if d.get("id") or d.get("element_id")]
    window_ids = [w.get("id") or w.get("element_id") for w in windows if w.get("id") or w.get("element_id")]

    results["total_doors"] = len(door_ids)
    results["total_windows"] = len(window_ids)

    # ============================================================
    # PASS 1: STRUCTURAL TIER (exterior walls only)
    # ============================================================
    print(f"\n[PASS 1] Structural tier - Exterior walls")

    vert_walls = grouped["vertical"]
    if vert_walls:
        exterior_verts = [w for w in vert_walls if w.get("is_exterior")]

        # If no exterior walls, use outermost walls
        if len(exterior_verts) < 2:
            print(f"   [DIM-RP] Using outermost vertical walls as structural")
            exterior_verts = [vert_walls[0], vert_walls[-1]]

        if len(exterior_verts) >= 2:
            # Use reference plane for clear separation
            plane_name = f"{level_name} - Structural (Tier 3)"
            plane_id = await get_or_create_reference_plane(plane_name, level_name, "floorPlan")

            if plane_id:
                print(f"   [DIM-RP] Plane: {plane_name}")

                # Create horizontal overall dimension
                dim_result = await revit_post("/create_dimension", {
                    "element_ids": [w["id"] for w in exterior_verts],
                    "start_point": [extents["min_x"] - 10, extents["min_y"] - tier_3_offset, 0],
                    "end_point": [extents["max_x"] + 10, extents["min_y"] - tier_3_offset, 0],
                    "reference_plane_id": plane_id
                })

                if dim_result.get("status") != "error":
                    results["dimensions_created"].append({
                        "pass": 1,
                        "tier": "structural",
                        "plane": plane_name,
                        "plane_id": plane_id,
                        "description": f"Overall building dimension on {plane_name}",
                        "id": dim_result.get("dimension_id")
                    })
                    results["passes_executed"].append("Pass 1: Structural tier")
                    results["reference_planes"].append(plane_name)
                else:
                    results["errors"].append(f"Pass 1 failed: {dim_result.get('message')}")

    # ============================================================
    # PASS 2: ALL WALLS TIER (complete layout)
    # ============================================================
    print(f"\n[PASS 2] All walls tier - Complete layout")

    vert_ids = [w["id"] for w in vert_walls if w.get("id")]
    horiz_ids = [w["id"] for w in grouped["horizontal"] if w.get("id")]

    if vert_ids and include_interior:
        plane_name = f"{level_name} - Walls (Tier 2)"
        plane_id = await get_or_create_reference_plane(plane_name, level_name, "floorPlan")

        if plane_id:
            print(f"   [DIM-RP] Plane: {plane_name}")

        dim_result = await revit_post("/create_dimension", {
            "element_ids": vert_ids,
            "start_point": [extents["min_x"] - 10, extents["min_y"] - tier_2_offset, 0],
            "end_point": [extents["max_x"] + 10, extents["min_y"] - tier_2_offset, 0],
            "reference_plane_id": plane_id
        })

        if dim_result.get("status") != "error":
            results["dimensions_created"].append({
                "pass": 2,
                "tier": "all_walls",
                "plane": plane_name,
                "plane_id": plane_id,
                "description": f"All wall centerlines on {plane_name}",
                "id": dim_result.get("dimension_id")
            })
            results["passes_executed"].append("Pass 2: All walls tier")

        # Create horizontal dimensions for completeness
        if horiz_ids:
            plane_name_h = f"{level_name} - Horiz (Tier 2)"
            plane_id_h = await get_or_create_reference_plane(plane_name_h, level_name, "floorPlan")

            if plane_id_h:
                print(f"   [DIM-RP] Plane: {plane_name_h}")

                dim_result_h = await revit_post("/create_dimension", {
                    "element_ids": horiz_ids,
                    "start_point": [extents["min_x"] - 10, extents["min_y"] - tier_2_offset, 0],
                    "end_point": [extents["max_x"] + 10, extents["min_y"] - tier_2_offset, 0],
                    "reference_plane_id": plane_id_h
                })

                if dim_result_h.get("status") != "error":
                    results["dimensions_created"].append({
                        "pass": 2,
                        "tier": "all_walls_horizontal",
                        "plane": plane_name_h,
                        "plane_id": plane_id_h,
                        "description": f"Horizontal wall centerlines on {plane_name_h}",
                        "id": dim_result_h.get("dimension_id")
                    })

    # ============================================================
    # PASS 3: DETAIL TIER (walls + openings)
    # ============================================================
    print(f"\n[PASS 3] Detail tier - Walls + openings")

    detail_plane_name = f"{level_name} - Details (Tier 1)"
    plane_id_detail = await get_or_create_reference_plane(detail_plane_name, level_name, "floorPlan")

    if plane_id_detail:
        print(f"   [DIM-RP] Plane: {detail_plane_name}")

        # Detail dimensions for each wall + its openings
        for wall in vert_walls:
            wall_id = wall["id"]
            wall_openings = []

            # Find openings hosted by this wall
            for door in doors:
                host_id = door.get("host_id") or door.get("wall_id")
                if host_id == wall_id:
                    wall_openings.append(door)

            for window in windows:
                host_id = window.get("host_id") or window.get("wall_id")
                if host_id == wall_id:
                    wall_openings.append(window)

            # Create element IDs list for this wall's detail dimension
            element_ids = [wall_id] + [o.get("id") for o in wall_openings if o.get("id")]

            if len(element_ids) >= 2:
                # Calculate offset based on wall orientation
                start = wall["start"]
                end = wall["end"]
                dx = abs(end[0] - start[0])
                is_horizontal = dx > dy

                if is_horizontal:
                    offset = tier_1_offset  # 3 feet from wall
                    dim_start = [min(start[0], end[0]) - 2, start[1] - offset, 0]
                    dim_end = [max(start[0], end[0]) + 2, start[1] - offset, 0]
                else:
                    offset = tier_1_offset
                    dim_start = [start[0] - offset, min(start[1], end[1]) - 2, 0]
                    dim_end = [start[0] - offset, max(start[1], end[1]) + 2, 0]

                dim_result = await revit_post("/create_dimension", {
                    "element_ids": element_ids,
                    "start_point": dim_start,
                    "end_point": dim_end,
                    "reference_plane_id": plane_id_detail
                })

                if dim_result.get("status") != "error":
                    results["dimensions_created"].append({
                        "pass": 3,
                        "tier": "detail",
                        "wall_id": wall_id,
                        "plane": detail_plane_name,
                        "plane_id": plane_id_detail,
                        "description": f"Detail dimension for wall with {len(wall_openings)} openings",
                        "id": dim_result.get("dimension_id")
                    })
                else:
                    results["errors"].append(f"Wall {wall_id} detail dim failed: {dim_result.get('message')}")

        results["passes_executed"].append("Pass 3: Detail tier")

    results["total_dimensions"] = len(results["dimensions_created"])
    results["summary"] = (
        f"Multi-pass dimensioning on {results['level']}:\n"
        f"  Pass 1 (Structural): Exterior wall overall dimensions\n"
        f"  Pass 2 (All walls): Complete wall centerlines\n"
        f"  Pass 3 (Details): Wall + opening details\n"
        f"  Total: {results['total_dimensions']} dimensions on {len(results['reference_planes'])} reference planes"
    )

    return format_response(results)


@mcp.tool()
@register_tool
async def auto_dimension_all_refplane(
    level_name: Optional[str] = None,
    ctx: Context = None
) -> str:
    """
    Complete multi-pass dimensioning using reference planes.

    Executes:
    1. Structural dimensions (exterior walls)
    2. Room dimensions (width/depth for each room)
    3. Detail dimensions (doors, windows, details)

    All organized on dedicated reference planes for clear, non-cluttered output.

    Args:
        level_name: Level to dimension (default: lowest level)

    Returns:
        Complete summary with all dimensions and reference planes used
    """
    results = {
        "success": True,
        "level": level_name,
        "passes": [],
        "total_dimensions": 0,
        "reference_planes": [],
        "errors": []
    }

    # Get level info
    if not level_name:
        levels_response = await revit_get("/list_levels")
        levels = levels_response.get("levels", [])
        if levels:
            sorted_levels = sorted(levels, key=lambda x: x.get("elevation", 0))
            level_name = sorted_levels[0].get("name", "Level 1")
            results["level"] = level_name

    print(f"\n{'='*60}")
    print(f"COMPLETE MULTI-PASS DIMENSIONING: {level_name}")
    print('='*60)

    # Pass 1: Structural dimensions
    print(f"\n[PASS 1] Structural dimensions...")
    structural_result = await auto_dimension_walls_refplane(
        level_name=level_name,
        include_interior=False,  # Only exterior for structural
        ctx=ctx
    )
    structural_data = json.loads(structural_result) if isinstance(structural_result, str) else structural_result

    if structural_data.get("success"):
        results["passes"].append("Structural: Exterior walls (overall)")
        results["total_dimensions"] += structural_data.get("total_dimensions", 0)
        results["reference_planes"].extend(structural_data.get("reference_planes", []))
    else:
        results["errors"].append(f"Structural pass failed: {structural_data.get('error')}")

    # Pass 2: Room dimensions
    print(f"\n[PASS 2] Room dimensions...")
    rooms_result = await auto_dimension_rooms_refplane(
        level_name=results["level"],
        offset=1.0,  # 1ft offset for room dimensions
        ctx=ctx
    )
    rooms_data = json.loads(rooms_result) if isinstance(rooms_result, str) else rooms_result

    if rooms_data.get("success"):
        results["passes"].append("Rooms: Width and depth for each room")
        results["total_dimensions"] += rooms_data.get("total_rooms_dimensioned", 0) * 2  # Width + depth
        # rooms don't use reference planes currently, but could add them
    else:
        results["errors"].append(f"Rooms pass failed: {rooms_data.get('error')}")

    # Pass 3: Detail dimensions
    print(f"\n[PASS 3] Detail dimensions (walls + openings)...")
    detail_result = await auto_dimension_openings_refplane(
        level_name=results["level"],
        offset=2.0,  # 2ft offset for details
        ctx=ctx
    )
    detail_data = json.loads(detail_result) if isinstance(detail_result, str) else detail_result

    if detail_data.get("success"):
        results["passes"].append("Details: Walls + openings (door/window positions)")
        results["total_dimensions"] += detail_data.get("walls_with_openings_dimensioned", 0)
        # Details could also use reference planes
    else:
        results["errors"].append(f"Details pass failed: {detail_data.get('error')}")

    results["summary"] = (
        f"Complete dimensioning on {results['level']}:\n"
        f"  {results['total_dimensions']} total dimensions\n"
        f"  {len(results['reference_planes'])} reference planes used\n"
        f"  Errors: {len(results['errors'])}"
    )

    return format_response(results)


@mcp.tool()
@register_tool
async def auto_dimension_rooms_refplane(
    level_name: Optional[str] = None,
    room_ids: Optional[List[int]] = None,
    offset: float = 1.0,
    ctx: Context = None
) -> str:
    """
    Room dimensioning with reference planes for clear organization.

    For each room, creates:
    - Width dimension (horizontal)
    - Depth dimension (vertical)
    - Both placed on dedicated reference plane for clarity

    Args:
        level_name: Level to dimension (default: lowest level)
        room_ids: Specific room IDs to dimension (default: all rooms)
        offset: Distance from room boundary (default: 1.0 ft)

    Returns:
        Summary of room dimensions with reference plane info
    """
    results = {
        "success": True,
        "level": level_name,
        "rooms_processed": 0,
        "room_dimensions": [],
        "reference_planes": [],
        "errors": []
    }

    # Get level info
    if not level_name:
        levels_response = await revit_get("/list_levels")
        levels = levels_response.get("levels", [])
        if levels:
            sorted_levels = sorted(levels, key=lambda x: x.get("elevation", 0))
            level_name = sorted_levels[0].get("name", "Level 1")
            results["level"] = level_name

    # Get rooms on level
    rooms_response = await revit_post("/list_elements", {
        "category_name": "Rooms",
        "level_name": level_name
    })

    rooms = rooms_response if isinstance(rooms_response, list) else rooms_response.get("elements", [])
    if room_ids:
        rooms = [r for r in rooms if r.get("id") in room_ids]

    if not rooms:
        return format_response({"success": False, "error": f"No rooms found on {level_name}"})

    results["rooms_found"] = len(rooms)

    # Create reference plane for this batch of rooms
    plane_name = f"{level_name} - Room Dimensions"
    plane_id = await get_or_create_reference_plane(plane_name, level_name, "floorPlan")

    if not plane_id:
        return format_response({"success": False, "error": f"Could not create reference plane for room dimensions"})

    results["reference_plane"] = plane_name

    # Process each room
    for room in rooms:
        room_id = room.get("id")
        room_name = room.get("name", f"Room {room_id}")
        boundary = room.get("boundary") or room.get("bounding_box")

        if not boundary:
            # Try to get detailed room info
            room_detail = await revit_post("/get_element_info", {"element_id": room_id})
            boundary = room_detail.get("boundary") or room_detail.get("bounding_box")

        if boundary:
            # Extract min/max
            if isinstance(boundary, dict):
                min_pt = boundary.get("min", [0, 0, 0])
                max_pt = boundary.get("max", [0, 0, 0])
            else:
                xs = [p[0] for p in boundary]
                ys = [p[1] for p in boundary]
                min_pt = [min(xs), min(ys), 0]
                max_pt = [max(xs), max(ys), 0]

            # Create width dimension
            width_dim = await revit_post("/create_dimension", {
                "element_ids": [room_id],
                "start_point": [min_pt[0], min_pt[1] + offset, 0],
                "end_point": [max_pt[0], min_pt[1] + offset, 0],
                "reference_plane_id": plane_id
            })

            # Create depth dimension
            depth_dim = await revit_post("/create_dimension", {
                "element_ids": [room_id],
                "start_point": [min_pt[0] + offset, min_pt[1], 0],
                "end_point": [min_pt[0] + offset, max_pt[1], 0],
                "reference_plane_id": plane_id
            })

            results["room_dimensions"].append({
                "room_id": room_id,
                "room_name": room_name,
                "width_dim_id": width_dim.get("dimension_id"),
                "depth_dim_id": depth_dim.get("dimension_id"),
                "plane": plane_name
            })

            results["rooms_processed"] += 1
        else:
            results["errors"].append(f"Room {room_id}: No boundary data found")

    results["total_dimensions"] = results["rooms_processed"] * 2  # Width + depth
    results["summary"] = f"Created {results['total_dimensions']} room dimensions (width + depth for each room) on '{plane_name}'"

    return format_response(results)


@mcp.tool()
@register_tool
async def auto_dimension_openings_refplane(
    level_name: Optional[str] = None,
    wall_ids: Optional[List[int]] = None,
    include_doors: bool = True,
    include_windows: bool = True,
    offset: float = 2.0,
    ctx: Context = None
) -> str:
    """
    Opening dimensioning with reference planes for organized output.

    For each wall with doors/windows, creates chain dimensions showing:
    Wall start → Door → Window → Wall end

    Args:
        level_name: Level to dimension (default: lowest level)
        wall_ids: Specific walls to process (default: all walls)
        include_doors: Include door dimensions (default: True)
        include_windows: Include window dimensions (default: True)
        offset: Distance from wall for dimension line (default: 2.0 ft)

    Returns:
        Summary of opening dimensions created
    """
    results = {
        "success": True,
        "level": level_name,
        "walls_processed": 0,
        "opening_chains_created": 0,
        "reference_planes": [],
        "errors": []
    }

    # Get level info
    if not level_name:
        levels_response = await revit_get("/list_levels")
        levels = levels_response.get("levels", [])
        if levels:
            sorted_levels = sorted(levels, key=lambda x: x.get("elevation", 0))
            level_name = sorted_levels[0].get("name", "Level 1")
            results["level"] = level_name

    # Get walls
    walls_response = await revit_post("/list_walls")
    all_walls = walls_response if isinstance(walls_response, list) else walls_response.get("walls", [])

    # Filter by level and selection
    level_lower = level_name.lower().strip()
    walls = [w for w in all_walls if w.get("level", w.get("level_name", "")).lower().strip() == level_lower]
    if wall_ids:
        walls = [w for w in walls if w.get("id") in wall_ids]

    if not walls:
        return format_response({"success": False, "error": f"No walls found on {level_name}"})

    # Get openings
    openings = []
    if include_doors:
        doors = await revit_post("/list_elements", {"category_name": "Doors", "level_name": level_name})
        doors = doors if isinstance(doors, list) else doors.get("elements", doors.get("doors", []))
        for door in doors:
            door["type"] = "door"
            openings.append(door)

    if include_windows:
        windows = await revit_post("/list_elements", {"category_name": "Windows", "level_name": level_name})
        windows = windows if isinstance(windows, list) else windows.get("elements", windows.get("windows", []))
        for window in windows:
            window["type"] = "window"
            openings.append(window)

    results["openings_found"] = len(openings)

    # Group openings by host wall
    wall_openings = {}
    for opening in openings:
        host_id = opening.get("host_id") or opening.get("wall_id") or opening.get("host")
        if host_id:
            if host_id not in wall_openings:
                wall_openings[host_id] = []
            wall_openings[host_id].append(opening)

    # Create dedicated reference plane for opening dimensions
    plane_name = f"{level_name} - Opening Dimensions"
    plane_id = await get_or_create_reference_plane(plane_name, level_name, "floorPlan")

    if plane_id:
        results["reference_plane"] = plane_name
        print(f"   [DIM-OPEN] Plane: {plane_name}")

        # Create chain dimensions for each wall with openings
        for wall in walls:
            wall_id = wall.get("id")
            if wall_id not in wall_openings:
                continue

            openings = wall_openings[wall_id]
            opening_ids = [o.get("id") for o in openings if o.get("id")]

            if len(opening_ids) >= 2:
                # Get wall endpoints
                start = wall.get("start_point", [0, 0, 0])
                end = wall.get("end_point", [0, 0, 0])
                dx = abs(end[0] - start[0])
                is_horizontal = dx > dy

                # Calculate dimension position
                if is_horizontal:
                    # Horizontal wall - dimension below
                    y_offset = min(start[1], end[1]) - offset
                    dim_start = [min(start[0], end[0]) - 2, y_offset, 0]
                    dim_end = [max(start[0], end[0]) + 2, y_offset, 0]
                else:
                    # Vertical wall - dimension to left
                    x_offset = min(start[0], end[0]) - offset
                    dim_start = [x_offset, min(start[1], end[1]) - 2, 0]
                    dim_end = [x_offset, max(start[1], end[1]) + 2, 0]

                # Create dimension
                dim_result = await revit_post("/create_dimension", {
                    "element_ids": [wall_id] + opening_ids,
                    "start_point": dim_start,
                    "end_point": dim_end,
                    "reference_plane_id": plane_id
                })

                if dim_result.get("status") != "error":
                    results["opening_chains_created"] += 1
                    results["opening_dimensions"].append({
                        "wall_id": wall_id,
                        "opening_count": len(opening_ids),
                        "dimension_id": dim_result.get("dimension_id")
                    })
                else:
                    results["errors"].append(f"Wall {wall_id}: {dim_result.get('message')}")
            else:
                print(f"   [DIM-OPEN] Wall {wall_id} has < 2 openings, skipping")

        results["walls_processed"] = len(wall_openings)
        results["summary"] = f"Created {results['opening_chains']} opening chain dimensions on '{plane_name}'"

    return format_response(results)


# =============================================================================
# EXPORT TO INSTALLATION
# =============================================================================

# Copy to: C:\Users\Administrator\Desktop\Software\RevitMCP\server\tools\
