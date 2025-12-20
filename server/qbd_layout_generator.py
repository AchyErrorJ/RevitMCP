"""
QBD Layout Generator
====================
Converts QBD answers into a relationship-based floor plan.

Flow:
1. QBD answers → SpatialGraph (relationships)
2. SpatialGraph → PlacedLayout (coordinates)
3. PlacedLayout → Revit commands (walls batch)
"""

import math
from typing import Dict, List, Any, Optional

from room_relationships import SpatialGraph, Zone, OpeningType, ROOM_TYPES
from wall_graph import LayoutSpec, WallType
from coordinate_solver import solve_layout, PlacedLayout, WallCoordinate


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
# PLACED LAYOUT → REVIT COMMANDS
# =============================================================================

def layout_to_revit_walls(layout: PlacedLayout,
                         level_name: str = "Level 1",
                         wall_height: float = 10.0,
                         exterior_wall_type: str = None,
                         interior_wall_type: str = None,
                         wet_wall_type: str = None) -> List[Dict]:
    """
    Convert a PlacedLayout to Revit create_walls_batch format.

    Args:
        layout: PlacedLayout from coordinate solver
        level_name: Revit level name
        wall_height: Wall height in feet
        exterior_wall_type: Wall type for exterior walls
        interior_wall_type: Wall type for interior walls
        wet_wall_type: Wall type for wet walls (plumbing)

    Returns:
        List of wall dicts for create_walls_batch
    """
    walls_batch = []

    for wall in layout.walls:
        # Determine wall type string
        if wall.wall_type == WallType.EXTERIOR:
            type_str = exterior_wall_type or "${default_exterior_wall_type}"
            category = "exterior"
        elif wall.wall_type == WallType.WET:
            type_str = wet_wall_type or "${default_wet_wall_type}"
            category = "wet_wall"
        else:
            type_str = interior_wall_type or "${default_interior_wall_type}"
            category = "interior"

        # Skip open walls (no physical wall)
        if wall.wall_type == WallType.NONE:
            continue

        wall_dict = {
            "start": [wall.start.x, wall.start.y, 0],
            "end": [wall.end.x, wall.end.y, 0],
            "height": wall_height,
            "wall_type": type_str,
            "level_name": level_name,
            "category": category,
            "rooms": [wall.room1, wall.room2]
        }

        walls_batch.append(wall_dict)

    return walls_batch


def layout_to_doors(layout: PlacedLayout,
                   level_name: str = "Level 1") -> List[Dict]:
    """
    Extract door placements from layout.

    Returns:
        List of door placement dicts
    """
    doors = []

    for wall in layout.walls:
        for open_start, open_end, open_type in wall.openings:
            if open_type.value in ["door", "double_door", "pocket_door", "barn_door", "french_door"]:
                # Door center
                center_x = (open_start.x + open_end.x) / 2
                center_y = (open_start.y + open_end.y) / 2

                # Door width
                width = math.sqrt((open_end.x - open_start.x)**2 +
                                 (open_end.y - open_start.y)**2)

                doors.append({
                    "x": center_x,
                    "y": center_y,
                    "width": width,
                    "type": open_type.value,
                    "wall_id": wall.wall_id,
                    "room1": wall.room1,
                    "room2": wall.room2,
                    "level_name": level_name
                })

    return doors


def layout_to_rooms_data(layout: PlacedLayout) -> Dict[str, Dict]:
    """
    Extract room data from layout for room boundaries/tags.

    Returns:
        Dict of room_id -> room data
    """
    rooms = {}

    for room_id, room in layout.rooms.items():
        rooms[room_id] = {
            "name": room_id.replace("_", " ").title(),
            "bounds": {
                "x": room.rect.x,
                "y": room.rect.y,
                "width": room.rect.width,
                "height": room.rect.height
            },
            "area": room.area,
            "center": {
                "x": room.center.x,
                "y": room.center.y
            }
        }

    return rooms


# =============================================================================
# MAIN GENERATOR FUNCTION
# =============================================================================

def generate_floor_plan_from_qbd(answers: Dict,
                                 width: float = None,
                                 depth: float = None,
                                 grid_size: float = 2.0,
                                 max_nodes: int = 50000) -> Dict:
    """
    Generate a complete floor plan from QBD answers.

    Args:
        answers: QBD answer dict
        width: Building width (auto-calculated if None)
        depth: Building depth (auto-calculated if None)
        grid_size: Grid snap size
        max_nodes: Max solver nodes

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

    print(f"[QBD Layout] Generating {width}x{depth} ({sqft} sqft)")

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
            "sqft": sqft
        }

    print(f"[QBD Layout] Placed {len(layout.rooms)}/{len(graph.rooms)} rooms")

    # Step 3: Convert to Revit format
    walls_batch = layout_to_revit_walls(layout)
    doors = layout_to_doors(layout)
    rooms_data = layout_to_rooms_data(layout)

    return {
        "success": True,
        "width": width,
        "depth": depth,
        "sqft": sqft,
        "walls_batch": walls_batch,
        "doors": doors,
        "rooms": rooms_data,
        "is_complete": layout.is_complete,
        "unplaced_rooms": layout.unplaced_rooms,
        "score": layout.score,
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


# =============================================================================
# GENERATE EXECUTION PLAN
# =============================================================================

def generate_qbd_plan(answers: Dict) -> List[Dict]:
    """
    Generate a Revit execution plan from QBD answers.

    This replaces the old room-list based approach with the
    relationship-based layout system.

    Args:
        answers: QBD answer dict

    Returns:
        List of execution steps for Revit
    """
    # Generate the layout
    result = generate_floor_plan_from_qbd(answers)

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

    # Generate layout with larger grid for speed
    result = generate_floor_plan_from_qbd(test_answers, grid_size=4.0, max_nodes=10000)

    if result["success"]:
        print(f"\n[OK] Layout generated!")
        print(f"   Dimensions: {result['width']}x{result['depth']} = {result['sqft']} sqft")
        print(f"   Complete: {result['is_complete']}")
        print(f"   Score: {result['score']:.1f}")

        print(f"\n   Summary:")
        for k, v in result["summary"].items():
            print(f"      {k}: {v}")

        print(f"\n   Rooms placed:")
        for room_id, room_data in result["rooms"].items():
            print(f"      {room_id}: {room_data['area']:.0f} sqft")

        print(f"\n   Walls (first 5):")
        for wall in result["walls_batch"][:5]:
            print(f"      {wall['category']}: ({wall['start'][0]:.0f},{wall['start'][1]:.0f}) -> ({wall['end'][0]:.0f},{wall['end'][1]:.0f})")

        if result["unplaced_rooms"]:
            print(f"\n   Unplaced rooms: {result['unplaced_rooms']}")

    else:
        print(f"\n[ERROR] {result.get('error', 'Unknown error')}")

    # Test execution plan generation
    print("\n" + "=" * 60)
    print("EXECUTION PLAN TEST")
    print("=" * 60)

    plan = generate_qbd_plan(test_answers)
    for step in plan:
        print(f"\n   Step {step['step']}: {step['tool']}")
        print(f"      {step['description']}")
