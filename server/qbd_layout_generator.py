"""
QBD Layout Generator
====================
Converts QBD answers into a relationship-based floor plan.

Flow:
1. QBD answers → SpatialGraph (relationships)
2. SpatialGraph → PlacedLayout (coordinates)
3. PlacedLayout → Output format (Revit or ArchEngine)

Supports multiple output formats:
- REVIT: Feet, Revit wall type variables
- ARCHENGINE: Millimeters for UE5 viewer (auto-converts to cm)
"""

import math
from enum import Enum
from typing import Dict, List, Any, Optional

from room_relationships import SpatialGraph, Zone, OpeningType, ROOM_TYPES
from wall_graph import LayoutSpec, WallType
from coordinate_solver import solve_layout, PlacedLayout, WallCoordinate


# =============================================================================
# OUTPUT FORMAT
# =============================================================================

class OutputFormat(Enum):
    """Output format for generated layouts."""
    REVIT = "revit"           # Feet, Revit wall type variables
    ARCHENGINE = "archengine" # mm for UE5 viewer (converts to cm internally)


# Unit conversion constants
FEET_TO_MM = 304.8  # 1 foot = 304.8 mm
FEET_TO_CM = 30.48  # 1 foot = 30.48 cm


# =============================================================================
# QBD ANSWERS → SPATIAL GRAPH
# =============================================================================

