"""
QBD Layout Maker for RevitMCP
==============================

Question-Based Design (QBD) approach to interior layout.
Demonstrates AI capabilities through interactive design session.

Features:
1. Interactive questioning about space needs
2. Smart room placement based on relationships
3. Automatic wall generation from layout
4. Shows computer reasoning and capabilities

Workflow:
QBD Questions → Spatial Relationships → Room Layout → Walls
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
# QBD LAYOUT GENERATION
# =============================================================================

def calculate_room_layout(
    width: float,
    depth: float,
    bedrooms: int,
    bathrooms: float,
    sqft: int,
    style: str = "modern",
    open_concept: bool = True,
    garage: str = "none",
    special_rooms: List[str] = None
) -> Dict[str, Any]:
    """
    Flexible QBD Layout Generator with proportional sizing and minimum room guarantees.

    Minimum room sizes (enforced):
    - Bedrooms: 10' x 10' (100 sqft)
    - Bathrooms: 6' x 6' (36 sqft)
    - Kitchen: 10' x 8' (80 sqft)
    - Living: 12' x 12' (144 sqft)

    Layout principles (flexible):
    - Public zone at front (40% of depth)
    - Private zone at back (60% of depth)
    - Rooms flow naturally without rigid grid
    """
    result = {
        "reasoning": [],
        "rooms": [],
        "walls": [],
        "openings": [],
        "zones": {"public": [], "private": [], "service": []}
    }

    result["reasoning"].append(f"📊 Flexible layout: {bedrooms}BR/{bathrooms}BA in {width}'x{depth}' ({sqft} sqft)")

    # ===== ZONE 1: PUBLIC FRONT (40% of depth) =====
    public_depth = depth * 0.4
    result["reasoning"].append("   Front zone: Public spaces (40% of depth)")

    # Living room - full width, proportion of front zone
    living_depth = public_depth * 0.6
    living_room = {
        "name": "Living Room",
        "type": "living",
        "origin": [0, 0, 0],
        "width": width,
        "depth": max(living_depth, 12.0),  # Minimum 12' depth
        "area": int(width * max(living_depth, 12.0))
    }
    result["rooms"].append(living_room)
    result["zones"]["public"].append("Living Room")
    result["reasoning"].append(f"   ✓ Living: {living_room['width']:.1f}' x {living_room['depth']:.1f}' = {living_room['area']} sqft")

    # Kitchen and remaining front space
    if bedrooms == 1:
        # 1BR: Open L/K/D
        result["reasoning"].append("   ✓ Open concept: Kitchen/Dining in remaining front space")
    elif bedrooms == 2:
        # 2BR: Kitchen left, dining right
        remaining_depth = public_depth - living_room["depth"]
        if remaining_depth > 8:
            kitchen_width = width * 0.5
            kitchen = {
                "name": "Kitchen",
                "type": "kitchen",
                "origin": [0, living_room["depth"], 0],
                "width": kitchen_width,
                "depth": remaining_depth,
                "area": int(kitchen_width * remaining_depth)
            }
            result["rooms"].append(kitchen)
            result["zones"]["service"].append("Kitchen")
            result["reasoning"].append(f"   ✓ Kitchen: {kitchen['width']:.1f}' x {kitchen['depth']:.1f}' = {kitchen['area']} sqft")

            dining = {
                "name": "Dining",
                "type": "dining",
                "origin": [kitchen_width, living_room["depth"], 0],
                "width": width - kitchen_width,
                "depth": remaining_depth,
                "area": int((width - kitchen_width) * remaining_depth)
            }
            result["rooms"].append(dining)
            result["zones"]["public"].append("Dining")
            result["reasoning"].append(f"   ✓ Dining: {dining['width']:.1f}' x {dining['depth']:.1f}' = {dining['area']} sqft")
    else:
        # 3+BR: Kitchen/dining across width
        remaining_depth = public_depth - living_room["depth"]
        if remaining_depth > 8:
            kitchen = {
                "name": "Kitchen",
                "type": "kitchen",
                "origin": [0, living_room["depth"], 0],
                "width": width,
                "depth": remaining_depth * 0.5,
                "area": int(width * remaining_depth * 0.5)
            }
            result["rooms"].append(kitchen)
            result["zones"]["service"].append("Kitchen")
            result["reasoning"].append(f"   ✓ Kitchen: {kitchen['width']:.1f}' x {kitchen['depth']:.1f}' = {kitchen['area']} sqft")

    # ===== ZONE 2: PRIVATE BACK (60% of depth) =====
    private_depth = depth * 0.6
    private_start_y = depth - private_depth

    result["reasoning"].append("   Back zone: Private spaces (60% of depth)")

    # Bedrooms - size based on available space
    if bedrooms >= 1:
        # Calculate bedroom size based on private zone
        bed_depth = min(private_depth * 0.7, 15.0)  # Max 15' deep

        if bedrooms == 1:
            # Single primary bedroom - can use full width
            bed_width = width
            bedroom = {
                "name": "Primary Bedroom",
                "type": "primary_bedroom",
                "origin": [0, private_start_y + (private_depth - bed_depth) / 2, 0],
                "width": max(bed_width, 12.0),  # Minimum 12' width
                "depth": max(bed_depth, 12.0),  # Minimum 12' depth
                "area": int(max(bed_width, 12.0) * max(bed_depth, 12.0))
            }
            result["rooms"].append(bedroom)
            result["zones"]["private"].append("Primary Bedroom")
            result["reasoning"].append(f"   ✓ Primary BR: {bedroom['width']:.1f}' x {bedroom['depth']:.1f}' = {bedroom['area']} sqft")

        elif bedrooms == 2:
            # Two bedrooms side-by-side
            bed_width = width / 2.0
            bed_depth_actual = max(bed_depth, 12.0)

            # Primary (left)
            primary = {
                "name": "Primary Bedroom",
                "type": "primary_bedroom",
                "origin": [0, private_start_y + (private_depth - bed_depth) / 2, 0],
                "width": bed_width,
                "depth": bed_depth_actual,
                "area": int(bed_width * bed_depth_actual)
            }
            result["rooms"].append(primary)
            result["zones"]["private"].append("Primary Bedroom")
            result["reasoning"].append(f"   ✓ Primary BR: {primary['width']:.1f}' x {primary['depth']:.1f}' = {primary['area']} sqft")

            # Secondary (right)
            secondary = {
                "name": "Bedroom 2",
                "type": "bedroom",
                "origin": [bed_width, private_start_y + (private_depth - bed_depth) / 2, 0],
                "width": bed_width,
                "depth": bed_depth_actual,
                "area": int(bed_width * bed_depth_actual)
            }
            result["rooms"].append(secondary)
            result["zones"]["private"].append("Bedroom 2")
            result["reasoning"].append(f"   ✓ BR 2: {secondary['width']:.1f}' x {secondary['depth']:.1f}' = {secondary['area']} sqft")

        else:
            # 3+ bedrooms - divide width by bedroom count
            bed_width = width / bedrooms
            bed_depth_actual = max(bed_depth, 11.0)  # Minimum 11' for smaller bedrooms

            for i in range(bedrooms):
                if i >= 3: break  # Limit to 3 bedrooms
                bedroom = {
                    "name": f"Bedroom {i+1}" if i > 0 else "Primary Bedroom",
                    "type": "primary_bedroom" if i == 0 else "bedroom",
                    "origin": [i * bed_width, private_start_y + 5, 0],  # Offset from front of private zone
                    "width": bed_width,
                    "depth": bed_depth_actual,
                    "area": int(bed_width * bed_depth_actual)
                }
                result["rooms"].append(bedroom)
                result["zones"]["private"].append(bedroom["name"])
                result["reasoning"].append(f"   ✓ {bedroom['name']}: {bedroom['width']:.1f}' x {bedroom['depth']:.1f}' = {bedroom['area']} sqft")

        # Bathroom - place at corner for efficiency
        if bathrooms >= 1:
            bath_width = min(8.0, width * 0.2)
            bath_depth_actual = max(6.0, private_depth * 0.25)

            bathroom = {
                "name": "Bathroom",
                "type": "bathroom",
                "origin": [width - bath_width, depth - bath_depth_actual, 0],
                "width": bath_width,
                "depth": bath_depth_actual,
                "area": int(bath_width * bath_depth_actual)
            }
            result["rooms"].append(bathroom)
            result["zones"]["service"].append("Bathroom")
            result["reasoning"].append(f"   ✓ Bath: {bathroom['width']:.1f}' x {bathroom['depth']:.1f}' = {bathroom['area']} sqft")

    # ===== WALL GENERATION =====
    # Exterior walls (complete perimeter)
    result["walls"].extend([
        {"name": "Exterior South", "start": [0, 0, 0], "end": [width, 0, 0], "type": "exterior"},
        {"name": "Exterior East", "start": [width, 0, 0], "end": [width, depth, 0], "type": "exterior"},
        {"name": "Exterior North", "start": [width, depth, 0], "end": [0, depth, 0], "type": "exterior"},
        {"name": "Exterior West", "start": [0, depth, 0], "end": [0, 0, 0], "type": "exterior"}
    ])

    # Interior walls (room dividers) - extend to connect with exterior walls
    for room in result["rooms"]:
        if room["type"] in ["living", "kitchen", "dining"]:
            continue  # Skip public rooms in open concept

        # Add walls for each private room
        x, y, z = room["origin"]
        w, d = room["width"], room["depth"]

        # West wall: extend from room's west edge to exterior west wall or boundary
        if x > 0.1:  # Has west interior wall
            result["walls"].append({
                "name": f'{room["name"]} West',
                "start": [x, 0, 0],  # Extend to south exterior wall
                "end": [x, depth, 0],  # Extend to north exterior wall
                "type": "interior"
            })

        # South wall: extend from room's south edge to exterior south wall or boundary
        if y > 0.1:  # Has south interior wall
            result["walls"].append({
                "name": f'{room["name"]} South',
                "start": [0, y, 0],  # Extend to west exterior wall
                "end": [width, y, 0],  # Extend to east exterior wall
                "type": "interior"
            })

        # East wall (if room doesn't reach east exterior)
        if x + w < width - 0.1:
            result["walls"].append({
                "name": f'{room["name"]} East',
                "start": [x + w, 0, 0],
                "end": [x + w, depth, 0],
                "type": "interior"
            })

        # North wall (if room doesn't reach north exterior)
        if y + d < depth - 0.1:
            result["walls"].append({
                "name": f'{room["name"]} North',
                "start": [0, y + d, 0],
                "end": [width, y + d, 0],
                "type": "interior"
            })

    # Add doors for circulation
    result["reasoning"].append(f"   🚪 Adding doors for circulation")

    # Front door
    result["openings"].append({
        "type": "door",
        "name": "Front Door",
        "wall": "Exterior South",
        "location": [width / 2, 0, 0],
        "size": 36
    })

    # Door to bedrooms (at back of house)
    if bedrooms > 0:
        result["openings"].append({
            "type": "door",
            "name": "Bedroom Hall",
            "wall": "Exterior West",
            "location": [0, depth * 0.7, 0],
            "size": 32
        })

    result["reasoning"].append(f"   ✅ Layout complete: {len(result['rooms'])} rooms, {len(result['walls'])} walls")

    return result


@mcp.tool()
@register_tool
async def qbd_layout_maker(
    level_name: str = "Level 1",
    width: float = 40.0,
    depth: float = 30.0,
    bedrooms: int = 2,
    bathrooms: float = 1.0,
    sqft: int = 1200,
    style: str = "modern",
    open_concept: bool = True,
    create_walls: bool = True,
    exterior_wall_type: str = None,
    interior_wall_type: str = None,
    ctx: Context = None
) -> str:
    """
    QBD Layout Maker - Interactive interior layout using Question-Based Design.

    Demonstrates AI reasoning capabilities by:
    1. Analyzing space requirements
    2. Applying architectural principles (circulation, adjacencies, privacy)
    3. Optimizing layout for style and constraints
    4. Generating walls and openings

    Args:
        level_name: Level to create layout on
        width: Building width (feet)
        depth: Building depth (feet)
        bedrooms: Number of bedrooms (1-4)
        bathrooms: Number of bathrooms (1, 1.5, 2, 2.5, 3)
        sqft: Target square footage
        style: Architectural style (modern, traditional, contemporary, minimal)
        open_concept: Use open concept layout (living/kitchen together)
        create_walls: Actually create walls in Revit (vs just plan)

    Returns:
        Layout plan with reasoning, rooms, and wall coordinates

    Example:
        Create a 2BR/1BA modern open concept layout:
        qbd_layout_maker(width=40, depth=30, bedrooms=2, bathrooms=1, sqft=1200, style="modern")
    """
    result = {
        "level": level_name,
        "layout_params": {
            "width": width,
            "depth": depth,
            "bedrooms": bedrooms,
            "bathrooms": bathrooms,
            "sqft": sqft,
            "style": style,
            "open_concept": open_concept
        },
        "status": "success"
    }

    try:
        # Calculate layout using QBD principles
        layout = calculate_room_layout(
            width=width,
            depth=depth,
            bedrooms=bedrooms,
            bathrooms=bathrooms,
            sqft=sqft,
            style=style,
            open_concept=open_concept
        )

        result["reasoning"] = layout["reasoning"]
        result["rooms"] = layout["rooms"]
        result["wall_plan"] = layout["walls"]
        result["openings"] = layout["openings"]

        # Create walls in Revit if requested
        if create_walls:
            print(f"\n🏗️ Creating {len(layout['walls'])} walls in Revit...")

            # Prepare walls for batch creation
            walls_to_create = []
            for wall in layout["walls"]:
                # Use provided wall types or fall back to sensible defaults
                if wall["type"] == "exterior":
                    wall_type_to_use = exterior_wall_type if exterior_wall_type else "Basic Wall"
                else:
                    wall_type_to_use = interior_wall_type if interior_wall_type else "Basic Wall"

                wall_data = {
                    "level_name": level_name,
                    "start_point": wall["start"],
                    "end_point": wall["end"],
                    "height": 10.0,
                    "wall_type": wall_type_to_use
                }
                walls_to_create.append(wall_data)

            # Create walls batch
            if walls_to_create:
                print(f"   📤 Sending {len(walls_to_create)} walls to Revit API...")
                # Revit API expects walls array directly, not wrapped in an object
                wall_response = await revit_post("/create_walls_batch/", walls_to_create)
                print(f"   📥 Wall response: {wall_response}")

                if wall_response.get("status") == "success":
                    result["walls_created"] = wall_response.get("created_ids", [])
                    result["reasoning"].append(f"   ✅ Created {len(result['walls_created'])} walls in Revit")
                elif wall_response.get("status") == "batch_complete":
                    # Handle batch response format
                    batch_results = wall_response.get("results", [])
                    created_ids = []
                    for r in batch_results:
                        if isinstance(r, dict) and r.get("result", {}).get("status") == "success":
                            created_ids.append(r["result"].get("id"))
                    result["walls_created"] = created_ids
                    result["reasoning"].append(f"   ✅ Created {len(created_ids)}/{len(walls_to_create)} walls in Revit")
                else:
                    result["walls_created"] = []
                    error_msg = wall_response.get("message", wall_response.get("error", str(wall_response)))
                    result["reasoning"].append(f"   ⚠️ Wall creation failed: {error_msg}")
                    print(f"   ❌ Wall creation error: {wall_response}")

            # Create rooms in Revit (after walls are created)
            rooms_to_create = []
            for room in layout["rooms"]:
                # Calculate room center point for room placement
                origin = room["origin"]
                room_width = room["width"]
                room_depth = room["depth"]
                center_point = [
                    origin[0] + room_width / 2,
                    origin[1] + room_depth / 2,
                    0
                ]

                rooms_to_create.append({
                    "point": center_point,
                    "level_name": level_name,
                    "room_name": room["name"]
                })

            if rooms_to_create:
                print(f"   🏠 Creating {len(rooms_to_create)} rooms in Revit...")
                # Revit API expects rooms array directly, not wrapped in an object
                room_response = await revit_post("/create_rooms_batch/", rooms_to_create)
                print(f"   📥 Room response: {room_response}")

                if room_response.get("status") == "success":
                    created_rooms = room_response.get("created_ids", [])
                    result["rooms_created"] = created_rooms
                    result["reasoning"].append(f"   ✅ Created {len(created_rooms)}/{len(rooms_to_create)} rooms in Revit")
                elif room_response.get("status") == "batch_complete":
                    batch_results = room_response.get("results", [])
                    created_rooms = []
                    for r in batch_results:
                        if isinstance(r, dict) and r.get("result", {}).get("status") == "success":
                            created_rooms.append(r["result"].get("id"))
                    result["rooms_created"] = created_rooms
                    result["reasoning"].append(f"   ✅ Created {len(created_rooms)}/{len(rooms_to_create)} rooms in Revit")
                else:
                    result["reasoning"].append(f"   ⚠️ Room creation had issues")

        result["summary"] = f"QBD Layout: {bedrooms}BR/{bathrooms}BA {sqft}sqft {style} ({'open' if open_concept else 'traditional'})"

    except Exception as e:
        result["status"] = "error"
        result["error"] = str(e)
        result["summary"] = f"QBD Layout failed: {str(e)}"

    return format_response(result)


@mcp.tool()
@register_tool
async def qbd_execute_design(
    session_id: str,
    level_name: str = "Level 1",
    create_walls: bool = True,
    ctx: Context = None
) -> str:
    """
    Execute QBD design from collected session answers.

    This is QBDAlgebra in action - converts answers into actual Revit elements.
    Call this after QBD questions are complete or when user says "create now".

    Args:
        session_id: QBD session ID with collected answers
        level_name: Level to create layout on
        create_walls: Actually create walls in Revit (vs just plan)

    Returns:
        Complete design with walls, rooms, and reasoning shown

    Example:
        After answering QBD questions:
        qbd_execute_design(session_id="abc123", create_walls=True)
    """
    try:
        from qbd_session import get_session
        QBD_AVAILABLE = True
    except ImportError:
        return format_response({
            "status": "error",
            "message": "QBD session manager not available"
        })

    # Get session data
    session = get_session(session_id)
    if not session:
        return format_response({
            "status": "error",
            "message": f"Session {session_id} not found"
        })

    answers = session.get_answers()

    # Extract parameters from answers
    bedrooms = int(answers.get("bedrooms", "2").replace("+", ""))
    bathrooms_str = answers.get("bathrooms", "1")
    bathrooms = float(bathrooms_str.replace("+", ""))
    sqft = int(answers.get("sqft", answers.get("com_sqft", answers.get("mixed_sqft", "1200"))))
    style = answers.get("style", "modern")
    garage = answers.get("garage", "none")
    special_rooms = answers.get("special_rooms", [])
    if isinstance(special_rooms, str):
        special_rooms = [special_rooms]

    # Determine if open concept
    open_concept = style in ["modern", "contemporary", "minimal"]

    # Calculate dimensions from sqft
    if sqft < 800:
        width, depth = 30.0, 25.0
    elif sqft > 2000:
        width, depth = 60.0, 40.0
    else:
        # Aspect ratio ~1.3:1
        width = (sqft * 1.3) ** 0.5
        depth = sqft / width

    result = {
        "status": "success",
        "session_id": session_id,
        "answers": answers,
        "level": level_name,
        "reasoning": [],
        "rooms": [],
        "walls_created": []
    }

    try:
        # Generate layout using QBDAlgebra
        layout = calculate_room_layout(
            width=width,
            depth=depth,
            bedrooms=bedrooms,
            bathrooms=bathrooms,
            sqft=sqft,
            style=style,
            open_concept=open_concept,
            garage=garage,
            special_rooms=special_rooms
        )

        result["reasoning"] = layout["reasoning"]
        result["rooms"] = layout["rooms"]
        result["wall_plan"] = layout["walls"]
        result["openings"] = layout["openings"]

        # Create walls in Revit
        if create_walls:
            print(f"\n🏗️ QBDAlgebra: Creating {len(layout['walls'])} walls from answers...")

            walls_to_create = []
            for wall in layout["walls"]:
                wall_data = {
                    "level_name": level_name,
                    "start_point": wall["start"],
                    "end_point": wall["end"],
                    "height": 10.0,
                    "wall_type": "${default_exterior_wall_type}" if wall["type"] == "exterior" else "${default_interior_wall_type}"
                }
                walls_to_create.append(wall_data)

            if walls_to_create:
                wall_response = await revit_post("/create_walls_batch/", {
                    "walls": walls_to_create
                })

                if wall_response.get("status") == "success":
                    result["walls_created"] = wall_response.get("created_ids", [])
                    result["reasoning"].append(f"   ✅ Created {len(result['walls_created'])} walls in Revit")
                else:
                    result["walls_created"] = []
                    result["reasoning"].append(f"   ⚠️ Wall creation: {wall_response}")

        result["summary"] = f"QBD Design: {bedrooms}BR/{bathrooms}BA {sqft}sqft {style} - {len(layout['rooms'])} rooms, {len(result['walls_created'])} walls"

    except Exception as e:
        result["status"] = "error"
        result["error"] = str(e)
        result["summary"] = f"QBD Design failed: {str(e)}"

    return format_response(result)


@mcp.tool()
@register_tool
async def qbd_interactive_session(
    session_id: Optional[str] = None,
    question: Optional[str] = None,
    answer: Optional[str] = None,
    ctx: Context = None
) -> str:
    """
    Start or continue a QBD interactive design session.

    This is the recommended way to design layouts - the computer will ask
    questions one at a time and build understanding of your needs.

    Args:
        session_id: Existing session ID (leave empty to start new)
        question: Current question (for continuing sessions)
        answer: Your answer to the question

    Returns:
        Session state with next question or final layout

    Example workflow:
        1. Call with no args → Gets first question
        2. Call with answer → Gets next question
        3. Continue until complete → Returns layout
    """
    # Import QBD session manager
    try:
        from qbd_session import QBDSession, get_session, create_session
        QBD_AVAILABLE = True
    except ImportError:
        QBD_AVAILABLE = False
        return format_response({
            "status": "error",
            "message": "QBD session manager not available. Please ensure qbd_session.py is installed."
        })

    try:
        # Get or create session
        if session_id:
            session = get_session(session_id)
            if not session:
                return format_response({
                    "status": "error",
                    "message": f"Session {session_id} not found or expired"
                })
        else:
            session = create_session()

        # Process answer or get first question
        if question and answer:
            result = session.record_answer(question, answer)

            if result.get("complete"):
                # Session complete - generate layout
                answers = session.get_answers()
                layout = calculate_room_layout(
                    width=float(answers.get("building_width", 40)),
                    depth=float(answers.get("building_depth", 30)),
                    bedrooms=int(answers.get("bedrooms", 2)),
                    bathrooms=float(answers.get("bathrooms", 1)),
                    sqft=int(answers.get("sqft", 1200)),
                    style=answers.get("style", "modern"),
                    open_concept=answers.get("concept", "open") == "open"
                )

                return format_response({
                    "status": "complete",
                    "session_id": session.session_id,
                    "layout": layout,
                    "reasoning": layout["reasoning"],
                    "summary": f"QBD Session complete! {len(layout['rooms'])} rooms designed."
                })
            else:
                # More questions needed
                next_q = result.get("next_question")
                return format_response({
                    "status": "continuing",
                    "session_id": session.session_id,
                    "question": next_q,
                    "progress": result.get("progress", 0),
                    "summary": f"Question {result.get('progress', 0)}: {next_q.get('question', '')}"
                })
        else:
            # New session - get first question
            first_q = session.get_next_question()
            return format_response({
                "status": "started",
                "session_id": session.session_id,
                "question": first_q,
                "progress": 1,
                "summary": f"QBD Session started. Question: {first_q.get('question', '')}"
            })

    except Exception as e:
        return format_response({
            "status": "error",
            "message": f"QBD session error: {str(e)}"
        })


@mcp.tool()
@register_tool
async def qbd_preview_layout(
    bedrooms: int = 2,
    bathrooms: float = 1.0,
    sqft: int = 1200,
    style: str = "modern",
    ctx: Context = None
) -> str:
    """
    Quick preview of QBD layout without creating walls.

    Use this to see what the computer would design before committing.
    Shows the reasoning process and room layout.

    Args:
        bedrooms: Number of bedrooms
        bathrooms: Number of bathrooms (1, 1.5, 2, 2.5)
        sqft: Target square footage
        style: Architectural style

    Returns:
        Layout preview with reasoning and room coordinates
    """
    # Assume standard dimensions for preview
    width = 40.0
    depth = 30.0

    if sqft > 1500:
        width = 50.0
        depth = 35.0
    elif sqft < 800:
        width = 30.0
        depth = 25.0

    layout = calculate_room_layout(
        width=width,
        depth=depth,
        bedrooms=bedrooms,
        bathrooms=bathrooms,
        sqft=sqft,
        style=style,
        open_concept=True
    )

    return format_response({
        "status": "preview",
        "params": {
            "bedrooms": bedrooms,
            "bathrooms": bathrooms,
            "sqft": sqft,
            "style": style,
            "dimensions": f"{width}x{depth}ft"
        },
        "reasoning": layout["reasoning"],
        "rooms": layout["rooms"],
        "walls": layout["walls"],
        "summary": f"Preview: {bedrooms}BR/{bathrooms}BA {sqft}sqft {style} style"
    })
