"""
Revit MCP Templates
===================
Pre-built execution templates for common Revit operations.
"""

import re
from typing import Dict, List, Any, Optional


# =============================================================================
# TEMPLATE DETECTION
# =============================================================================

def detect_template(user_query: str, variables: Dict = None) -> Optional[Dict]:
    """
    Detect which template matches the user query.
    Returns template dict with 'name' and 'plan', or None if no match.
    """
    query_lower = user_query.lower()

    # Try each template detector in order (most specific first)

    # Help / Tool Discovery - check first for meta queries
    template = detect_help_template(query_lower, variables)
    if template:
        return template

    # Model configuration
    template = detect_model_config_template(query_lower, variables)
    if template:
        return template

    template = detect_status_template(query_lower, variables)
    if template:
        return template

    # Construction detail templates
    template = detect_detail_template(query_lower, variables)
    if template:
        return template

    # Foundation template
    template = detect_foundation_template(query_lower, variables)
    if template:
        return template

    # Check for geometry discovery templates
    template = detect_geometry_discovery_template(query_lower, variables)
    if template:
        return template

    # Enhanced window geometry (more detailed than window discovery)
    template = detect_window_geometry_template(query_lower, variables)
    if template:
        return template

    template = detect_window_discovery_template(query_lower, variables)
    if template:
        return template

    template = detect_door_discovery_template(query_lower, variables)
    if template:
        return template

    # Check for family-from-photo BEFORE sketch-to-walls
    template = detect_family_from_photo_template(query_lower, variables)
    if template:
        return template

    # Check for sketch/image to walls (vision processing)
    template = detect_sketch_to_walls_template(query_lower, variables)
    if template:
        return template

    # Check for elevation dimensioning
    template = detect_elevation_dimension_template(query_lower, variables)
    if template:
        return template

    # Check for room layout first (handles "X bed Y bath" patterns)
    template = detect_room_layout_template(query_lower, variables)
    if template:
        return template

    template = detect_floor_plan_template(query_lower, variables)
    if template:
        return template
    template = detect_house_template(query_lower, variables)
    if template:
        return template

    template = detect_dimension_template(query_lower, variables)
    if template:
        return template

    template = detect_tagging_template(query_lower, variables)
    if template:
        return template

    template = detect_annotation_template(query_lower, variables)
    if template:
        return template

    return None


# =============================================================================
# TEMPLATE 1: HOUSE / STRUCTURE
# =============================================================================

def detect_house_template(query_lower: str, variables: Dict = None) -> Optional[Dict]:
    """Detect and build house/room template"""
    
    triggers = ["house", "building", "structure"]
    if not any(t in query_lower for t in triggers):
        return None

    # 1. Try to find explicit dimensions
    size_match = re.search(r'(\d+)\s*(?:x|by|×)\s*(\d+)', query_lower)
    
    if size_match:
        width = int(size_match.group(1))
        depth = int(size_match.group(2))
    else:
        # 🛑 FIX: Default to 20x20 if no size specified
        print("   ⚠️ No dimensions found, defaulting to 20x20")
        width = 20
        depth = 20
    
    # Extract options
    wall_height = 10  # Default feet
    height_match = re.search(r'(\d+)\s*(?:foot|feet|ft)', query_lower)
    if height_match:
        wall_height = int(height_match.group(1))
    
    stories = 1
    stories_match = re.search(r'(\d+)\s*(?:stor|floor|level)', query_lower)
    if stories_match:
        stories = int(stories_match.group(1))
    
    print(f"   🎯 House Template: {width}x{depth}, {wall_height}ft walls, {stories} story")
    
    plan = build_house_plan(width, depth, wall_height, stories)
    
    return {
        "name": f"{width}x{depth} structure with {stories} story",
        "plan": plan
    }


def build_house_plan(width: int, depth: int, wall_height: int, stories: int) -> List[Dict]:
    """Build the execution plan for a house"""
    
    plan = []
    
    # Elevations in feet (Revit internal units)
    base_elevation = 0.0
    top_elevation = float(wall_height)
    
    # Step 1: Create levels
    plan.append({
        "tool": "create_levels_batch",
        "args": {
            "levels": [
                {"name": "Ground Floor", "elevation": base_elevation},
                {"name": "Top of Wall", "elevation": top_elevation}
            ]
        }
    })
    
    # Step 2: Create walls
    plan.append({
        "tool": "create_walls_batch",
        "args": {
            "walls": [
                {"start_point": [0, 0, 0], "end_point": [width, 0, 0],
                 "height": wall_height, "level_name": "Ground Floor", "wall_type": "${default_wall_type}"},
                {"start_point": [width, 0, 0], "end_point": [width, depth, 0],
                 "height": wall_height, "level_name": "Ground Floor", "wall_type": "${default_wall_type}"},
                {"start_point": [width, depth, 0], "end_point": [0, depth, 0],
                 "height": wall_height, "level_name": "Ground Floor", "wall_type": "${default_wall_type}"},
                {"start_point": [0, depth, 0], "end_point": [0, 0, 0],
                 "height": wall_height, "level_name": "Ground Floor", "wall_type": "${default_wall_type}"}
            ]
        }
    })
    
    # Step 3: Create floor
    plan.append({
        "tool": "create_floor",
        "args": {
            "points": [[0, 0, 0], [width, 0, 0], [width, depth, 0], [0, depth, 0]],
            "level_name": "Ground Floor"
        }
    })
    
    # Step 4: Create roof
    plan.append({
        "tool": "create_roof_footprint",
        "args": {
            "points": [[0, 0, 0], [width, 0, 0], [width, depth, 0], [0, depth, 0]],
            "level_name": "Top of Wall",
            "slope_degrees": 0.0
        }
    })
    
    # Step 5: Place doors and windows
    door_height = 0.0
    window_height = 3.0
    window_spacing = width / 4
    
    plan.append({
        "tool": "place_hosted_batch",
        "args": {
            "placements": [
                # Door on south wall
                {
                    "host_id": "${wall_batch_0_wall_0}",
                    "point": [width / 2, 0, door_height],
                    "family_name": "${default_door_family}",
                    "type_name": "${default_door_type}"
                },
                # Windows on south wall
                {
                    "host_id": "${wall_batch_0_wall_0}",
                    "point": [window_spacing, 0, window_height],
                    "family_name": "${default_window_family}",
                    "type_name": "${default_window_type}"
                },
                {
                    "host_id": "${wall_batch_0_wall_0}",
                    "point": [width - window_spacing, 0, window_height],
                    "family_name": "${default_window_family}",
                    "type_name": "${default_window_type}"
                },
                # Windows on east wall
                {
                    "host_id": "${wall_batch_0_wall_1}",
                    "point": [width, depth / 4, window_height],
                    "family_name": "${default_window_family}",
                    "type_name": "${default_window_type}"
                },
                {
                    "host_id": "${wall_batch_0_wall_1}",
                    "point": [width, depth * 3 / 4, window_height],
                    "family_name": "${default_window_family}",
                    "type_name": "${default_window_type}"
                },
                # Windows on north wall
                {
                    "host_id": "${wall_batch_0_wall_2}",
                    "point": [window_spacing, depth, window_height],
                    "family_name": "${default_window_family}",
                    "type_name": "${default_window_type}"
                },
                {
                    "host_id": "${wall_batch_0_wall_2}",
                    "point": [width / 2, depth, window_height],
                    "family_name": "${default_window_family}",
                    "type_name": "${default_window_type}"
                },
                {
                    "host_id": "${wall_batch_0_wall_2}",
                    "point": [width - window_spacing, depth, window_height],
                    "family_name": "${default_window_family}",
                    "type_name": "${default_window_type}"
                },
                # Windows on west wall
                {
                    "host_id": "${wall_batch_0_wall_3}",
                    "point": [0, depth / 4, window_height],
                    "family_name": "${default_window_family}",
                    "type_name": "${default_window_type}"
                },
                {
                    "host_id": "${wall_batch_0_wall_3}",
                    "point": [0, depth * 3 / 4, window_height],
                    "family_name": "${default_window_family}",
                    "type_name": "${default_window_type}"
                }
            ]
        }
    })
    
    return plan


# =============================================================================
# FOUNDATION TEMPLATE
# =============================================================================

def detect_foundation_template(query_lower: str, variables: Dict = None) -> Optional[Dict]:
    """Detect foundation creation requests"""

    triggers = ["foundation", "footing", "weeping tile", "foundation wall"]
    if not any(t in query_lower for t in triggers):
        return None

    # Parse dimensions if specified
    size_match = re.search(r'(\d+)\s*(?:x|by|×)\s*(\d+)', query_lower)

    if size_match:
        width = int(size_match.group(1))
        depth = int(size_match.group(2))
    else:
        # Use building perimeter - will be determined from existing walls
        width = None
        depth = None

    # Parse foundation height (depth below grade)
    # Default: 5'6" to top of footing
    footing_top_elevation = -5.5  # 5'6" below grade (negative)
    # Match patterns like "8' deep", "8 feet deep", "5'6\" deep", "5 foot 6 inch deep"
    # Format: {feet}'{inches}" deep OR {feet} feet {inches} inch deep
    height_patterns = [
        r'(\d+)\s*(?:\'|feet?|ft)\s*(\d+)?\s*(?:\"|inch|in)?\s*(?:deep|depth|below)',  # 5'6" deep, 8 feet deep
        r'(\d+)\s*(?:deep|depth|below)',  # Simple "8 deep" fallback
    ]
    for pattern in height_patterns:
        height_match = re.search(pattern, query_lower)
        if height_match:
            feet = int(height_match.group(1))
            inches = int(height_match.group(2)) if height_match.lastindex >= 2 and height_match.group(2) else 0
            footing_top_elevation = -(feet + inches / 12.0)
            break

    # Parse footing width
    # Default: 24" (2 feet)
    footing_width = 2.0
    width_match = re.search(r'(\d+)\s*(?:\"|in|inch)?\s*(?:wide|width)', query_lower)
    if width_match:
        footing_width = int(width_match.group(1)) / 12.0  # Convert inches to feet

    print(f"   [Foundation] Template: Footing @ {footing_top_elevation}ft, Width: {footing_width}ft")

    plan = build_foundation_plan(width, depth, footing_top_elevation, footing_width)

    return {
        "name": f"Foundation with footing @ {footing_top_elevation}ft",
        "plan": plan
    }