def create_spatial_graph_from_qbd(answers: Dict) -> SpatialGraph:
    """
    Create a SpatialGraph from QBD answers.

    Args:
        answers: Dict of QBD answers (bedrooms, bathrooms, sqft, garage, etc.)

    Returns:
        SpatialGraph with rooms and relationships defined
    """
    graph = SpatialGraph()

    # Parse answers
    sqft = int(answers.get("sqft", answers.get("com_sqft", answers.get("mixed_sqft", "1200"))))
    bedrooms = int(answers.get("bedrooms", "2").replace("+", ""))
    bathrooms_str = answers.get("bathrooms", "1")
    bathrooms = int(float(bathrooms_str.replace("+", "")))
    garage = answers.get("garage", "none")
    special_rooms = answers.get("special_rooms", [])
    if isinstance(special_rooms, str):
        special_rooms = [special_rooms]
    style = answers.get("style", "modern")

    # Determine if open concept based on style
    open_concept = style in ["modern", "contemporary", "minimal"]

    # =========================================================================
    # ADD ROOMS
    # =========================================================================

    # Entry (always present)
    graph.add_room("entry", "entry", min_area=max(40, int(sqft * 0.03)))

    # Public zone
    graph.add_room("living", "living", min_area=max(180, int(sqft * 0.18)))
    graph.add_room("kitchen", "kitchen", min_area=max(100, int(sqft * 0.10)))

    if sqft > 800:
        graph.add_room("dining", "dining", min_area=max(100, int(sqft * 0.08)))

    # Hallway (if multiple bedrooms)
    if bedrooms > 1:
        graph.add_room("hallway", "hallway", min_area=max(50, int(sqft * 0.04)))

    # Primary bedroom suite
    if bedrooms > 0:
        graph.add_room("primary_bedroom", "primary_bedroom",
                      min_area=max(150, int(sqft * 0.14)))
        graph.add_room("primary_bath", "primary_bath",
                      min_area=max(60, int(sqft * 0.05)))
        graph.add_room("primary_closet", "walk_in_closet",
                      min_area=max(30, int(sqft * 0.025)))

    # Additional bedrooms
    for i in range(2, bedrooms + 1):
        graph.add_room(f"bedroom_{i}", "bedroom",
                      name=f"Bedroom {i}",
                      min_area=max(120, int(sqft * 0.10)))
        graph.add_room(f"closet_{i}", "closet",
                      name=f"Closet {i}",
                      min_area=max(15, int(sqft * 0.015)))

    # Additional bathrooms
    if bathrooms > 1:
        graph.add_room("bathroom_2", "bathroom",
                      name="Bathroom 2",
                      min_area=max(45, int(sqft * 0.035)))

    if bathrooms > 2:
        # Powder room near entry
        graph.add_room("powder_room", "powder_room",
                      min_area=max(25, int(sqft * 0.02)))

    # Laundry
    graph.add_room("laundry", "laundry", min_area=max(35, int(sqft * 0.025)))

    # Garage + mudroom
    if garage != "none":
        garage_area = {"1car": 220, "2car": 440, "3car": 660}.get(garage, 440)
        graph.add_room("garage", "garage", min_area=garage_area)
        graph.add_room("mudroom", "mudroom", min_area=max(40, int(sqft * 0.03)))

    # Special rooms
    if "office" in special_rooms:
        graph.add_room("office", "office", min_area=max(100, int(sqft * 0.06)))

    if "mudroom" in special_rooms and garage == "none":
        graph.add_room("mudroom", "mudroom", min_area=max(40, int(sqft * 0.03)))

    if "pantry" in special_rooms:
        graph.add_room("pantry", "pantry", min_area=max(25, int(sqft * 0.02)))

    # =========================================================================
    # DEFINE RELATIONSHIPS
    # =========================================================================

    # Entry connections
    graph.connect("entry", "living")

    # Public zone relationships
    if open_concept:
        if "dining" in graph.rooms:
            graph.open_to("living", "dining")
            graph.open_to("dining", "kitchen")
        else:
            graph.open_to("living", "kitchen")
    else:
        if "dining" in graph.rooms:
            graph.connect("living", "dining", OpeningType.CASED_OPENING)
            graph.connect("dining", "kitchen")
        else:
            graph.connect("living", "kitchen")

    # Hallway connections
    if "hallway" in graph.rooms:
        graph.connect("living", "hallway")

        # Connect bedrooms to hallway
        graph.connect("hallway", "primary_bedroom")
        for i in range(2, bedrooms + 1):
            graph.connect("hallway", f"bedroom_{i}")

        # Connect bathroom to hallway
        if "bathroom_2" in graph.rooms:
            graph.connect("hallway", "bathroom_2")

        # Laundry often off hallway
        graph.connect("hallway", "laundry")

    else:
        # Single bedroom - connect directly to living
        if "primary_bedroom" in graph.rooms:
            graph.connect("living", "primary_bedroom")
        graph.connect("living", "laundry")

    # Primary suite connections
    if "primary_bedroom" in graph.rooms:
        graph.attached("primary_bedroom", "primary_bath")
        graph.attached("primary_bedroom", "primary_closet")

    # Secondary bedroom closets
    for i in range(2, bedrooms + 1):
        graph.attached(f"bedroom_{i}", f"closet_{i}")

    # Powder room near entry
    if "powder_room" in graph.rooms:
        graph.connect("entry", "powder_room")

    # Garage + mudroom connections
    if "garage" in graph.rooms:
        graph.connect("garage", "mudroom")
        graph.connect("mudroom", "kitchen")

        # Isolate garage from bedrooms (noise, fumes)
        if "primary_bedroom" in graph.rooms:
            graph.isolate("garage", "primary_bedroom")
        for i in range(2, bedrooms + 1):
            graph.isolate("garage", f"bedroom_{i}")

    # Pantry connected to kitchen
    if "pantry" in graph.rooms:
        graph.connect("kitchen", "pantry")

    # Office
    if "office" in graph.rooms:
        if "hallway" in graph.rooms:
            graph.connect("hallway", "office")
        else:
            graph.connect("living", "office")

    # =========================================================================
    # GROUPINGS (for plumbing efficiency)
    # =========================================================================

    wet_rooms = ["kitchen", "laundry"]
    if "primary_bath" in graph.rooms:
        wet_rooms.append("primary_bath")
    if "bathroom_2" in graph.rooms:
        wet_rooms.append("bathroom_2")
    if "powder_room" in graph.rooms:
        wet_rooms.append("powder_room")

    if len(wet_rooms) >= 2:
        graph.group(*wet_rooms)

    return graph


# =============================================================================
# PLACED LAYOUT → OUTPUT FORMAT
# =============================================================================

