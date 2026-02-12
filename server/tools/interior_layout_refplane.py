"""
Interior Layout with Reference Planes for RevitMCP
==================================================

Workflow:
1. Create reference planes to define room layouts (sketch phase)
2. Place walls along reference planes (build phase)

This approach provides:
- Flexible room layout design without committing to walls
- Clear visual organization with reference planes
- Easy modification of layouts before wall placement
- Better interior workflow for space planning

Tools:
- create_interior_layout_refplane: Create reference plane layout for rooms
- build_walls_from_layout: Place walls along reference plane layout
- create_room_partition: Create a partition wall with reference plane guide
"""

import httpx
import json
from typing import List, Optional, Dict, Any
from mcp.server.fastmcp import Context
from .registry import mcp, register_tool
from .error_helpers import format_error_response, ErrorCategory

REVIT_API_URL = "http://localhost:48884/revit_mcp"


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

async def revit_get(endpoint: str) -> dict:
    """GET request to Revit server."""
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
    """POST request to Revit server."""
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
# INTERIOR LAYOUT TOOLS
# =============================================================================

@mcp.tool()
@register_tool
async def create_interior_layout_refplane(
    level_name: str,
    origin: List[float],
    width: float,
    depth: float,
    num_rooms_x: int = 1,
    num_rooms_y: int = 1,
    layout_type: str = "grid",
    wall_thickness: float = 0.5,
    ctx: Context = None
) -> str:
    """
    Create interior room layout using reference planes (sketch phase).

    Creates a grid of reference planes to define room layouts before placing walls.
    Reference planes can be adjusted and rooms can be resized before building walls.

    Args:
        level_name: Level to create layout on (e.g., "Level 1")
        origin: Starting point [x, y, z] for layout
        width: Total width of the layout (feet)
        depth: Total depth of the layout (feet)
        num_rooms_x: Number of rooms in X direction (horizontal)
        num_rooms_y: Number of rooms in Y direction (vertical)
        layout_type: "grid" (regular), "custom" (manual room sizes)
        wall_thickness: Thickness of walls to be placed later (for spacing)

    Returns:
        Dictionary with created reference plane IDs and layout information

    Example:
        Create a 2x3 room grid (6 rooms total, each 12x10 ft):
        origin = [0, 0, 0]
        width = 24  # 2 rooms * 12 ft each
        depth = 30  # 3 rooms * 10 ft each
        num_rooms_x = 2
        num_rooms_y = 3
    """
    results = {
        "level": level_name,
        "layout_type": layout_type,
        "reference_planes": {"vertical": [], "horizontal": []},
        "rooms": [],
        "errors": []
    }

    try:
        # Calculate room dimensions
        room_width = width / num_rooms_x
        room_depth = depth / num_rooms_y

        x, y, z = origin

        # Create vertical reference planes (X-direction dividers)
        # We need num_rooms_x + 1 vertical planes
        for i in range(num_rooms_x + 1):
            plane_x = x + (i * room_width)
            start_point = [plane_x, y, z]
            end_point = [plane_x, y + depth, z]
            plane_name = f"{level_name} - V{i}"

            plane_payload = {
                "start_point": start_point,
                "end_point": end_point,
                "name": plane_name
            }

            plane_response = await revit_post("/create_reference_plane/", plane_payload)

            if plane_response.get("status") == "success" or "id" in plane_response:
                plane_id = plane_response.get("id") or plane_response.get("plane_id")
                results["reference_planes"]["vertical"].append({
                    "name": plane_name,
                    "id": plane_id,
                    "x": plane_x
                })
            else:
                results["errors"].append(f"Failed to create vertical plane {i}: {plane_response}")

        # Create horizontal reference planes (Y-direction dividers)
        # We need num_rooms_y + 1 horizontal planes
        for j in range(num_rooms_y + 1):
            plane_y = y + (j * room_depth)
            start_point = [x, plane_y, z]
            end_point = [x + width, plane_y, z]
            plane_name = f"{level_name} - H{j}"

            plane_payload = {
                "start_point": start_point,
                "end_point": end_point,
                "name": plane_name
            }

            plane_response = await revit_post("/create_reference_plane/", plane_payload)

            if plane_response.get("status") == "success" or "id" in plane_response:
                plane_id = plane_response.get("id") or plane_response.get("plane_id")
                results["reference_planes"]["horizontal"].append({
                    "name": plane_name,
                    "id": plane_id,
                    "y": plane_y
                })
            else:
                results["errors"].append(f"Failed to create horizontal plane {j}: {plane_response}")

        # Define room boundaries based on reference planes
        for room_idx in range(num_rooms_x * num_rooms_y):
            row = room_idx // num_rooms_x
            col = room_idx % num_rooms_x

            room_x = x + (col * room_width)
            room_y = y + (row * room_depth)

            results["rooms"].append({
                "index": room_idx,
                "position": [room_x + room_width/2, room_y + room_depth/2, z],
                "width": room_width,
                "depth": room_depth,
                "grid_position": f"R{row+1}C{col+1}"
            })

        results["status"] = "success"
        results["total_planes"] = len(results["reference_planes"]["vertical"]) + len(results["reference_planes"]["horizontal"])
        results["total_rooms"] = len(results["rooms"])
        results["summary"] = f"Created {results['total_planes']} reference planes for {num_rooms_x}x{num_rooms_y} room layout on '{level_name}'"

    except Exception as e:
        results["status"] = "error"
        results["errors"].append(str(e))
        results["summary"] = f"Failed to create layout: {str(e)}"

    return format_response(results)