def build_foundation_plan(width: Optional[int], depth: Optional[int],
                         footing_top_elevation: float, footing_width: float) -> List[Dict]:
    """
    Build execution plan for foundation system.

    Creates:
    1. Foundation walls around building perimeter
    2. Footing slab at base
    3. Weeping tile as sweep at footing height

    Args:
        width: Building width (None = use existing geometry)
        depth: Building depth (None = use existing geometry)
        footing_top_elevation: Elevation of top of footing (negative = below grade)
        footing_width: Width of footing in feet
    """

    plan = []

    # Foundation wall height (from top of footing to grade)
    foundation_height = abs(footing_top_elevation)

    # Footing thickness (typical 12" = 1 foot)
    footing_thickness = 1.0
    footing_bottom_elevation = footing_top_elevation - footing_thickness

    # Step 1: Get existing geometry if width/depth not specified
    if width is None or depth is None:
        plan.append({
            "tool": "list_walls",
            "description": "Get existing walls to find building perimeter",
            "args": {},
            "extract": "walls_data"
        })
        plan.append({
            "tool": "analyze_geometry_bounds",
            "description": "Calculate building bounds from walls",
            "args": {
                "walls": "${walls_data}"
            },
            "extract": "bounds"
        })
        width_var = "${bounds.width}"
        depth_var = "${bounds.depth}"
        origin_x = "${bounds.min_x}"
        origin_y = "${bounds.min_y}"
    else:
        width_var = width
        depth_var = depth
        origin_x = 0
        origin_y = 0

    # Step 2: Create foundation levels
    plan.append({
        "tool": "create_levels_batch",
        "args": {
            "levels": [
                {"name": "Foundation Bottom", "elevation": footing_bottom_elevation},
                {"name": "Top of Footing", "elevation": footing_top_elevation},
                {"name": "Grade", "elevation": 0.0}
            ]
        }
    })

    # Step 3: Create foundation walls around perimeter
    # Foundation walls go from top of footing to grade
    plan.append({
        "tool": "create_walls_batch",
        "args": {
            "walls": [
                # South wall
                {
                    "start_point": [origin_x, origin_y, footing_top_elevation],
                    "end_point": [f"${{{width_var}}}+{origin_x}", origin_y, footing_top_elevation],
                    "height": foundation_height,
                    "level_name": "Top of Footing",
                    "wall_type": "Foundation - 12\" Concrete"
                },
                # East wall
                {
                    "start_point": [f"${{{width_var}}}+{origin_x}", origin_y, footing_top_elevation],
                    "end_point": [f"${{{width_var}}}+{origin_x}", f"${{{depth_var}}}+{origin_y}", footing_top_elevation],
                    "height": foundation_height,
                    "level_name": "Top of Footing",
                    "wall_type": "Foundation - 12\" Concrete"
                },
                # North wall
                {
                    "start_point": [f"${{{width_var}}}+{origin_x}", f"${{{depth_var}}}+{origin_y}", footing_top_elevation],
                    "end_point": [origin_x, f"${{{depth_var}}}+{origin_y}", footing_top_elevation],
                    "height": foundation_height,
                    "level_name": "Top of Footing",
                    "wall_type": "Foundation - 12\" Concrete"
                },
                # West wall
                {
                    "start_point": [origin_x, f"${{{depth_var}}}+{origin_y}", footing_top_elevation],
                    "end_point": [origin_x, origin_y, footing_top_elevation],
                    "height": foundation_height,
                    "level_name": "Top of Footing",
                    "wall_type": "Foundation - 12\" Concrete"
                }
            ]
        }
    })

    # Step 4: Create footing slab
    # Footing extends beyond foundation walls by footing_width on all sides
    footing_offset = footing_width / 2.0
    plan.append({
        "tool": "create_floor",
        "args": {
            "points": [
                [f"{origin_x}-{footing_offset}", f"{origin_y}-{footing_offset}", footing_top_elevation],
                [f"${{{width_var}}}+{origin_x}+{footing_offset}", f"{origin_y}-{footing_offset}", footing_top_elevation],
                [f"${{{width_var}}}+{origin_x}+{footing_offset}", f"${{{depth_var}}}+{origin_y}+{footing_offset}", footing_top_elevation],
                [f"{origin_x}-{footing_offset}", f"${{{depth_var}}}+{origin_y}+{footing_offset}", footing_top_elevation]
            ],
            "level_name": "Top of Footing",
            "floor_type": "Concrete Footing"
        }
    })

    # Step 5: Create weeping tile as generic sweep at footing height
    # Weeping tile runs around perimeter at footing level
    # Using model lines to represent weeping tile (4" diameter typical)
    weeping_tile_offset = 0.33  # 4" = 0.33 feet outside of footing
    plan.append({
        "tool": "create_model_lines_batch",
        "args": {
            "lines": [
                # South side
                {
                    "start": [f"{origin_x}-{footing_offset}-{weeping_tile_offset}",
                             f"{origin_y}-{footing_offset}-{weeping_tile_offset}",
                             footing_top_elevation],
                    "end": [f"${{{width_var}}}+{origin_x}+{footing_offset}+{weeping_tile_offset}",
                           f"{origin_y}-{footing_offset}-{weeping_tile_offset}",
                           footing_top_elevation],
                    "line_style": "Weeping Tile"
                },
                # East side
                {
                    "start": [f"${{{width_var}}}+{origin_x}+{footing_offset}+{weeping_tile_offset}",
                             f"{origin_y}-{footing_offset}-{weeping_tile_offset}",
                             footing_top_elevation],
                    "end": [f"${{{width_var}}}+{origin_x}+{footing_offset}+{weeping_tile_offset}",
                           f"${{{depth_var}}}+{origin_y}+{footing_offset}+{weeping_tile_offset}",
                           footing_top_elevation],
                    "line_style": "Weeping Tile"
                },
                # North side
                {
                    "start": [f"${{{width_var}}}+{origin_x}+{footing_offset}+{weeping_tile_offset}",
                             f"${{{depth_var}}}+{origin_y}+{footing_offset}+{weeping_tile_offset}",
                             footing_top_elevation],
                    "end": [f"{origin_x}-{footing_offset}-{weeping_tile_offset}",
                           f"${{{depth_var}}}+{origin_y}+{footing_offset}+{weeping_tile_offset}",
                           footing_top_elevation],
                    "line_style": "Weeping Tile"
                },
                # West side
                {
                    "start": [f"{origin_x}-{footing_offset}-{weeping_tile_offset}",
                             f"${{{depth_var}}}+{origin_y}+{footing_offset}+{weeping_tile_offset}",
                             footing_top_elevation],
                    "end": [f"{origin_x}-{footing_offset}-{weeping_tile_offset}",
                           f"{origin_y}-{footing_offset}-{weeping_tile_offset}",
                           footing_top_elevation],
                    "line_style": "Weeping Tile"
                }
            ]
        }
    })

    return plan


def detect_geometry_discovery_template(query_lower: str, variables: Dict = None) -> Optional[Dict]:
    """Detect requests to discover/analyze existing geometry - useful for LLMs to understand the model"""

    triggers = ["analyze geometry", "discover geometry", "find geometry",
                "what geometry", "existing geometry", "model bounds",
                "footprint size", "building footprint", "existing walls"]

    if not any(t in query_lower for t in triggers):
        return None

    print(f"   🎯 Geometry Discovery Template")

    plan = [
        {
            "step": 1,
            "tool": "list_walls",
            "description": "Get all walls in the model",
            "args": {},
            "extract": "walls_data"
        },
        {
            "step": 2,
            "tool": "analyze_geometry_bounds",
            "description": "Calculate bounding box from walls",
            "args": {
                "walls": "${walls_data}"
            },
            "extract": "bounds"
        }
    ]

    return {
        "name": "Geometry Discovery",
        "plan": plan
    }


def detect_window_discovery_template(query_lower: str, variables: Dict = None) -> Optional[Dict]:
    """Detect requests to find windows for dimensioning - groups wall + window data"""

    triggers = ["find windows", "window locations", "list windows",
                "discover windows", "window positions", "windows for dimension",
                "dimension windows", "window discovery"]

    if not any(t in query_lower for t in triggers):
        return None

    print(f"   🎯 Window Discovery Template")

    plan = [
        {
            "step": 1,
            "tool": "list_walls",
            "description": "Get all walls to identify hosts",
            "args": {},
            "extract": "walls_data"
        },
        {
            "step": 2,
            "tool": "list_window_ids",
            "description": "Get all window IDs and locations",
            "args": {},
            "extract": "window_data"
        },
        {
            "step": 3,
            "tool": "analyze_geometry_bounds",
            "description": "Calculate building bounds for reference",
            "args": {
                "walls": "${walls_data}"
            },
            "extract": "bounds"
        }
    ]

    return {
        "name": "Window Discovery",
        "plan": plan
    }