def layout_to_walls(layout: PlacedLayout,
                   output_format: OutputFormat = OutputFormat.REVIT,
                   level_name: str = "Level 1",
                   wall_height: float = 10.0,
                   exterior_wall_type: str = None,
                   interior_wall_type: str = None,
                   wet_wall_type: str = None) -> List[Dict]:
    """
    Convert a PlacedLayout to wall definitions.

    Args:
        layout: PlacedLayout from coordinate solver
        output_format: Target output format (REVIT or ARCHENGINE)
        level_name: Level name
        wall_height: Wall height in feet (converted for ArchEngine)
        exterior_wall_type: Wall type for exterior walls
        interior_wall_type: Wall type for interior walls
        wet_wall_type: Wall type for wet walls (plumbing)

    Returns:
        List of wall dicts
    """
    walls_batch = []

    # Unit conversion factor
    unit_scale = FEET_TO_MM if output_format == OutputFormat.ARCHENGINE else 1.0

    for idx, wall in enumerate(layout.walls):
        # Skip open walls (no physical wall)
        if wall.wall_type == WallType.NONE:
            continue

        # Determine wall type and category
        if wall.wall_type == WallType.EXTERIOR:
            category = "exterior"
            if output_format == OutputFormat.REVIT:
                type_str = exterior_wall_type or "${default_exterior_wall_type}"
            else:
                type_str = "ext_2x6_r21"  # ArchEngine wall type ID
        elif wall.wall_type == WallType.WET:
            category = "wet_wall"
            if output_format == OutputFormat.REVIT:
                type_str = wet_wall_type or "${default_wet_wall_type}"
            else:
                type_str = "wet_2x6"  # ArchEngine wall type ID
        else:
            category = "interior"
            if output_format == OutputFormat.REVIT:
                type_str = interior_wall_type or "${default_interior_wall_type}"
            else:
                type_str = "int_2x4"  # ArchEngine wall type ID

        # Convert coordinates
        start_x = wall.start.x * unit_scale
        start_y = wall.start.y * unit_scale
        end_x = wall.end.x * unit_scale
        end_y = wall.end.y * unit_scale
        height = wall_height * unit_scale

        wall_dict = {
            "start": [start_x, 0, start_y],  # [x, y, z] - y is up in ArchEngine
            "end": [end_x, 0, end_y],
            "height": height,
            "wall_type": type_str,
            "level_name": level_name,
            "category": category,
            "rooms": [wall.room1, wall.room2]
        }

        # Add wall index for ArchEngine door/window references
        if output_format == OutputFormat.ARCHENGINE:
            wall_dict["wall_index"] = idx

        walls_batch.append(wall_dict)

    return walls_batch


# Keep backwards-compatible alias
def layout_to_revit_walls(layout: PlacedLayout,
                         level_name: str = "Level 1",
                         wall_height: float = 10.0,
                         exterior_wall_type: str = None,
                         interior_wall_type: str = None,
                         wet_wall_type: str = None) -> List[Dict]:
    """Backwards-compatible wrapper for layout_to_walls with REVIT format."""
    return layout_to_walls(
        layout,
        OutputFormat.REVIT,
        level_name,
        wall_height,
        exterior_wall_type,
        interior_wall_type,
        wet_wall_type
    )


def layout_to_doors(layout: PlacedLayout,
                   output_format: OutputFormat = OutputFormat.REVIT,
                   level_name: str = "Level 1",
                   wall_list: List[Dict] = None) -> List[Dict]:
    """
    Extract door placements from layout.

    Args:
        layout: PlacedLayout from coordinate solver
        output_format: Target output format (REVIT or ARCHENGINE)
        level_name: Level name
        wall_list: Optional wall list (for wall_index lookup in ArchEngine format)

    Returns:
        List of door placement dicts
    """
    doors = []

    # Unit conversion factor
    unit_scale = FEET_TO_MM if output_format == OutputFormat.ARCHENGINE else 1.0

    # Build wall index lookup if needed
    wall_indices = {}
    if wall_list:
        for idx, w in enumerate(wall_list):
            wall_indices[w.get("wall_id", f"wall_{idx}")] = idx

    for wall_idx, wall in enumerate(layout.walls):
        for open_start, open_end, open_type in wall.openings:
            if open_type.value in ["door", "double_door", "pocket_door", "barn_door", "french_door"]:
                # Door center
                center_x = (open_start.x + open_end.x) / 2 * unit_scale
                center_y = (open_start.y + open_end.y) / 2 * unit_scale

                # Door width
                width = math.sqrt((open_end.x - open_start.x)**2 +
                                 (open_end.y - open_start.y)**2) * unit_scale

                # Standard door height (6'8" = 80 inches = 2032mm)
                height = 6.67 * unit_scale  # 6'8" in feet

                door_dict = {
                    "x": center_x,
                    "y": center_y,
                    "width": width,
                    "type": open_type.value,
                    "room1": wall.room1,
                    "room2": wall.room2,
                    "level_name": level_name
                }

                if output_format == OutputFormat.ARCHENGINE:
                    # ArchEngine format includes wall_index, height, offset, swing
                    door_dict["wall_index"] = wall_indices.get(wall.wall_id, wall_idx)
                    door_dict["height"] = height
                    # Calculate offset from wall start
                    wall_start_x = wall.start.x * unit_scale
                    wall_start_y = wall.start.y * unit_scale
                    offset = math.sqrt((center_x - wall_start_x)**2 +
                                      (center_y - wall_start_y)**2)
                    door_dict["offset"] = offset
                    door_dict["swing"] = "left_in"  # Default swing direction
                else:
                    door_dict["wall_id"] = wall.wall_id

                doors.append(door_dict)

    return doors