@mcp.tool()
@register_tool
async def build_walls_from_layout(
    level_name: str,
    reference_plane_ids: List[int],
    wall_type_name: str = "Interior - Partition",
    wall_height: float = 10.0,
    wall_thickness: float = 0.5,
    create_exterior: bool = True,
    ctx: Context = None
) -> str:
    """
    Place walls along existing reference plane layout (build phase).

    Takes the reference planes created during layout and places walls along them.
    This completes the workflow: sketch layout with ref planes → build walls.

    Args:
        level_name: Level where layout was created
        reference_plane_ids: List of reference plane IDs to convert to walls
        wall_type_name: Type of wall to create
        wall_height: Height of walls (feet)
        wall_thickness: Thickness of walls (inches, for offset)
        create_exterior: Also create exterior walls around the perimeter

    Returns:
        Dictionary with created wall IDs and build information
    """
    results = {
        "level": level_name,
        "walls_created": [],
        "exterior_walls": [],
        "errors": []
    }

    try:
        # First, get reference plane details to determine geometry
        for plane_id in reference_plane_ids:
            plane_info = await revit_get(f"/get_reference_plane/{plane_id}")

            if plane_info.get("status") == "error":
                results["errors"].append(f"Could not get info for plane {plane_id}")
                continue

            # Extract start and end points from reference plane
            start_point = plane_info.get("start_point", plane_info.get("StartPoint"))
            end_point = plane_info.get("end_point", plane_info.get("EndPoint"))

            if not start_point or not end_point:
                results["errors"].append(f"Plane {plane_id} missing geometry info")
                continue

            # Create wall along reference plane
            wall_payload = {
                "level_name": level_name,
                "start_point": start_point,
                "end_point": end_point,
                "wall_type_name": wall_type_name,
                "height": wall_height
            }

            wall_response = await revit_post("/create_wall/", wall_payload)

            if wall_response.get("status") == "success" or "id" in wall_response:
                wall_id = wall_response.get("id") or wall_response.get("wall_id")
                results["walls_created"].append({
                    "reference_plane_id": plane_id,
                    "wall_id": wall_id,
                    "start": start_point,
                    "end": end_point
                })

        results["status"] = "success"
        results["total_walls"] = len(results["walls_created"])
        results["summary"] = f"Created {results['total_walls']} walls from reference planes on '{level_name}'"

        # Optionally create exterior walls
        if create_exterior and results["walls_created"]:
            # Calculate bounding box from all walls
            all_points = []
            for wall in results["walls_created"]:
                all_points.extend([wall["start"], wall["end"]])

            if all_points:
                min_x = min(p[0] for p in all_points)
                max_x = max(p[0] for p in all_points)
                min_y = min(p[1] for p in all_points)
                max_y = max(p[1] for p in all_points)

                # Create perimeter walls
                perimeter_walls = [
                    {"start": [min_x, min_y, all_points[0][2]], "end": [max_x, min_y, all_points[0][2]], "name": "South"},
                    {"start": [max_x, min_y, all_points[0][2]], "end": [max_x, max_y, all_points[0][2]], "name": "East"},
                    {"start": [max_x, max_y, all_points[0][2]], "end": [min_x, max_y, all_points[0][2]], "name": "North"},
                    {"start": [min_x, max_y, all_points[0][2]], "end": [min_x, min_y, all_points[0][2]], "name": "West"},
                ]

                for perimeter in perimeter_walls:
                    wall_payload = {
                        "level_name": level_name,
                        "start_point": perimeter["start"],
                        "end_point": perimeter["end"],
                        "wall_type_name": "Exterior - Brick on Mtl. Stud",
                        "height": wall_height
                    }

                    wall_response = await revit_post("/create_wall/", wall_payload)

                    if wall_response.get("status") == "success" or "id" in wall_response:
                        wall_id = wall_response.get("id") or wall_response.get("wall_id")
                        results["exterior_walls"].append({
                            "wall_id": wall_id,
                            "side": perimeter["name"]
                        })

                results["summary"] += f" plus {len(results['exterior_walls'])} exterior walls"

    except Exception as e:
        results["status"] = "error"
        results["errors"].append(str(e))
        results["summary"] = f"Failed to build walls: {str(e)}"

    return format_response(results)