def detect_door_discovery_template(query_lower: str, variables: Dict = None) -> Optional[Dict]:
    """Detect requests to find doors for dimensioning"""

    triggers = ["find doors", "door locations", "list doors",
                "discover doors", "door positions", "doors for dimension",
                "dimension doors", "door discovery"]

    if not any(t in query_lower for t in triggers):
        return None

    print(f"   🎯 Door Discovery Template")

    plan = [
        {
            "step": 1,
            "tool": "list_walls",
            "description": "Get all walls to identify hosts",
            "args": {},
            "extract": "walls_data"
        },
        {
            "step": 2,
            "tool": "list_door_ids",
            "description": "Get all door IDs and locations",
            "args": {},
            "extract": "door_data"
        },
        {
            "step": 3,
            "tool": "analyze_geometry_bounds",
            "description": "Calculate building bounds for reference",
            "args": {
                "walls": "${walls_data}"
            },
            "extract": "bounds"
        }
    ]

    return {
        "name": "Door Discovery",
        "plan": plan
    }


def detect_partition_within_existing_template(query_lower: str, variables: Dict = None) -> Optional[Dict]:
    """Detect requests to create partitions within existing geometry"""

    # Triggers: "partition existing", "within existing walls", "inside current", "subdivide"
    triggers = ["within existing", "inside existing", "partition existing",
                "subdivide", "within current", "inside current", "within the"]

    if not any(t in query_lower for t in triggers):
        return None

    # Must have bed/bath to know what rooms to create
    bed_match = re.search(r'(\d+)\s*(?:bed|bedroom|br)', query_lower)
    bath_match = re.search(r'(\d+)\s*(?:bath|bathroom|ba)', query_lower)

    if not bed_match and not bath_match:
        return None

    bedrooms = int(bed_match.group(1)) if bed_match else 1
    bathrooms = int(bath_match.group(1)) if bath_match else 1

    print(f"   🎯 Partition Within Existing: {bedrooms} bed, {bathrooms} bath")

    plan = [
        {
            "step": 1,
            "tool": "list_walls",
            "description": "Get existing walls to find bounding geometry",
            "args": {},
            "extract": "walls_data"
        },
        {
            "step": 2,
            "tool": "analyze_geometry_bounds",
            "description": "Calculate bounding box from walls",
            "args": {
                "walls": "${walls_data}"
            },
            "extract": "bounds"
        },
        {
            "step": 3,
            "tool": "generate_floor_plan_walls",
            "description": "Generate interior partitions within bounds",
            "args": {
                "width": "${bounds.width}",
                "depth": "${bounds.depth}",
                "rooms": [
                    {"type": "bedroom", "count": bedrooms},
                    {"type": "bathroom", "count": bathrooms}
                ],
                "level_name": "${base_level_name}",
                "wall_height": 10.0,
                "interior_wall_type": "${default_interior_wall_type}",
                "wet_wall_type": "${default_wet_wall_type}",
                "interior_only": True,
                "origin_x": "${bounds.min_x}",
                "origin_y": "${bounds.min_y}"
            }
        }
    ]

    return {
        "name": f"Partition existing geometry: {bedrooms} bed {bathrooms} bath",
        "plan": plan
    }


def detect_room_layout_template(query_lower: str, variables: Dict = None) -> Optional[Dict]:
    """Detect room layout commands - supports both detailed and simple 'X bed Y bath' format"""

    print(f"   🔍 Room layout detection checking: '{query_lower[:50]}...'")

    # First check for "within existing" pattern
    existing_template = detect_partition_within_existing_template(query_lower, variables)
    if existing_template:
        return existing_template

    # Parse dimensions first
    size_match = re.search(r'(\d+)\s*(?:x|by|×)\s*(\d+)', query_lower)
    if size_match:
        width = int(size_match.group(1))
        depth = int(size_match.group(2))
        print(f"   📐 Found dimensions: {width}x{depth}")
    else:
        width, depth = 40, 30
        print(f"   📐 Using default dimensions: {width}x{depth}")

    # Check for interior-only mode
    interior_only_triggers = ["interior only", "partition only", "partitions only",
                              "within existing", "inside existing", "interior partitions",
                              "partitions with"]
    interior_only = any(t in query_lower for t in interior_only_triggers)

    rooms = []

    # Method 1: Detailed room list "room layout: entry (40 sqft), ..."
    if "room layout:" in query_lower or "with rooms:" in query_lower:
        print(f"   📋 Trying detailed room parsing...")
        rooms = parse_detailed_rooms(query_lower)
        print(f"   📋 Detailed parsing found {len(rooms)} rooms")

    # Method 2: Simple "X bed Y bath" format
    if not rooms:
        print(f"   📋 Trying smart room generation...")
        rooms = generate_smart_rooms(query_lower, width, depth)
        print(f"   📋 Smart generation found {len(rooms)} rooms")

    if not rooms:
        print(f"   ❌ No rooms detected - template not matched")
        return None

    wall_height = 10.0

    mode_str = "INTERIOR ONLY" if interior_only else "Full"
    print(f"   🎯 Room Layout Template: {width}x{depth}, {len(rooms)} rooms [{mode_str}]")
    for r in rooms:
        print(f"      - {r.get('name', r['type'])}: {r['min_area']} sqft")

    if interior_only:
        plan = build_interior_only_plan(width, depth, rooms, wall_height)
    else:
        plan = build_floor_plan_plan(width, depth, rooms, wall_height)

    return {
        "name": f"{width}x{depth} {'interior partitions' if interior_only else 'room layout'} with {len(rooms)} rooms",
        "plan": plan
    }


def _parse_room_count(query: str, pattern: str) -> int:
    """Parse room count with typo tolerance and word-to-number conversion.

    Handles:
    - Digits: "1 bedroom", "2 bath"
    - Words: "one bedroom", "two bathrooms"
    - Common typos: "i bedroom" (i→1), "l bedroom" (l→1)
    """
    # Word to number mapping
    word_to_num = {
        'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5,
        'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10,
        'a': 1, 'an': 1, 'single': 1,
        # Common typos
        'i': 1, 'l': 1, 'ii': 2, 'll': 2,
    }

    # Try digit match first
    digit_match = re.search(rf'(\d+)\s*{pattern}', query)
    if digit_match:
        return int(digit_match.group(1))

    # Try word match
    word_pattern = rf'(\w+)\s+{pattern}'
    word_match = re.search(word_pattern, query)
    if word_match:
        word = word_match.group(1).lower()
        if word in word_to_num:
            return word_to_num[word]

    # Check if pattern exists without number (assume 1)
    if re.search(pattern, query):
        # "bedroom" alone means 1
        return 1

    return 0


def generate_smart_rooms(query_lower: str, width: float, depth: float) -> List[Dict]:
    """Generate room list from simple 'X bed Y bath' style input with smart defaults"""

    # Parse bedroom count with typo tolerance
    bedrooms = _parse_room_count(query_lower, r'(?:bed|bedroom|br)s?')

    # Parse bathroom count with typo tolerance
    bathrooms = _parse_room_count(query_lower, r'(?:bath|bathroom|ba)s?')

    # Report what was parsed
    print(f"   📊 Parsed: {bedrooms} bedroom(s), {bathrooms} bathroom(s)")

    # Must have at least bedrooms or bathrooms mentioned to use this
    if bedrooms == 0 and bathrooms == 0:
        print(f"   ⚠️ No bedroom/bathroom count detected in query")
        return []

    # Calculate total area and allocate rooms proportionally
    total_area = width * depth
    rooms = []

    # === ALWAYS PRESENT: Core rooms ===
    # Entry: ~5% of area, min 30 sqft
    entry_area = max(30, int(total_area * 0.05))
    rooms.append({"type": "entry", "min_area": entry_area})

    # Living: ~20% of area
    living_area = max(120, int(total_area * 0.20))
    rooms.append({"type": "living", "min_area": living_area})

    # Kitchen: ~10% of area
    kitchen_area = max(60, int(total_area * 0.10))
    rooms.append({"type": "kitchen", "min_area": kitchen_area})

    # Dining: ~8% of area (skip for very small units)
    if total_area > 600:
        dining_area = max(50, int(total_area * 0.08))
        rooms.append({"type": "dining", "min_area": dining_area})

    # Hallway: ~5% of area (skip for studios)
    if bedrooms > 0:
        hallway_area = max(30, int(total_area * 0.05))
        rooms.append({"type": "hallway", "min_area": hallway_area})

    # === BEDROOMS ===
    if bedrooms > 0:
        # Primary bedroom: ~15% of area
        primary_area = max(100, int(total_area * 0.15))
        rooms.append({"type": "primary_bedroom", "min_area": primary_area})

        # Additional bedrooms: ~10% each
        for i in range(bedrooms - 1):
            bed_area = max(80, int(total_area * 0.10))
            rooms.append({"type": "bedroom", "min_area": bed_area, "name": f"Bedroom {i+2}"})

    # === BATHROOMS ===
    if bathrooms > 0:
        # Primary bath (if has bedroom): ~5% of area
        if bedrooms > 0:
            bath_area = max(40, int(total_area * 0.05))
            rooms.append({"type": "primary_bath", "min_area": bath_area})
            bathrooms -= 1

        # Additional bathrooms
        for i in range(bathrooms):
            bath_area = max(35, int(total_area * 0.04))
            name = f"Bathroom {i+2}" if bedrooms > 0 else "Bathroom"
            rooms.append({"type": "bathroom", "min_area": bath_area, "name": name})

    # === UTILITY ROOMS ===
    # For small units (<800 sqft): combine laundry with mechanical
    # For larger units: separate laundry
    if total_area < 800:
        # Combined mechanical/laundry
        mech_area = max(25, int(total_area * 0.04))
        rooms.append({"type": "mechanical", "min_area": mech_area, "name": "Utility"})
    else:
        # Separate laundry and mechanical
        laundry_area = max(25, int(total_area * 0.03))
        rooms.append({"type": "laundry", "min_area": laundry_area})
        mech_area = max(20, int(total_area * 0.02))
        rooms.append({"type": "mechanical", "min_area": mech_area})

    # Closets: one per bedroom
    for i in range(bedrooms):
        closet_area = max(15, int(total_area * 0.02))
        rooms.append({"type": "closet", "min_area": closet_area})

    return rooms