def layout_to_rooms_data(layout: PlacedLayout,
                        output_format: OutputFormat = OutputFormat.REVIT) -> Dict[str, Dict]:
    """
    Extract room data from layout for room boundaries/tags.

    Args:
        layout: PlacedLayout from coordinate solver
        output_format: Target output format (REVIT or ARCHENGINE)

    Returns:
        Dict of room_id -> room data
    """
    rooms = {}

    # Unit conversion factor
    unit_scale = FEET_TO_MM if output_format == OutputFormat.ARCHENGINE else 1.0
    area_scale = (FEET_TO_MM ** 2) if output_format == OutputFormat.ARCHENGINE else 1.0

    # Zone mapping for ArchEngine
    zone_mapping = {
        "living": "public",
        "dining": "public",
        "kitchen": "service",
        "entry": "circulation",
        "hallway": "circulation",
        "primary_bedroom": "private",
        "bedroom": "private",
        "primary_bath": "private",
        "bathroom": "private",
        "powder_room": "service",
        "closet": "private",
        "walk_in_closet": "private",
        "laundry": "service",
        "garage": "service",
        "mudroom": "circulation",
        "office": "private",
        "pantry": "service",
    }

    for room_id, room in layout.rooms.items():
        room_dict = {
            "name": room_id.replace("_", " ").title(),
            "bounds": {
                "x": room.rect.x * unit_scale,
                "y": room.rect.y * unit_scale,
                "width": room.rect.width * unit_scale,
                "height": room.rect.height * unit_scale
            },
            "area": room.area * area_scale,
            "center": {
                "x": room.center.x * unit_scale,
                "y": room.center.y * unit_scale
            }
        }

        if output_format == OutputFormat.ARCHENGINE:
            # Add room_type and zone for ArchEngine
            room_type = room_id.split("_")[0] if "_" in room_id else room_id
            room_dict["room_type"] = room_type
            room_dict["zone"] = zone_mapping.get(room_type, "private")

        rooms[room_id] = room_dict

    return rooms


# =============================================================================
# MAIN GENERATOR FUNCTION
# =============================================================================

def generate_floor_plan_from_qbd(answers: Dict,
                                 width: float = None,
                                 depth: float = None,
                                 grid_size: float = 2.0,
                                 max_nodes: int = 50000,
                                 output_format: OutputFormat = OutputFormat.REVIT) -> Dict:
    """
    Generate a complete floor plan from QBD answers.

    Args:
        answers: QBD answer dict
        width: Building width (auto-calculated if None)
        depth: Building depth (auto-calculated if None)
        grid_size: Grid snap size
        max_nodes: Max solver nodes
        output_format: Target output format (REVIT or ARCHENGINE)

    Returns:
        Dict with walls_batch, doors, rooms, and metadata
    """
    # Calculate dimensions if not provided
    sqft = int(answers.get("sqft", answers.get("com_sqft", answers.get("mixed_sqft", "1200"))))

    if width is None or depth is None:
        ratio = 1.4  # Golden ratio-ish
        depth = math.sqrt(sqft / ratio)
        width = sqft / depth

    width = round(width, 0)
    depth = round(depth, 0)

    format_name = output_format.value.upper()
    print(f"[QBD Layout] Generating {width}x{depth} ({sqft} sqft) for {format_name}")

    # Step 1: Create spatial graph from answers
    graph = create_spatial_graph_from_qbd(answers)
    print(f"[QBD Layout] Created graph with {len(graph.rooms)} rooms")

    # Validate
    issues = graph.validate()
    if issues:
        print(f"[QBD Layout] Validation issues: {issues}")

    # Step 2: Solve layout
    layout = solve_layout(graph, width, depth, grid_size, max_nodes)

    if not layout.rooms:
        return {
            "success": False,
            "error": "Could not place any rooms. Try larger dimensions or fewer rooms.",
            "width": width,
            "depth": depth,
            "sqft": sqft,
            "output_format": output_format.value
        }

    print(f"[QBD Layout] Placed {len(layout.rooms)}/{len(graph.rooms)} rooms")

    # Step 3: Convert to target format
    walls_batch = layout_to_walls(layout, output_format)
    doors = layout_to_doors(layout, output_format, wall_list=walls_batch)
    rooms_data = layout_to_rooms_data(layout, output_format)

    # Unit conversion for dimensions in result
    unit_scale = FEET_TO_MM if output_format == OutputFormat.ARCHENGINE else 1.0
    area_scale = (FEET_TO_MM ** 2) if output_format == OutputFormat.ARCHENGINE else 1.0

    result = {
        "success": True,
        "width": width * unit_scale,
        "depth": depth * unit_scale,
        "sqft": sqft,  # Keep sqft in sqft (don't convert to mm²)
        "walls_batch": walls_batch,
        "doors": doors,
        "rooms": rooms_data,
        "is_complete": layout.is_complete,
        "unplaced_rooms": layout.unplaced_rooms,
        "score": layout.score,
        "output_format": output_format.value,
        "summary": {
            "total_walls": len(walls_batch),
            "exterior_walls": len([w for w in walls_batch if w["category"] == "exterior"]),
            "interior_walls": len([w for w in walls_batch if w["category"] == "interior"]),
            "wet_walls": len([w for w in walls_batch if w["category"] == "wet_wall"]),
            "doors": len(doors),
            "rooms_placed": len(layout.rooms),
            "rooms_requested": len(graph.rooms)
        }
    }

    # Add ArchEngine-specific fields
    if output_format == OutputFormat.ARCHENGINE:
        result["qbd_answers"] = answers

    return result