@mcp.tool()
@register_tool
async def create_room_partition(
    level_name: str,
    room_center: List[float],
    partition_axis: str = "vertical",
    partition_length: float = 10.0,
    offset_from_center: float = 0.0,
    wall_type_name: str = "Interior - Partition",
    create_ref_plane: bool = True,
    ctx: Context = None
) -> str:
    """
    Create a single partition wall with optional reference plane guide.

    Useful for adding interior partitions to existing rooms.
    Creates both a reference plane (for layout visibility) and the partition wall.

    Args:
        level_name: Level to create partition on
        room_center: Center point of room [x, y, z]
        partition_axis: "vertical" (Y-direction) or "horizontal" (X-direction)
        partition_length: Length of partition wall (feet)
        offset_from_center: Offset from room center (feet, positive/right or up)
        wall_type_name: Type of partition wall
        create_ref_plane: Also create reference plane along partition line

    Returns:
        Dictionary with created wall and reference plane IDs
    """
    results = {
        "level": level_name,
        "partition": {
            "axis": partition_axis,
            "length": partition_length,
            "offset": offset_from_center
        },
        "wall_id": None,
        "ref_plane_id": None,
        "errors": []
    }

    try:
        x, y, z = room_center
        half_length = partition_length / 2

        # Calculate partition wall endpoints
        if partition_axis.lower() == "vertical":
            # Vertical partition (runs along Y)
            wall_x = x + offset_from_center
            start_point = [wall_x, y - half_length, z]
            end_point = [wall_x, y + half_length, z]
            ref_plane_name = f"Partition - V at X={wall_x:.2f}"
        else:
            # Horizontal partition (runs along X)
            wall_y = y + offset_from_center
            start_point = [x - half_length, wall_y, z]
            end_point = [x + half_length, wall_y, z]
            ref_plane_name = f"Partition - H at Y={wall_y:.2f}"

        # Create reference plane first (if requested)
        if create_ref_plane:
            ref_plane_payload = {
                "start_point": start_point,
                "end_point": end_point,
                "name": ref_plane_name
            }

            ref_response = await revit_post("/create_reference_plane/", ref_plane_payload)

            if ref_response.get("status") == "success" or "id" in ref_response:
                results["ref_plane_id"] = ref_response.get("id") or ref_response.get("plane_id")
            else:
                results["errors"].append(f"Reference plane creation failed: {ref_response}")

        # Create partition wall
        wall_payload = {
            "level_name": level_name,
            "start_point": start_point,
            "end_point": end_point,
            "wall_type_name": wall_type_name
        }

        wall_response = await revit_post("/create_wall/", wall_payload)

        if wall_response.get("status") == "success" or "id" in wall_response:
            results["wall_id"] = wall_response.get("id") or wall_response.get("wall_id")
            results["status"] = "success"
            results["summary"] = f"Created {partition_axis} partition wall (length: {partition_length}' at offset {offset_from_center}')"
        else:
            results["status"] = "error"
            results["errors"].append(f"Wall creation failed: {wall_response}")
            results["summary"] = "Failed to create partition wall"

    except Exception as e:
        results["status"] = "error"
        results["errors"].append(str(e))
        results["summary"] = f"Failed to create partition: {str(e)}"

    return format_response(results)