def build_interior_only_plan(width: int, depth: int, rooms: List[Dict], wall_height: float) -> List[Dict]:
    """Build execution plan for interior partitions only (within existing geometry)"""
    return [
        {
            "tool": "generate_floor_plan_walls",
            "args": {
                "width": width,
                "depth": depth,
                "rooms": rooms,
                "level_name": "${base_level_name}",
                "wall_height": wall_height,
                "exterior_wall_type": "${default_exterior_wall_type}",
                "interior_wall_type": "${default_interior_wall_type}",
                "wet_wall_type": "${default_wet_wall_type}",
                "interior_only": True,
                "origin_x": 0.0,
                "origin_y": 0.0
            }
        }
        # No levels, floor, or roof creation - just interior partitions
    ]


def parse_detailed_rooms(query_lower: str) -> List[Dict]:
    """Parse detailed room specifications like 'Entry (50 sqft), Living Room (200 sqft)'"""
    rooms = []

    # Find the room list portion after "room layout:" or "with rooms:"
    room_section = ""
    for marker in ["room layout:", "with rooms:"]:
        if marker in query_lower:
            room_section = query_lower.split(marker, 1)[1]
            break

    if not room_section:
        return rooms

    # Room type mapping (case-insensitive) - includes underscore variants
    type_mapping = {
        'entry': 'entry',
        'living room': 'living', 'living': 'living',
        'dining room': 'dining', 'dining': 'dining',
        'kitchen': 'kitchen',
        'primary bedroom': 'primary_bedroom', 'primary_bedroom': 'primary_bedroom',
        'master bedroom': 'primary_bedroom',
        'bedroom': 'bedroom',
        'bathroom': 'bathroom', 'bath': 'bathroom',
        'primary bath': 'primary_bath', 'primary_bath': 'primary_bath',
        'master bath': 'primary_bath',
        'hallway': 'hallway', 'hall': 'hallway',
        'closet': 'closet',
        'laundry': 'laundry',
        'office': 'office', 'study': 'office',
        'mechanical': 'mechanical', 'utility': 'mechanical',
        'garage': 'garage'
    }

    # Parse each room entry - allow letters, spaces, underscores, and trailing numbers
    # e.g., "entry (40 sqft)", "primary_bedroom (140 sqft)", "Bedroom 2 (100 sqft)"
    pattern = r'([a-z_\s]+\d*)\s*\((\d+)\s*(?:sqft|sq\s*ft|sf)?\)'
    matches = re.findall(pattern, room_section)

    for name_raw, area_str in matches:
        name = name_raw.strip()
        area = int(area_str)

        # Normalize underscores to spaces for lookup, but keep original for type match
        name_normalized = name.replace('_', ' ')
        name_base = re.sub(r'\s*\d+$', '', name_normalized)  # Remove trailing number

        # Find the room type
        room_type = None
        for key, value in type_mapping.items():
            if name_base == key or name == key or name_normalized == key:
                room_type = value
                break

        if room_type:
            room = {"type": room_type, "min_area": area}
            # Add custom name if it's numbered (e.g., "Bedroom 2")
            if re.search(r'\d+$', name):
                room["name"] = name.replace('_', ' ').title()
            rooms.append(room)

    return rooms


def detect_floor_plan_template(query_lower: str, variables: Dict = None) -> Optional[Dict]:
    """Detect and build floor plan template with room layouts"""

    # First check for detailed room layout from UI
    detailed = detect_room_layout_template(query_lower, variables)
    if detailed:
        return detailed

    if "floor plan" not in query_lower:
        return None

    # Must mention rooms to differentiate from view creation
    room_keywords = ["room", "bedroom", "bathroom", "kitchen", "living", "dining",
                     "entry", "laundry", "office", "garage", "mechanical"]
    if not any(r in query_lower for r in room_keywords):
        return None

    # Parse dimensions
    size_match = re.search(r'(\d+)\s*(?:x|by|×)\s*(\d+)', query_lower)
    if size_match:
        width = int(size_match.group(1))
        depth = int(size_match.group(2))
    else:
        width, depth = 40, 30

    rooms = parse_rooms_from_query(query_lower)
    wall_height = 10.0

    print(f"   🎯 Floor Plan Template: {width}x{depth}, {len(rooms)} rooms")

    plan = build_floor_plan_plan(width, depth, rooms, wall_height)

    return {
        "name": f"{width}x{depth} floor plan with {len(rooms)} rooms",
        "plan": plan
    }


def parse_rooms_from_query(query_lower: str) -> List[Dict]:
    """Parse room specifications from natural language"""
    rooms = []
    
    bed_match = re.search(r'(\d+)\s*(?:bed(?:room)?s?)', query_lower)
    bath_match = re.search(r'(\d+)\s*(?:bath(?:room)?s?)', query_lower)
    
    num_beds = int(bed_match.group(1)) if bed_match else 0
    num_baths = int(bath_match.group(1)) if bath_match else 0
    
    rooms.append({"type": "entry", "min_area": 50})
    
    if "living" in query_lower or num_beds > 0:
        rooms.append({"type": "living", "min_area": 200})
    
    if "kitchen" in query_lower or num_beds > 0:
        rooms.append({"type": "kitchen", "min_area": 120})
    
    if "dining" in query_lower:
        rooms.append({"type": "dining", "min_area": 100})
    
    if num_beds > 0:
        rooms.append({"type": "primary_bedroom", "min_area": 180})
        for i in range(1, num_beds):
            rooms.append({"type": "bedroom", "min_area": 120, "name": f"Bedroom {i+1}"})
    elif "bedroom" in query_lower:
        rooms.append({"type": "primary_bedroom", "min_area": 180})
    
    if num_baths > 0:
        for _ in range(num_baths):
            rooms.append({"type": "bathroom", "min_area": 50})
    elif "bath" in query_lower:
        rooms.append({"type": "bathroom", "min_area": 50})
    
    if "laundry" in query_lower:
        rooms.append({"type": "laundry", "min_area": 40})
    if "mechanical" in query_lower:
        rooms.append({"type": "mechanical", "min_area": 35})
    
    return rooms


def build_floor_plan_plan(width: int, depth: int, rooms: List[Dict], wall_height: float) -> List[Dict]:
    """Build execution plan for floor plan with rooms"""
    return [
        {
            "tool": "create_levels_batch",
            "args": {
                "levels": [
                    {"name": "Level 1", "elevation": 0.0},
                    {"name": "Top of Wall", "elevation": wall_height}
                ]
            }
        },
        {
            "tool": "generate_floor_plan_walls",
            "args": {
                "width": width,
                "depth": depth,
                "rooms": rooms,
                "level_name": "Level 1",
                "wall_height": wall_height,
                "exterior_wall_type": "${default_exterior_wall_type}",
                "interior_wall_type": "${default_interior_wall_type}",
                "wet_wall_type": "${default_wet_wall_type}"
            }
        },
        {
            "tool": "create_floor",
            "args": {
                "points": [[0, 0, 0], [width, 0, 0], [width, depth, 0], [0, depth, 0]],
                "level_name": "Level 1"
            }
        },
        {
            "tool": "create_roof_footprint",
            "args": {
                "points": [[0, 0, 0], [width, 0, 0], [width, depth, 0], [0, depth, 0]],
                "level_name": "Top of Wall",
                "slope_degrees": 0.0
            }
        }
    ]