# =============================================================================
# ARCHENGINE EXPORT
# =============================================================================

def export_for_archengine(answers: Dict,
                          width: float = None,
                          depth: float = None,
                          output_path: str = None) -> Dict:
    """
    Export a floor plan in ArchEngine format (compatible with UE5 viewer).

    Args:
        answers: QBD answer dict
        width: Building width in feet (auto-calculated if None)
        depth: Building depth in feet (auto-calculated if None)
        output_path: Optional path to save JSON file

    Returns:
        Dict in ArchEngine QBD format (mm units)
    """
    import json

    result = generate_floor_plan_from_qbd(
        answers,
        width=width,
        depth=depth,
        output_format=OutputFormat.ARCHENGINE
    )

    if output_path and result["success"]:
        with open(output_path, "w") as f:
            json.dump(result, f, indent=2)
        print(f"[ArchEngine] Exported to {output_path}")

    return result


def export_for_revit(answers: Dict,
                     width: float = None,
                     depth: float = None) -> Dict:
    """
    Export a floor plan in Revit format (feet units).

    Args:
        answers: QBD answer dict
        width: Building width in feet (auto-calculated if None)
        depth: Building depth in feet (auto-calculated if None)

    Returns:
        Dict in Revit format (feet units)
    """
    return generate_floor_plan_from_qbd(
        answers,
        width=width,
        depth=depth,
        output_format=OutputFormat.REVIT
    )


# =============================================================================
# GENERATE EXECUTION PLAN
# =============================================================================

def generate_qbd_plan(answers: Dict, output_format: OutputFormat = OutputFormat.REVIT) -> List[Dict]:
    """
    Generate a Revit execution plan from QBD answers.

    This replaces the old room-list based approach with the
    relationship-based layout system.

    Args:
        answers: QBD answer dict
        output_format: Target output format (default REVIT)

    Returns:
        List of execution steps for Revit
    """
    # Generate the layout
    result = generate_floor_plan_from_qbd(answers, output_format=output_format)

    if not result["success"]:
        return [{
            "step": 1,
            "tool": "error",
            "description": "Layout generation failed",
            "args": {"error": result.get("error", "Unknown error")}
        }]

    width = result["width"]
    depth = result["depth"]

    # Build execution plan
    plan = [
        {
            "step": 1,
            "tool": "create_levels_batch",
            "description": "Create floor levels",
            "args": {
                "levels": [
                    {"name": "Level 1", "elevation": 0.0},
                    {"name": "Roof Level", "elevation": 10.0}
                ]
            }
        },
        {
            "step": 2,
            "tool": "create_walls_batch",
            "description": f"Create walls ({result['summary']['total_walls']} walls)",
            "args": {
                "walls": result["walls_batch"]
            }
        },
        {
            "step": 3,
            "tool": "create_floor",
            "description": "Create floor slab",
            "args": {
                "points": [[0, 0, 0], [width, 0, 0],
                          [width, depth, 0], [0, depth, 0]],
                "level_name": "Level 1"
            }
        },
        {
            "step": 4,
            "tool": "create_roof_footprint",
            "description": "Create roof",
            "args": {
                "points": [[0, 0, 0], [width, 0, 0],
                          [width, depth, 0], [0, depth, 0]],
                "level_name": "Roof Level",
                "slope_degrees": 0.0
            }
        }
    ]

    # Add door placements if we have doors
    if result["doors"]:
        plan.append({
            "step": 5,
            "tool": "create_doors_batch",
            "description": f"Place doors ({len(result['doors'])} doors)",
            "args": {
                "doors": result["doors"]
            }
        })

    return plan