@mcp.tool()
@register_tool
async def create_custom_room_layout(
    level_name: str,
    room_boundaries: List[Dict[str, Any]],
    create_ref_planes: bool = True,
    ref_plane_spacing: float = 2.0,
    ctx: Context = None
) -> str:
    """
    Create custom room layout from defined room boundaries.

    Each room boundary defines a rectangular space. Reference planes are created
    between rooms to define the layout before walls are placed.

    Args:
        level_name: Level to create layout on
        room_boundaries: List of room definitions, each with:
            - "origin": [x, y, z] corner point
            - "width": Room width (feet)
            - "depth": Room depth (feet)
            - "name": Optional room name
        create_ref_planes: Create reference planes along room boundaries
        ref_plane_spacing: Spacing for reference plane naming

    Returns:
        Dictionary with layout information and element IDs
    """
    results = {
        "level": level_name,
        "rooms_created": [],
        "reference_planes": [],
        "errors": []
    }

    try:
        for idx, room_def in enumerate(room_boundaries):
            origin = room_def.get("origin", [0, 0, 0])
            width = room_def.get("width", 10.0)
            depth = room_def.get("depth", 10.0)
            name = room_def.get("name", f"Room {idx+1}")

            x, y, z = origin

            room_result = {
                "name": name,
                "origin": origin,
                "width": width,
                "depth": depth,
                "ref_planes": []
            }

            if create_ref_planes:
                # Create 4 reference planes for each room boundary
                # Bottom edge
                for edge_name, start, end in [
                    ("bottom", [x, y, z], [x + width, y, z]),
                    ("right", [x + width, y, z], [x + width, y + depth, z]),
                    ("top", [x + width, y + depth, z], [x, y + depth, z]),
                    ("left", [x, y + depth, z], [x, y, z])
                ]:
                    plane_name = f"{name} - {edge_name}"

                    plane_payload = {
                        "start_point": start,
                        "end_point": end,
                        "name": plane_name
                    }

                    plane_response = await revit_post("/create_reference_plane/", plane_payload)

                    if plane_response.get("status") == "success" or "id" in plane_response:
                        plane_id = plane_response.get("id") or plane_response.get("plane_id")
                        room_result["ref_planes"].append({
                            "edge": edge_name,
                            "id": plane_id,
                            "name": plane_name
                        })
                        results["reference_planes"].append(plane_id)
                    else:
                        results["errors"].append(f"Failed to create {edge_name} plane for {name}")

            results["rooms_created"].append(room_result)

        results["status"] = "success"
        results["total_rooms"] = len(results["rooms_created"])
        results["total_ref_planes"] = len(results["reference_planes"])
        results["summary"] = f"Created layout for {results['total_rooms']} custom rooms with {results['total_ref_planes']} reference planes"

    except Exception as e:
        results["status"] = "error"
        results["errors"].append(str(e))
        results["summary"] = f"Failed to create custom layout: {str(e)}"

    return format_response(results)