def detect_tagging_template(query_lower: str, variables: Dict = None) -> Optional[Dict]:
    """
    Detects requests like "Tag everything on Level 0" or "Annotate Ground Floor".
    Now checks for existing tags to avoid duplicates.
    """
    triggers = ["tag", "annotate", "label"]
    if not any(t in query_lower for t in triggers):
        return None

    # Don't trigger on "dimension" - that's a different template
    if "dimension" in query_lower and "tag" not in query_lower:
        return None

    # 1. Extract Level Name (Defaults to 'Level 0' if not found)
    level_name = "Level 0"
    # Simple regex to catch "Level 1", "Ground Floor", etc.
    match = re.search(r'(?:on|for)\s+(?:level\s+)?["\']?([^"\']+)', query_lower)
    if match:
        level_name = match.group(1).strip().title()

    # 2. Check for specific element types to tag
    tag_walls = "wall" in query_lower or "all" in query_lower or not any(x in query_lower for x in ["door", "window", "room"])
    tag_doors = "door" in query_lower or "all" in query_lower
    tag_windows = "window" in query_lower or "all" in query_lower
    tag_rooms = "room" in query_lower or "all" in query_lower

    # 3. Check for "force" or "retag" to skip existing check
    force_retag = any(x in query_lower for x in ["force", "retag", "again", "redo"])

    print(f"   🎯 Template Detected: Auto-Tagging for {level_name}")
    print(f"      Walls: {tag_walls}, Doors: {tag_doors}, Windows: {tag_windows}, Rooms: {tag_rooms}")
    print(f"      Skip existing tags: {not force_retag}")

    plan = [
        # STEP 1: Find the Floor Plan View
        {
            "step": 1,
            "tool": "list_views",
            "description": f"Find floor plan view for {level_name}",
            "args": {
                "level_name": level_name,
                "view_type": "FloorPlan"
            },
            "extract": "views"
        },
        # STEP 2: Get existing tags in this view (to avoid duplicates)
        {
            "step": 2,
            "tool": "list_elements",
            "description": "Get existing tags to check for duplicates",
            "args": {
                "category_name": "Tags",
                "view_id": "${view_0_id}"
            },
            "extract": "existing_tags"
        },
    ]

    step_num = 3

    # STEP 3+: Get element IDs for each category
    if tag_walls:
        plan.append({
            "step": step_num,
            "tool": "list_wall_ids",
            "description": "Get wall IDs to tag",
            "args": {"level_name": level_name},
            "extract": "wall_ids"
        })
        step_num += 1

    if tag_doors:
        plan.append({
            "step": step_num,
            "tool": "list_door_ids",
            "description": "Get door IDs to tag",
            "args": {"level_name": level_name},
            "extract": "door_ids"
        })
        step_num += 1

    if tag_windows:
        plan.append({
            "step": step_num,
            "tool": "list_window_ids",
            "description": "Get window IDs to tag",
            "args": {"level_name": level_name},
            "extract": "window_ids"
        })
        step_num += 1

    if tag_rooms:
        plan.append({
            "step": step_num,
            "tool": "list_elements",
            "description": "Get room IDs to tag",
            "args": {
                "category_name": "Rooms",
                "level_name": level_name
            },
            "extract": "room_ids"
        })
        step_num += 1

    # STEP N: Execute batch tagging with skip_existing flag
    if tag_walls:
        plan.append({
            "step": step_num,
            "tool": "create_tags_batch",
            "description": "Tag walls",
            "args": {
                "view_id": "${view_0_id}",
                "element_ids": "${all_wall_ids}",
                "tag_orientation": "Horizontal",
                "skip_existing": not force_retag,
                "existing_tags": "${existing_tags}"
            }
        })
        step_num += 1

    if tag_doors:
        plan.append({
            "step": step_num,
            "tool": "create_tags_batch",
            "description": "Tag doors",
            "args": {
                "view_id": "${view_0_id}",
                "element_ids": "${all_door_ids}",
                "tag_orientation": "Horizontal",
                "skip_existing": not force_retag,
                "existing_tags": "${existing_tags}"
            }
        })
        step_num += 1

    if tag_windows:
        plan.append({
            "step": step_num,
            "tool": "create_tags_batch",
            "description": "Tag windows",
            "args": {
                "view_id": "${view_0_id}",
                "element_ids": "${all_window_ids}",
                "tag_orientation": "Horizontal",
                "skip_existing": not force_retag,
                "existing_tags": "${existing_tags}"
            }
        })
        step_num += 1

    if tag_rooms:
        plan.append({
            "step": step_num,
            "tool": "create_tags_batch",
            "description": "Tag rooms",
            "args": {
                "view_id": "${view_0_id}",
                "element_ids": "${all_room_ids}",
                "tag_orientation": "Horizontal",
                "tag_type": "Room Tag",
                "skip_existing": not force_retag,
                "existing_tags": "${existing_tags}"
            }
        })

    elements_to_tag = []
    if tag_walls: elements_to_tag.append("walls")
    if tag_doors: elements_to_tag.append("doors")
    if tag_windows: elements_to_tag.append("windows")
    if tag_rooms: elements_to_tag.append("rooms")

    return {
        "name": f"Auto-Tag {', '.join(elements_to_tag)} on {level_name}",
        "plan": plan,
        "skip_existing": not force_retag
    }

# =============================================================================
# TEMPLATE 2: ANNOTATION / FLOOR PLAN DOCUMENTATION
# =============================================================================

def detect_annotation_template(query_lower: str, variables: Dict = None) -> Optional[Dict]:
    """Detect and build annotation/documentation template"""
    
    doc_triggers = ["document", "annotate"]
    has_doc_trigger = any(t in query_lower for t in doc_triggers)
    
    if not has_doc_trigger:
        return None
    
    # Extract level name
    level_match = re.search(r'(?:for|on|of)\s+(?:level\s+)?["\']?([^"\']+)["\']?', query_lower)
    if level_match:
        level_name = level_match.group(1).strip().title()
    else:
        level_name = "Ground Floor"
    
    print(f"   🎯 Annotation Template: Floor plan for '{level_name}'")
    
    plan = build_annotation_plan(level_name)
    
    return {
        "name": f"Floor plan documentation for {level_name}",
        "plan": plan
    }


def build_annotation_plan(level_name: str) -> List[Dict]:
    """Build the execution plan for floor plan documentation"""
    
    plan = []
    
    # Step 1: Create floor plan view
    plan.append({
        "tool": "create_floor_plan",
        "args": {
            "level_name": level_name,
            "view_name": f"{level_name} - Annotated"
        }
    })
    
    # Step 2: Create a sheet
    plan.append({
        "tool": "create_sheet",
        "args": {
            "name": f"{level_name} Floor Plan",
            "number": "A101"
        }
    })
    
    # Step 3: Place view on sheet
    plan.append({
        "tool": "place_view_on_sheet",
        "args": {
            "sheet_id": "${last_create_sheet_id}",
            "view_id": "${last_create_floor_plan_id}",
            "point": [1.0, 1.0, 0]
        }
    })
    
    return plan


# =============================================================================
# TEMPLATE 3: DIMENSIONS
# =============================================================================

def detect_dimension_template(query_lower: str, variables: Dict = None) -> Optional[Dict]:
    """Detect and build dimension template with proper architectural dimensioning"""
    
    dim_triggers = ["dimension", "dim", "measure"]
    if not any(t in query_lower for t in dim_triggers):
        return None
    
    # Extract level name or default to lowest
    level_name = None  # Will use ${base_level_name} from discovery
    level_match = re.search(r'(?:level|on)\s+(\d+)', query_lower, re.IGNORECASE)
    if level_match:
        level_name = f"Level {level_match.group(1)}"
    
    # Check if user wants to force/overwrite existing dimensions
    force_overwrite = "overwrite" in query_lower or "replace" in query_lower or "redo" in query_lower
    
    print(f"   🎯 Dimension Template: Architectural dimensioning on {level_name or '${base_level_name}'}")
    
    offset_1 = 3.0   # Closest to building - openings
    offset_2 = 6.0   # Middle - wall centers
    offset_3 = 9.0   # Furthest - overall
    
    return {
        "name": f"Architectural dimensions for {level_name or 'base level'}",
        "plan": [
            # Step 1: Get wall IDs on the level
            {
                "tool": "list_wall_ids",
                "args": {"level_name": level_name or "${base_level_name}"}
            },
            # Step 2: Get door IDs on the level
            {
                "tool": "list_door_ids",
                "args": {"level_name": level_name or "${base_level_name}"}
            },
            # Step 3: Get window IDs on the level
            {
                "tool": "list_window_ids",
                "args": {"level_name": level_name or "${base_level_name}"}
            },
            # Step 4: Query existing floor plan views for this level
            {
                "tool": "list_views",
                "args": {
                    "view_type": "FloorPlan",
                    "level_name": level_name or "${base_level_name}"
                }
            },
            # Step 5: Check for existing dimensions in the view
            {
                "tool": "list_dimensions",
                "args": {
                    "view_id": "${view_0_id}"
                }
            },
            # Step 6: Delete existing dimensions if any found (conditional)
            {
                "tool": "delete_dimensions",
                "args": {
                    "dimension_ids": "${existing_dimension_ids}",
                    "force": force_overwrite
                }
            },
            
            # HORIZONTAL DIMENSIONS (Below building, along X-axis)
            # Step 7: West wall detail (wall + openings)
            {
                "tool": "create_dimension",
                "args": {
                    "element_ids": "${horiz_west_detail}",
                    "start_point": [-10, -offset_1, 0],
                    "end_point": [50, -offset_1, 0],
                    "view_id": "${view_0_id}"
                }
            },
            # Step 8: East wall detail (wall + openings)
            {
                "tool": "create_dimension",
                "args": {
                    "element_ids": "${horiz_east_detail}",
                    "start_point": [-10, -offset_1, 0],
                    "end_point": [50, -offset_1, 0],
                    "view_id": "${view_0_id}"
                }
            },
            # Step 9: All walls (exterior + interior)
            {
                "tool": "create_dimension",
                "args": {
                    "element_ids": "${horiz_dim_walls}",
                    "start_point": [-10, -offset_2, 0],
                    "end_point": [50, -offset_2, 0],
                    "view_id": "${view_0_id}"
                }
            },
            # Step 10: Overall (exterior only)
            {
                "tool": "create_dimension",
                "args": {
                    "element_ids": "${horiz_dim_overall}",
                    "start_point": [-10, -offset_3, 0],
                    "end_point": [50, -offset_3, 0],
                    "view_id": "${view_0_id}"
                }
            },
        
            # === VERTICAL DIMENSIONS ===
        
            # Step 11: South wall detail (wall + openings)
            {
                "tool": "create_dimension",
                "args": {
                    "element_ids": "${vert_south_detail}",
                    "start_point": [-offset_1, -10, 0],
                    "end_point": [-offset_1, 50, 0],
                    "view_id": "${view_0_id}"
                }
            },
            # Step 12: North wall detail (wall + openings)
            {
                "tool": "create_dimension",
                "args": {
                    "element_ids": "${vert_north_detail}",
                    "start_point": [-offset_1, -10, 0],
                    "end_point": [-offset_1, 50, 0],
                    "view_id": "${view_0_id}"
                }
            },
            # Step 13: All walls (exterior + interior)
            {
                "tool": "create_dimension",
                "args": {
                    "element_ids": "${vert_dim_walls}",
                    "start_point": [-offset_2, -10, 0],
                    "end_point": [-offset_2, 50, 0],
                    "view_id": "${view_0_id}"
                }
            },
            # Step 14: Overall (exterior only)
            {
                "tool": "create_dimension",
                "args": {
                    "element_ids": "${vert_dim_overall}",
                    "start_point": [-offset_3, -10, 0],
                    "end_point": [-offset_3, 50, 0],
                    "view_id": "${view_0_id}"
                }
            },
            {
                "tool": "regenerate_view",
                "args": {
                    "view_id": "${view_0_id}"
                }
            }
        ]
    }