# =============================================================================
# TEST
# =============================================================================

if __name__ == "__main__":
    import json

    print("=" * 60)
    print("QBD LAYOUT GENERATOR TEST")
    print("=" * 60)

    # Simulate simple QBD answers (fewer rooms for faster test)
    test_answers = {
        "start": "residential",
        "res_type": "single_family",
        "bedrooms": "2",
        "bathrooms": "1",
        "sqft": "1200",
        "garage": "none",
        "special_rooms": [],
        "style": "modern"
    }

    print(f"\nTest answers: {test_answers}")

    # Test REVIT format
    print("\n" + "-" * 40)
    print("REVIT FORMAT (feet)")
    print("-" * 40)

    revit_result = generate_floor_plan_from_qbd(
        test_answers,
        grid_size=4.0,
        max_nodes=10000,
        output_format=OutputFormat.REVIT
    )

    if revit_result["success"]:
        print(f"\n[OK] Revit layout generated!")
        print(f"   Dimensions: {revit_result['width']}x{revit_result['depth']} ft = {revit_result['sqft']} sqft")
        print(f"   Format: {revit_result['output_format']}")
        print(f"   Complete: {revit_result['is_complete']}")

        print(f"\n   Walls (first 3):")
        for wall in revit_result["walls_batch"][:3]:
            print(f"      {wall['category']}: ({wall['start'][0]:.1f}, {wall['start'][2]:.1f}) -> ({wall['end'][0]:.1f}, {wall['end'][2]:.1f}) ft")

    # Test ARCHENGINE format
    print("\n" + "-" * 40)
    print("ARCHENGINE FORMAT (mm)")
    print("-" * 40)

    arch_result = generate_floor_plan_from_qbd(
        test_answers,
        grid_size=4.0,
        max_nodes=10000,
        output_format=OutputFormat.ARCHENGINE
    )

    if arch_result["success"]:
        print(f"\n[OK] ArchEngine layout generated!")
        print(f"   Dimensions: {arch_result['width']:.0f}x{arch_result['depth']:.0f} mm = {arch_result['sqft']} sqft")
        print(f"   Format: {arch_result['output_format']}")
        print(f"   Complete: {arch_result['is_complete']}")

        print(f"\n   Walls (first 3):")
        for wall in arch_result["walls_batch"][:3]:
            print(f"      {wall['category']}: ({wall['start'][0]:.0f}, {wall['start'][2]:.0f}) -> ({wall['end'][0]:.0f}, {wall['end'][2]:.0f}) mm")

        print(f"\n   Rooms (first 3):")
        for room_id, room_data in list(arch_result["rooms"].items())[:3]:
            print(f"      {room_id}: {room_data['area']:.0f} mm², zone={room_data.get('zone', 'N/A')}")

        # Save sample ArchEngine output
        sample_path = "test_archengine_output.json"
        with open(sample_path, "w") as f:
            json.dump(arch_result, f, indent=2)
        print(f"\n   Sample saved to: {sample_path}")

    # Test convenience functions
    print("\n" + "-" * 40)
    print("CONVENIENCE FUNCTIONS")
    print("-" * 40)

    revit_export = export_for_revit(test_answers)
    print(f"   export_for_revit: {revit_export['output_format']}, {revit_export['width']}x{revit_export['depth']} ft")

    arch_export = export_for_archengine(test_answers)
    print(f"   export_for_archengine: {arch_export['output_format']}, {arch_export['width']:.0f}x{arch_export['depth']:.0f} mm")

    # Test execution plan generation
    print("\n" + "=" * 60)
    print("EXECUTION PLAN TEST")
    print("=" * 60)

    plan = generate_qbd_plan(test_answers)
    for step in plan:
        print(f"\n   Step {step['step']}: {step['tool']}")
        print(f"      {step['description']}")