def detect_status_template(query_lower: str, variables: Dict = None) -> Optional[Dict]:
    """Detect status/info queries"""

    status_triggers = ["status", "info", "model info", "revit status", "connection", "health", "check"]

    if any(t in query_lower for t in status_triggers):
        print(f"   🎯 Status Template: Revit connection check")
        return {
            "name": "Revit Status Check",
            "plan": [
                {"tool": "get_revit_status", "args": {}}
            ]
        }

    return None


# =============================================================================
# HELP / TOOL DISCOVERY TEMPLATE
# =============================================================================

def detect_help_template(query_lower: str, variables: Dict = None) -> Optional[Dict]:
    """Detect help/capabilities queries"""

    help_triggers = ["what can you do", "list tools", "available tools", "help",
                     "capabilities", "what tools", "show tools", "list commands",
                     "available commands", "what commands"]

    if any(t in query_lower for t in help_triggers):
        print(f"   🎯 Help Template: Tool Discovery")
        return {
            "name": "Tool Discovery",
            "display_in_chat": True,
            "plan": [
                {"tool": "list_available_tools", "args": {}}
            ]
        }

    return None


# =============================================================================
# MODEL CONFIGURATION TEMPLATE
# =============================================================================

def detect_model_config_template(query_lower: str, variables: Dict = None) -> Optional[Dict]:
    """Detect model configuration queries"""

    # Show current config
    if any(t in query_lower for t in ["show models", "model config", "model configuration",
                                       "configured models", "vision models", "list models"]):
        print(f"   🎯 Model Config Template: Show Configuration")
        return {
            "name": "Show Model Configuration",
            "display_in_chat": True,
            "plan": [
                {"tool": "configure_models", "args": {"mode": "show"}}
            ]
        }

    # Test models
    if any(t in query_lower for t in ["test models", "check models", "model status",
                                       "are models online", "model health"]):
        print(f"   🎯 Model Config Template: Test Models")
        return {
            "name": "Test Model Endpoints",
            "display_in_chat": True,
            "plan": [
                {"tool": "configure_models", "args": {"mode": "test"}}
            ]
        }

    # LM Studio auto-detect
    if any(t in query_lower for t in ["detect lm studio", "lm studio", "auto detect models",
                                       "find models", "discover models", "detect models"]):
        print(f"   🎯 Model Config Template: LM Studio Auto-Detect")
        return {
            "name": "Auto-Detect LM Studio Models",
            "display_in_chat": True,
            "plan": [
                {"tool": "configure_models", "args": {"mode": "lmstudio"}}
            ]
        }

    # Scan for model servers
    if any(t in query_lower for t in ["scan for models", "scan ports", "find servers"]):
        print(f"   🎯 Model Config Template: Scan Ports")
        return {
            "name": "Scan for Model Servers",
            "display_in_chat": True,
            "plan": [
                {"tool": "configure_models", "args": {"mode": "scan"}}
            ]
        }

    # Configure models - needs input
    if any(t in query_lower for t in ["configure models", "setup models", "set models",
                                       "model setup", "configure vision"]):
        print(f"   🎯 Model Config Template: Configure Models")

        # Check if using same server pattern
        if "same server" in query_lower or "single server" in query_lower:
            return {
                "name": "Configure Models (Same Server)",
                "needs_input": True,
                "question": "Please provide the server details:",
                "inputs": [
                    {"name": "api_url", "prompt": "Server URL (e.g., http://localhost:1234)"},
                    {"name": "vision_model", "prompt": "Vision model ID (e.g., qwen-3-vl-4b)"},
                    {"name": "text_model", "prompt": "Text model ID (e.g., qwen-0.5b)"}
                ],
                "plan": []  # Will be built after input
            }

        return {
            "name": "Model Configuration",
            "needs_input": True,
            "question": "How would you like to configure the models?",
            "options": [
                "Same server for all models (easiest)",
                "Show current configuration",
                "Test model endpoints",
                "Reset to defaults"
            ],
            "plan": []
        }

    return None


# =============================================================================
# FAMILY FROM PHOTO TEMPLATE
# =============================================================================

def detect_family_from_photo_template(query_lower: str, variables: Dict = None) -> Optional[Dict]:
    """
    Detect requests to create a Revit family from an image/photo.
    Routes to the photo-to-family workflow.
    """
    has_image_keyword = any(t in query_lower for t in [
        "image", "photo", "picture", "photograph"
    ])
    has_family_keyword = any(t in query_lower for t in [
        "family", "component", "furniture", "object", "element"
    ])
    has_create_keyword = any(t in query_lower for t in [
        "create", "make", "build", "generate", "from"
    ])

    if has_image_keyword and has_family_keyword and has_create_keyword:
        # Check if we have an uploaded image
        has_image = variables and variables.get("uploaded_image")

        if not has_image:
            print(f"   [!] Family-from-photo template matched but no image uploaded")
            return None

        print(f"   [OK] Family-from-Photo Template: Creating family from image")

        return {
            "name": "Family from Photo",
            "plan": [
                {
                    "tool": "create_family_from_photo",
                    "args": {
                        "image_base64": "${uploaded_image}",
                        "family_name": "PhotoFamily",
                        "category": "Generic Models",
                        "object_hint": None
                    }
                }
            ]
        }

    return None


# =============================================================================
# SKETCH TO WALLS TEMPLATE (Vision Processing)
# =============================================================================

def detect_sketch_to_walls_template(query_lower: str, variables: Dict = None) -> Optional[Dict]:
    """
    Detect requests to create walls from a sketch/image.
    Triggers the vision processor to analyze the image.
    """
    # Exclude family-related queries - those go to family-from-photo template
    if any(t in query_lower for t in ["family", "component", "furniture", "object"]):
        return None

    # Check for sketch/image + walls keywords
    has_image_keyword = any(t in query_lower for t in [
        "sketch", "image", "drawing", "photo", "picture", "draw", "traced"
    ])
    has_wall_keyword = any(t in query_lower for t in [
        "wall", "layout", "floor plan", "floorplan", "outline", "boundary"
    ])
    has_create_keyword = any(t in query_lower for t in [
        "create", "make", "build", "generate", "from", "trace"
    ])

    if has_image_keyword and (has_wall_keyword or has_create_keyword):
        # Check if we have an uploaded image
        has_image = variables and variables.get("uploaded_image")

        if not has_image:
            print(f"   [!] Sketch template matched but no image uploaded")
            return None

        print(f"   [OK] Sketch-to-Walls Template: Processing image with vision model")

        # Extract target area if mentioned
        target_area = 500  # Default
        import re
        area_match = re.search(r'(\d+)\s*(?:sq\s*ft|sqft|square feet)', query_lower)
        if area_match:
            target_area = int(area_match.group(1))

        return {
            "name": "Sketch to Walls (Vision Processing)",
            "plan": [
                {
                    "tool": "generate_layout_from_image",
                    "args": {
                        "image_base64": "${uploaded_image}",
                        "target_area": target_area
                    }
                }
            ],
            "display_in_chat": True,
        }

    return None


# =============================================================================
# CONSTRUCTION DETAIL TEMPLATES
# =============================================================================

def detect_detail_template(query_lower: str, variables: Dict = None) -> Optional[Dict]:
    """Detect construction detail and assembly queries"""

    # List assemblies
    if any(t in query_lower for t in ["list assemblies", "available assemblies",
                                       "show assemblies", "construction assemblies",
                                       "wall assemblies", "assembly types"]):
        print(f"   🎯 Detail Template: List Assemblies")
        return {
            "name": "List Construction Assemblies",
            "plan": [{"tool": "list_construction_assemblies", "args": {}}],
            "display_in_chat": True,
        }

    # Explosion view
    if any(t in query_lower for t in ["explosion view", "explode wall", "exploded view",
                                       "show layers", "layer breakdown", "explode assembly"]):
        # Try to detect which assembly
        assembly_key = None
        if "exterior" in query_lower or "ext" in query_lower:
            assembly_key = "ext_wall_2x6"
        elif "interior" in query_lower or "int" in query_lower or "partition" in query_lower:
            assembly_key = "int_wall_2x4"
        elif "floor" in query_lower:
            assembly_key = "floor_wood"
        elif "roof" in query_lower:
            assembly_key = "roof_shingle"

        if assembly_key:
            print(f"   🎯 Detail Template: Explosion View - {assembly_key}")
            return {
                "name": f"Assembly Explosion View - {assembly_key}",
                "plan": [{
                    "tool": "create_explosion_view",
                    "args": {
                        "assembly_key": assembly_key,
                        "start_point": [0, 0, 0],
                        "end_point": [10, 0, 0],
                        "height": 10.0,
                        "separation": 0.5
                    }
                }],
                "display_in_chat": True,
            }
        else:
            print(f"   🎯 Detail Template: Explosion View - needs input")
            return {
                "name": "Assembly Explosion View",
                "needs_input": True,
                "question": "Which assembly would you like to explode?",
                "options": [
                    "Exterior Wall (2x6 frame with rain screen)",
                    "Interior Partition (2x4 frame)",
                    "Wood Floor Assembly",
                    "Shingle Roof Assembly"
                ],
                "plan": [],
            }

    # Section detail
    if any(t in query_lower for t in ["section detail", "wall section", "assembly detail",
                                       "construction detail", "detail section"]):
        assembly_key = None
        if "exterior" in query_lower or "ext" in query_lower:
            assembly_key = "ext_wall_2x6"
        elif "interior" in query_lower or "int" in query_lower:
            assembly_key = "int_wall_2x4"
        elif "floor" in query_lower:
            assembly_key = "floor_wood"
        elif "roof" in query_lower:
            assembly_key = "roof_shingle"

        if assembly_key:
            print(f"   🎯 Detail Template: Section Detail - {assembly_key}")
            return {
                "name": f"Section Detail - {assembly_key}",
                "plan": [{
                    "tool": "generate_section_detail",
                    "args": {
                        "assembly_key": assembly_key,
                        "include_dimensions": True,
                        "include_labels": True
                    }
                }],
                "display_in_chat": True,
            }
        else:
            print(f"   🎯 Detail Template: Section Detail - needs input")
            return {
                "name": "Generate Section Detail",
                "needs_input": True,
                "question": "Which assembly do you want a section detail for?",
                "options": [
                    "Exterior Wall (2x6 frame)",
                    "Interior Partition (2x4)",
                    "Wood Floor",
                    "Shingle Roof"
                ],
                "plan": [],
            }

    # Assembly info
    if "assembly info" in query_lower or ("info" in query_lower and "assembly" in query_lower):
        print(f"   🎯 Detail Template: Assembly Info")
        return {
            "name": "Assembly Information",
            "needs_input": True,
            "question": "Which assembly do you want information about?",
            "options": [
                "ext_wall_2x6 - Exterior 2x6 Frame",
                "int_wall_2x4 - Interior Partition",
                "floor_wood - Wood Floor",
                "roof_shingle - Shingle Roof"
            ],
            "plan": [],
        }

    # Create assembly wall
    if any(t in query_lower for t in ["assembly wall", "detailed wall", "layered wall",
                                       "wall with layers", "construction wall"]):
        print(f"   🎯 Detail Template: Create Assembly Wall")
        return {
            "name": "Create Assembly Wall",
            "needs_input": True,
            "question": "Which wall assembly type?",
            "options": [
                "Exterior Wall (2x6 frame with rain screen)",
                "Interior Partition (2x4 frame)"
            ],
            "plan": [],
        }

    return None


# =============================================================================
# ENHANCED WINDOW GEOMETRY TEMPLATE
# =============================================================================

def detect_window_geometry_template(query_lower: str, variables: Dict = None) -> Optional[Dict]:
    """Detect requests for detailed window geometry - more comprehensive than basic discovery"""

    # More specific triggers than basic window discovery
    triggers = ["window geometry", "window details", "detailed windows",
                "window sill", "window head", "window heights",
                "window dimensions for", "measure windows"]

    if not any(t in query_lower for t in triggers):
        return None

    print(f"   🎯 Enhanced Window Geometry Template")

    plan = [
        {
            "step": 1,
            "tool": "list_walls",
            "description": "Get all walls to identify host walls",
            "args": {},
            "extract": "walls_data"
        },
        {
            "step": 2,
            "tool": "list_window_ids",
            "description": "Get all window IDs",
            "args": {},
            "extract": "window_ids"
        },
        {
            "step": 3,
            "tool": "list_elements",
            "description": "Get detailed window data including geometry",
            "args": {
                "category_name": "Windows",
                "include_geometry": True
            },
            "extract": "window_geometry"
        },
        {
            "step": 4,
            "tool": "analyze_geometry_bounds",
            "description": "Calculate building bounds for reference",
            "args": {
                "walls": "${walls_data}"
            },
            "extract": "bounds"
        }
    ]

    return {
        "name": "Enhanced Window Geometry Discovery",
        "plan": plan,
        "display_in_chat": True
    }


# =============================================================================
# ELEVATION DIMENSIONING TEMPLATE
# =============================================================================

def detect_elevation_dimension_template(query_lower: str, variables: Dict = None) -> Optional[Dict]:
    """Detect requests for elevation/vertical dimensioning"""

    triggers = ["dimension elevation", "vertical dimensions", "elevation dims",
                "height dimensions", "dimension the elevation", "elevation dimension",
                "dim elevation", "add elevation dims"]

    if not any(t in query_lower for t in triggers):
        return None

    # Try to extract which elevation from query
    elevation = None
    for direction in ["north", "south", "east", "west"]:
        if direction in query_lower:
            elevation = direction.title()
            break

    if not elevation:
        # Return a "needs_input" response to ask user
        print(f"   🎯 Elevation Dimension Template - needs user input")
        return {
            "name": "Elevation Dimensioning",
            "needs_input": True,
            "question": "Which elevation would you like to dimension?",
            "options": ["North", "South", "East", "West", "All"],
            "plan": []  # Plan will be built after user selection
        }

    print(f"   🎯 Elevation Dimension Template: {elevation}")
    return build_elevation_dimension_plan(elevation)


def build_elevation_dimension_plan(elevation: str) -> Dict:
    """Build the execution plan for elevation dimensioning"""

    # Determine view name pattern based on elevation
    view_name_pattern = f"{elevation}" if elevation != "All" else ""

    plan = [
        {
            "step": 1,
            "tool": "list_views",
            "description": f"Find {elevation} elevation view(s)",
            "args": {
                "view_type": "Elevation"
            },
            "extract": "elevation_views"
        },
        {
            "step": 2,
            "tool": "list_levels",
            "description": "Get all levels for floor-to-floor dimensions",
            "args": {},
            "extract": "levels_data"
        },
        {
            "step": 3,
            "tool": "list_elements",
            "description": "Get windows for sill/head dimensions",
            "args": {
                "category_name": "Windows"
            },
            "extract": "window_elements"
        },
        {
            "step": 4,
            "tool": "list_elements",
            "description": "Get doors for head dimensions",
            "args": {
                "category_name": "Doors"
            },
            "extract": "door_elements"
        }
    ]

    # Add dimension creation steps
    # Floor-to-floor dimensions using levels
    plan.append({
        "step": 5,
        "tool": "create_dimensions_batch",
        "description": "Create floor-to-floor vertical dimensions",
        "args": {
            "view_id": "${elevation_view_0_id}",
            "element_ids": "${level_ids}",
            "dimension_type": "vertical",
            "offset": -3.0  # Offset left of building
        }
    })

    return {
        "name": f"Elevation Dimensioning - {elevation}",
        "plan": plan,
        "elevation": elevation
    }

def build_dimension_plan_for_house(width: float, depth: float, variables: Dict) -> List[Dict]:
    """
    Build dimension plan for a rectangular house with known geometry.
    
    Wall layout (from house template):
    - Wall 0: South (0,0) to (width,0) - horizontal
    - Wall 1: East (width,0) to (width,depth) - vertical  
    - Wall 2: North (width,depth) to (0,depth) - horizontal
    - Wall 3: West (0,depth) to (0,0) - vertical
    
    Dimension strategy:
    - South side: Detail dim (all walls) + Overall dim
    - West side: Detail dim (all walls) + Overall dim
    """
    
    plan = []
    offset = 5.0  # Offset from building in feet
    
    # Step 1: Create floor plan view
    plan.append({
        "tool": "create_floor_plan",
        "args": {
            "level_name": "Ground Floor",
            "view_name": "Ground Floor - Dimensions"
        }
    })
    
    # Step 2: Horizontal dimensions (along X axis, below south wall)
    # Detail dimension - all vertical walls (west and east)
    plan.append({
        "tool": "create_dimension",
        "args": {
            "element_ids": [
            "${wall_3_id}",
            # Spread operator equivalent - these will be flattened
            "${all_door_ids}",
            "${all_window_ids}",
            "${wall_1_id}"
        ],
        "start_point": [0, -offset, 0],
        "end_point": [100, -offset, 0],
        "view_id": "${view_0_id}"
        }
    })
    
    # Overall dimension - same walls but further offset
    plan.append({
        "tool": "create_dimension",
        "args": {
            "element_ids": ["${wall_batch_0_wall_3}", "${wall_batch_0_wall_1}"],
            "start_point": [0, -offset * 2, 0],
            "end_point": [width, -offset * 2, 0],
            "view_id": "${last_create_floor_plan_id}"
        }
    })
    
    # Step 3: Vertical dimensions (along Y axis, left of west wall)
    # Detail dimension - all horizontal walls (south and north)
    plan.append({
        "tool": "create_dimension",
        "args": {
            "element_ids": ["${wall_batch_0_wall_0}", "${wall_batch_0_wall_2}"],
            "start_point": [-offset, 0, 0],
            "end_point": [-offset, depth, 0],
            "view_id": "${last_create_floor_plan_id}"
        }
    })
    
    # Overall dimension - same walls but further offset
    plan.append({
        "tool": "create_dimension",
        "args": {
            "element_ids": ["${wall_batch_0_wall_0}", "${wall_batch_0_wall_2}"],
            "start_point": [-offset * 2, 0, 0],
            "end_point": [-offset * 2, depth, 0],
            "view_id": "${last_create_floor_plan_id}"
        }
    })
    
    return plan


# =============================================================================
# DIMENSION CALCULATION HELPERS
# =============================================================================

class DimensionCalculator:
    """
    Calculates dimension line positions for walls.
    
    Logic:
    - Group walls by orientation (horizontal vs vertical)
    - For each group, create dimension lines perpendicular to walls
    - Line 1 (Detail): Through centers of ALL walls in group
    - Line 2 (Overall): Between outermost walls only
    """
    
    def __init__(self, walls: List[Dict]):
        """
        Args:
            walls: List of wall data with 'id', 'start_point', 'end_point'
        """
        self.walls = walls
        self.horizontal_walls = []  # Walls running along X axis
        self.vertical_walls = []    # Walls running along Y axis
        self._classify_walls()
    
    def _classify_walls(self):
        """Classify walls as horizontal or vertical"""
        for wall in self.walls:
            start = wall.get('start_point', [0, 0, 0])
            end = wall.get('end_point', [0, 0, 0])
            
            dx = abs(end[0] - start[0])
            dy = abs(end[1] - start[1])
            
            # Calculate center
            center_x = (start[0] + end[0]) / 2
            center_y = (start[1] + end[1]) / 2
            
            wall_data = {
                'id': wall.get('id'),
                'start': start,
                'end': end,
                'center': [center_x, center_y, 0],
                'length': max(dx, dy)
            }
            
            if dx > dy:
                # Horizontal wall (runs along X)
                wall_data['y_pos'] = start[1]  # Y position for sorting
                self.horizontal_walls.append(wall_data)
            else:
                # Vertical wall (runs along Y)
                wall_data['x_pos'] = start[0]  # X position for sorting
                self.vertical_walls.append(wall_data)
    
    def get_horizontal_dimensions(self, offset: float = 3.0) -> List[Dict]:
        """
        Get dimension data for horizontal walls.
        Dimension line runs vertically (perpendicular to walls).
        
        Args:
            offset: Distance from outermost wall to dimension line (in feet)
        
        Returns:
            List of dimension definitions
        """
        if len(self.horizontal_walls) < 2:
            return []
        
        # Sort by Y position
        sorted_walls = sorted(self.horizontal_walls, key=lambda w: w['y_pos'])
        
        # Get X range (for dimension line length)
        all_x = []
        for wall in sorted_walls:
            all_x.extend([wall['start'][0], wall['end'][0]])
        min_x = min(all_x)
        max_x = max(all_x)
        mid_x = (min_x + max_x) / 2
        
        # Outermost Y positions
        min_y = sorted_walls[0]['y_pos']
        max_y = sorted_walls[-1]['y_pos']
        
        dimensions = []
        
        # Detail dimension: All wall centers
        # Dimension line below the bottom wall
        dim_line_y = min_y - offset
        
        detail_refs = [wall['id'] for wall in sorted_walls]
        dimensions.append({
            "type": "detail",
            "description": "All horizontal wall centers",
            "element_ids": detail_refs,
            "start_point": [mid_x, dim_line_y, 0],
            "end_point": [mid_x, max_y + offset, 0],
            "reference_points": [wall['center'] for wall in sorted_walls]
        })
        
        # Overall dimension: Outer walls only
        # Dimension line further below
        overall_line_y = min_y - (offset * 2)
        
        dimensions.append({
            "type": "overall",
            "description": "Overall depth (outer walls)",
            "element_ids": [sorted_walls[0]['id'], sorted_walls[-1]['id']],
            "start_point": [mid_x, overall_line_y, 0],
            "end_point": [mid_x, max_y + offset, 0],
            "reference_points": [sorted_walls[0]['center'], sorted_walls[-1]['center']]
        })
        
        return dimensions
    
    def get_vertical_dimensions(self, offset: float = 3.0) -> List[Dict]:
        """
        Get dimension data for vertical walls.
        Dimension line runs horizontally (perpendicular to walls).
        
        Args:
            offset: Distance from outermost wall to dimension line (in feet)
        
        Returns:
            List of dimension definitions
        """
        if len(self.vertical_walls) < 2:
            return []
        
        # Sort by X position
        sorted_walls = sorted(self.vertical_walls, key=lambda w: w['x_pos'])
        
        # Get Y range (for dimension line length)
        all_y = []
        for wall in sorted_walls:
            all_y.extend([wall['start'][1], wall['end'][1]])
        min_y = min(all_y)
        max_y = max(all_y)
        mid_y = (min_y + max_y) / 2
        
        # Outermost X positions
        min_x = sorted_walls[0]['x_pos']
        max_x = sorted_walls[-1]['x_pos']
        
        dimensions = []
        
        # Detail dimension: All wall centers
        # Dimension line to the left of the leftmost wall
        dim_line_x = min_x - offset
        
        detail_refs = [wall['id'] for wall in sorted_walls]
        dimensions.append({
            "type": "detail",
            "description": "All vertical wall centers",
            "element_ids": detail_refs,
            "start_point": [dim_line_x, mid_y, 0],
            "end_point": [max_x + offset, mid_y, 0],
            "reference_points": [wall['center'] for wall in sorted_walls]
        })
        
        # Overall dimension: Outer walls only
        # Dimension line further to the left
        overall_line_x = min_x - (offset * 2)
        
        dimensions.append({
            "type": "overall",
            "description": "Overall width (outer walls)",
            "element_ids": [sorted_walls[0]['id'], sorted_walls[-1]['id']],
            "start_point": [overall_line_x, mid_y, 0],
            "end_point": [max_x + offset, mid_y, 0],
            "reference_points": [sorted_walls[0]['center'], sorted_walls[-1]['center']]
        })
        
        return dimensions
    
    def get_all_dimensions(self, offset: float = 3.0) -> Dict[str, List[Dict]]:
        """Get all dimension data organized by direction"""
        return {
            "horizontal": self.get_horizontal_dimensions(offset),
            "vertical": self.get_vertical_dimensions(offset)
        }


def calculate_dimension_plan_from_walls(walls: List[Dict], view_id: str = None) -> List[Dict]:
    """
    Given a list of walls with geometry, calculate and return dimension tool calls.
    
    Args:
        walls: List of wall dicts with 'id', 'start_point', 'end_point'
        view_id: Optional view ID to place dimensions in
    
    Returns:
        List of tool call dicts for create_dimension
    """
    calc = DimensionCalculator(walls)
    all_dims = calc.get_all_dimensions(offset=3.0)
    
    plan = []
    
    # Create dimensions for horizontal walls (dimension line runs vertically)
    for dim in all_dims["horizontal"]:
        plan.append({
            "tool": "create_dimension",
            "args": {
                "element_ids": dim["element_ids"],
                "start_point": dim["start_point"],
                "end_point": dim["end_point"],
                "view_id": view_id
            }
        })
    
    # Create dimensions for vertical walls (dimension line runs horizontally)
    for dim in all_dims["vertical"]:
        plan.append({
            "tool": "create_dimension",
            "args": {
                "element_ids": dim["element_ids"],
                "start_point": dim["start_point"],
                "end_point": dim["end_point"],
                "view_id": view_id
            }
        })
    
    return plan


# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

def get_template_names() -> List[str]:
    """Return list of available template names for help/discovery"""
    return [
        "House/Room (e.g., 'create a 40x40 house')",
        "Floor Plan Documentation (e.g., 'create floor plan for Ground Floor')",
        "Dimensions (e.g., 'dimension the walls')",
        "Elevation Dimensions (e.g., 'dimension north elevation', 'vertical dimensions')",
        "Geometry Discovery (e.g., 'analyze existing geometry', 'find building footprint')",
        "Window Geometry (e.g., 'window geometry', 'window sill heights', 'detailed windows')",
        "Window Discovery (e.g., 'find windows', 'window locations for dimensioning')",
        "Door Discovery (e.g., 'find doors', 'door locations')",
        "Partition Existing (e.g., 'subdivide existing shell 2 bed 1 bath')",
        "Room Layout (e.g., '35x25 interior partitions 2 bed 1 bath')",
        "Help/Tools (e.g., 'what can you do', 'list tools', 'help')",
        "QBD - Question Based Design (e.g., 'help me design', 'start design', 'design wizard')",
        # Construction Detail Tools
        "List Assemblies (e.g., 'list assemblies', 'show construction assemblies')",
        "Explosion View (e.g., 'explode exterior wall', 'show layers', 'layer breakdown')",
        "Section Detail (e.g., 'wall section detail', 'construction detail')",
        "Assembly Info (e.g., 'assembly info', 'wall assembly details')",
    ]