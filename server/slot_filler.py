"""
Slot-Filling Algebra for LLM Tool Calls
=======================================
Instead of asking LLMs to generate complex JSON, we use a simple
fill-in-the-blanks format that smaller models can handle reliably.

Example:
    LLM sees:  "WALL: start=___ end=___ level=___ height=___"
    LLM fills: "WALL: start=0,0 end=20,0 level=Level 1 height=10"
    We parse:  {"tool": "create_wall", "args": {...}}
"""

import re
import json
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass


@dataclass
class SlotSchema:
    """Defines the slots for a tool."""
    tool_name: str
    keyword: str  # Short keyword LLM uses (e.g., "WALL")
    slots: Dict[str, str]  # slot_name -> type hint
    defaults: Dict[str, Any]  # default values
    description: str


# =============================================================================
# TOOL SLOT SCHEMAS
# =============================================================================

TOOL_SLOTS = {
    # GEOMETRY
    "WALL": SlotSchema(
        tool_name="create_wall",
        keyword="WALL",
        slots={
            "start": "x,y",
            "end": "x,y",
            "level": "name",
            "height": "feet",
            "type": "wall_type"
        },
        defaults={"height": 10, "type": "${default_wall_type}"},
        description="Create a wall"
    ),

    "WALLS": SlotSchema(
        tool_name="create_walls_batch",
        keyword="WALLS",
        slots={
            "points": "list of x,y pairs",
            "level": "name",
            "height": "feet",
            "closed": "yes/no"
        },
        defaults={"height": 10, "closed": "yes"},
        description="Create multiple walls from points (rectangle/polygon)"
    ),

    "FLOOR": SlotSchema(
        tool_name="create_floor",
        keyword="FLOOR",
        slots={
            "points": "list of x,y pairs",
            "level": "name"
        },
        defaults={},
        description="Create a floor from boundary points"
    ),

    "ROOF": SlotSchema(
        tool_name="create_roof_footprint",
        keyword="ROOF",
        slots={
            "points": "list of x,y pairs",
            "level": "name",
            "slope": "degrees"
        },
        defaults={"slope": 30},
        description="Create a roof"
    ),

    "ROOM": SlotSchema(
        tool_name="create_room",
        keyword="ROOM",
        slots={
            "point": "x,y",
            "level": "name",
            "name": "room_name"
        },
        defaults={},
        description="Create a room at a point"
    ),

    # PLACEMENT
    "DOOR": SlotSchema(
        tool_name="place_door",
        keyword="DOOR",
        slots={
            "wall": "wall_id or 'auto'",
            "point": "x,y",
            "type": "door_type"
        },
        defaults={"type": "${default_door_type}"},
        description="Place a door on a wall"
    ),

    "WINDOW": SlotSchema(
        tool_name="place_window",
        keyword="WINDOW",
        slots={
            "wall": "wall_id or 'auto'",
            "point": "x,y",
            "type": "window_type"
        },
        defaults={"type": "${default_window_type}"},
        description="Place a window on a wall"
    ),

    "FURNITURE": SlotSchema(
        tool_name="place_family",
        keyword="FURNITURE",
        slots={
            "family": "family_name",
            "point": "x,y",
            "level": "name",
            "rotation": "degrees"
        },
        defaults={"rotation": 0},
        description="Place furniture or any family"
    ),

    # STRUCTURAL
    "BEAM": SlotSchema(
        tool_name="create_beam",
        keyword="BEAM",
        slots={
            "start": "x,y,z",
            "end": "x,y,z",
            "type": "beam_type"
        },
        defaults={},
        description="Create a beam"
    ),

    "COLUMN": SlotSchema(
        tool_name="create_column",
        keyword="COLUMN",
        slots={
            "point": "x,y",
            "level": "name",
            "height": "feet",
            "type": "column_type"
        },
        defaults={"height": 10},
        description="Create a column"
    ),

    # QUERIES
    "LIST": SlotSchema(
        tool_name="list_elements",
        keyword="LIST",
        slots={
            "what": "walls/doors/windows/rooms/levels/types"
        },
        defaults={},
        description="List elements in the model"
    ),

    "DELETE": SlotSchema(
        tool_name="delete_elements",
        keyword="DELETE",
        slots={
            "ids": "element_ids"
        },
        defaults={},
        description="Delete elements"
    ),

    # LAYOUTS
    "HOUSE": SlotSchema(
        tool_name="generate_floor_plan_walls",
        keyword="HOUSE",
        slots={
            "width": "feet",
            "depth": "feet",
            "bedrooms": "count",
            "bathrooms": "count"
        },
        defaults={"bedrooms": 2, "bathrooms": 1},
        description="Generate a house layout"
    ),

    # IMAGE-BASED
    "IMAGE_LAYOUT": SlotSchema(
        tool_name="generate_layout_from_image",
        keyword="IMAGE_LAYOUT",
        slots={
            "image": "base64",
            "area": "sqft"
        },
        defaults={"area": 500},
        description="Generate floor plan from sketch image"
    ),

    "IMAGE_FAMILY": SlotSchema(
        tool_name="create_family_from_photo",
        keyword="IMAGE_FAMILY",
        slots={
            "image": "base64",
            "name": "family_name",
            "category": "Furniture/Casework/etc"
        },
        defaults={"category": "Furniture"},
        description="Create a Revit family from a photo"
    ),
}


# =============================================================================
# SLOT PARSER
# =============================================================================

class SlotParser:
    """Parses LLM slot-filling output into tool calls."""

    def __init__(self):
        self.schemas = TOOL_SLOTS

    def get_prompt_for_tools(self, tool_keywords: List[str] = None) -> str:
        """Generate the slot-filling prompt section for selected tools."""
        if tool_keywords is None:
            tool_keywords = list(self.schemas.keys())

        lines = ["AVAILABLE COMMANDS (fill in the blanks):"]
        lines.append("")

        for keyword in tool_keywords:
            if keyword not in self.schemas:
                continue
            schema = self.schemas[keyword]

            # Build slot string
            slot_parts = []
            for slot_name, slot_type in schema.slots.items():
                default = schema.defaults.get(slot_name)
                if default is not None:
                    slot_parts.append(f"{slot_name}={default}")
                else:
                    slot_parts.append(f"{slot_name}=___")

            slot_str = " ".join(slot_parts)
            lines.append(f"  {keyword}: {slot_str}")
            lines.append(f"    ({schema.description})")
            lines.append("")

        lines.append("RULES:")
        lines.append("- Replace ___ with values")
        lines.append("- Use commas for coordinates: start=0,0 end=20,0")
        lines.append("- For lists use: points=0,0;20,0;20,15;0,15")
        lines.append("- One command per line")
        lines.append("")

        return "\n".join(lines)

    def parse(self, llm_output: str) -> List[Dict[str, Any]]:
        """
        Parse LLM output into tool calls.

        Input: "WALL: start=0,0 end=20,0 level=Level 1 height=10"
        Output: [{"tool": "create_wall", "args": {...}}]
        """
        tool_calls = []

        # Split by lines, handle multiple commands
        lines = llm_output.strip().split('\n')

        for line in lines:
            line = line.strip()
            if not line or line.startswith('#'):
                continue

            parsed = self._parse_line(line)
            if parsed:
                tool_calls.append(parsed)

        return tool_calls

    def _parse_line(self, line: str) -> Optional[Dict[str, Any]]:
        """Parse a single command line."""
        # Match pattern: KEYWORD: slot=value slot=value ...
        # Also handle: KEYWORD slot=value (no colon)

        match = re.match(r'^(\w+):?\s*(.*)$', line)
        if not match:
            return None

        keyword = match.group(1).upper()
        rest = match.group(2).strip()

        if keyword not in self.schemas:
            # Try to find partial match
            for k in self.schemas:
                if k.startswith(keyword) or keyword in k:
                    keyword = k
                    break
            else:
                return None

        schema = self.schemas[keyword]

        # Parse slot=value pairs
        args = dict(schema.defaults)  # Start with defaults

        # Pattern: key=value (value can contain spaces if not followed by another key=)
        slot_pattern = r'(\w+)\s*=\s*([^=]+?)(?=\s+\w+\s*=|$)'

        for slot_match in re.finditer(slot_pattern, rest):
            slot_name = slot_match.group(1).lower()
            slot_value = slot_match.group(2).strip()

            # Convert value based on slot type
            converted = self._convert_value(slot_name, slot_value, schema)
            if converted is not None:
                args[slot_name] = converted

        # Map to actual tool argument names
        mapped_args = self._map_args(keyword, args)

        return {
            "tool": schema.tool_name,
            "args": mapped_args
        }

    def _convert_value(self, slot_name: str, value: str, schema: SlotSchema) -> Any:
        """Convert string value to appropriate type."""
        value = value.strip().strip('"\'')

        # Check if it's a variable reference
        if value.startswith('$'):
            return value

        # Handle "auto" or "none"
        if value.lower() in ('auto', 'none', 'default'):
            return None

        # Handle yes/no -> bool
        if value.lower() in ('yes', 'true', 'y'):
            return True
        if value.lower() in ('no', 'false', 'n'):
            return False

        # Handle coordinate pairs: "0,0" -> [0, 0]
        if ',' in value and slot_name in ('start', 'end', 'point'):
            parts = value.split(',')
            try:
                return [float(p.strip()) for p in parts]
            except ValueError:
                return value

        # Handle point lists: "0,0;20,0;20,15" -> [[0,0], [20,0], [20,15]]
        if ';' in value and slot_name == 'points':
            points = []
            for point_str in value.split(';'):
                parts = point_str.strip().split(',')
                try:
                    points.append([float(p.strip()) for p in parts])
                except ValueError:
                    continue
            return points

        # Handle numbers
        try:
            if '.' in value:
                return float(value)
            return int(value)
        except ValueError:
            pass

        return value

    def _map_args(self, keyword: str, args: Dict) -> Dict:
        """Map slot names to actual tool argument names."""
        # Most tools use consistent naming, but some need mapping

        mapping = {
            "WALL": {
                "start": "start_point",
                "end": "end_point",
                "level": "level_name",
                "type": "wall_type"
            },
            "WALLS": {
                "points": "boundary_points",
                "level": "level_name",
                "type": "wall_type"
            },
            "FLOOR": {
                "points": "boundary_points",
                "level": "level_name"
            },
            "DOOR": {
                "wall": "host_id",
                "point": "location_point",
                "type": "type_name"
            },
            "WINDOW": {
                "wall": "host_id",
                "point": "location_point",
                "type": "type_name"
            },
            "FURNITURE": {
                "family": "family_name",
                "point": "location",
                "level": "level_name"
            },
            "HOUSE": {
                "width": "width_ft",
                "depth": "depth_ft"
            },
            "COLUMN": {
                "point": "location",
                "level": "base_level",
                "type": "column_type"
            },
            "LIST": {
                "what": "category"
            },
            "ROOM": {
                "point": "location",
                "level": "level_name",
                "name": "room_name"
            },
            "ROOF": {
                "points": "boundary_points",
                "level": "level_name",
                "slope": "slope_angle"
            },
            "BEAM": {
                "start": "start_point",
                "end": "end_point",
                "type": "beam_type"
            },
            "IMAGE_LAYOUT": {
                "image": "image_base64",
                "area": "target_area"
            },
            "IMAGE_FAMILY": {
                "image": "image_base64",
                "name": "family_name",
                "category": "category"
            }
        }

        key_map = mapping.get(keyword, {})

        result = {}
        for k, v in args.items():
            mapped_key = key_map.get(k, k)
            result[mapped_key] = v

        # Add z-coordinate to points if missing
        for key in ['start_point', 'end_point', 'location', 'location_point']:
            if key in result and isinstance(result[key], list):
                if len(result[key]) == 2:
                    result[key].append(0)  # Add z=0

        return result


# =============================================================================
# QUICK COMMAND PARSER (for very short inputs)
# =============================================================================

class QuickCommandParser:
    """
    Parse natural shortcuts into slot commands.

    Examples:
        "wall 0,0 to 20,0" -> "WALL: start=0,0 end=20,0"
        "30x40 house 3bed 2bath" -> "HOUSE: width=30 depth=40 bedrooms=3 bathrooms=2"
        "door at 10,0" -> "DOOR: point=10,0"
        "design me a office" -> HOUSE: width=50 depth=40 (office preset)
    """

    PATTERNS = [
        # =============================================================================
        # GENERATIVE DESIGN PATTERNS - Intent-based, one-shot creation
        # =============================================================================

        # Size-based generation
        (r'(\d+)\s*x\s*(\d+)\s+(?:house|building|rectangle|office|space)',
         lambda m: f"HOUSE: width={m[0]} depth={m[1]}"),

        (r'(\d+)\s*by\s*(\d+)\s+(?:house|building|office)',
         lambda m: f"HOUSE: width={m[0]} depth={m[1]}"),

        (r'(\d+)\s*x\s*(\d+).*?(\d+)\s*bed.*?(\d+)\s*bath',
         lambda m: f"HOUSE: width={m[0]} depth={m[1]} bedrooms={m[2]} bathrooms={m[3]}"),

        (r'(\d+)\s*bed.*?(\d+)\s*bath.*?(?:house|home|apartment)',
         lambda m: f"HOUSE: bedrooms={m[0]} bathrooms={m[1]} width=40 depth=30"),

        # Intent-based patterns (no size specified - use defaults)
        (r'(?:design|create|generate|make)\s+(?:me\s+)?(?:a\s+)?(?:\w+\s+)?office',
         lambda m: "HOUSE: width=50 depth=40"),

        (r'(?:design|create|generate|make)\s+(?:me\s+)?(?:a\s+)?(?:\w+\s+)?house',
         lambda m: "HOUSE: width=30 depth=20"),

        (r'(?:design|create|generate|make)\s+(?:me\s+)?(?:a\s+)?(?:\w+\s+)?apartment',
         lambda m: "HOUSE: width=40 depth=30"),

        (r'(?:design|create|generate|make)\s+(?:me\s+)?(?:a\s+)?floor\s*plan',
         lambda m: "HOUSE: width=40 depth=30"),

        (r'(?:design|create|generate|make)\s+(?:me\s+)?(?:a\s+)?layout',
         lambda m: "HOUSE: width=40 depth=30"),

        # =============================================================================
        # ANNOTATION/DOCUMENTATION PATTERNS - One-shot operations
        # =============================================================================

        (r'(?:add|create|generate)\s+(?:all\s+)?dimensions?',
         lambda m: "DIMENSION: all=true"),

        (r'(?:add|create|generate)\s+(?:all\s+)?tags?',
         lambda m: "TAG: all=true"),

        (r'auto\s*dim(?:ension)?',
         lambda m: "DIMENSION: all=true"),

        (r'(?:annotate|tag)\s+(?:everything|all)',
         lambda m: "TAG: all=true"),

        # =============================================================================
        # GEOMETRY CREATION PATTERNS - Direct element creation
        # =============================================================================

        # Wall patterns
        (r'wall\s+from\s+(\d+),(\d+)\s+to\s+(\d+),(\d+)',
         lambda m: f"WALL: start={m[0]},{m[1]} end={m[2]},{m[3]}"),

        (r'wall\s+(\d+),(\d+)\s+to\s+(\d+),(\d+)',
         lambda m: f"WALL: start={m[0]},{m[1]} end={m[2]},{m[3]}"),

        (r'(\d+)ft\s+wall',
         lambda m: f"WALL: start=0,0 end={m[0]},0"),

        # Door/window patterns
        (r'door\s+(?:at\s+)?(\d+),(\d+)',
         lambda m: f"DOOR: point={m[0]},{m[1]}"),

        (r'window\s+(?:at\s+)?(\d+),(\d+)',
         lambda m: f"WINDOW: point={m[0]},{m[1]}"),

        (r'add\s+(?:a\s+)?door',
         lambda m: "DOOR: wall=auto point=10,0"),

        (r'add\s+(?:a\s+)?window',
         lambda m: "WINDOW: wall=auto point=10,0"),

        # Furniture patterns
        (r'place\s+(?:a\s+)?(\w+)\s+(?:at\s+)?(\d+),(\d+)',
         lambda m: f"FURNITURE: family={m[0]} point={m[1]},{m[2]}"),

        # =============================================================================
        # QUERY PATTERNS - Information discovery
        # =============================================================================

        # List patterns
        (r'list\s+(walls|doors|windows|rooms|levels|types)',
         lambda m: f"LIST: what={m[0]}"),

        (r'show\s+(?:me\s+)?(?:all\s+)?(walls|doors|windows|rooms)',
         lambda m: f"LIST: what={m[0]}"),

        (r'what\s+(?:walls|doors|windows|rooms|levels)',
         lambda m: f"LIST: what={m[0].split()[-1]}"),

        (r'how\s+many\s+(?:walls|doors|windows|rooms)',
         lambda m: "STATUS: count=true"),

        # =============================================================================
        # CONTROL PATTERNS - Transaction control
        # =============================================================================

        (r'undo(?:\s+last)?$',
         lambda m: "UNDO"),

        (r'redo',
         lambda m: "REDO"),

        (r'clear\s+(?:everything|all)',
         lambda m: "DELETE: all=true"),
    ]

    @classmethod
    def try_parse(cls, text: str) -> Optional[str]:
        """Try to parse quick command. Returns slot format or None."""
        text = text.lower().strip()

        for pattern, formatter in cls.PATTERNS:
            match = re.search(pattern, text)
            if match:
                return formatter(match.groups())

        return None


# =============================================================================
# MAIN INTERFACE
# =============================================================================

_parser = None

def get_parser() -> SlotParser:
    """Get the global slot parser."""
    global _parser
    if _parser is None:
        _parser = SlotParser()
    return _parser


def parse_llm_output(output: str) -> List[Dict[str, Any]]:
    """Parse LLM output into tool calls."""
    # First try quick command parsing
    quick = QuickCommandParser.try_parse(output)
    if quick:
        output = quick

    return get_parser().parse(output)


def get_slot_prompt(tools: List[str] = None) -> str:
    """Get the slot-filling prompt for LLM."""
    return get_parser().get_prompt_for_tools(tools)


# =============================================================================
# TESTING
# =============================================================================

if __name__ == "__main__":
    parser = SlotParser()

    # Test cases
    tests = [
        "WALL: start=0,0 end=20,0 level=Level 1 height=10",
        "WALLS: points=0,0;30,0;30,20;0,20 level=Level 1 closed=yes",
        "HOUSE: width=40 depth=30 bedrooms=3 bathrooms=2",
        "DOOR: point=10,0 wall=auto",
        "FURNITURE: family=bed point=15,10 level=Level 1",
        "wall 0,0 to 20,0",  # Quick command
        "30x40 house 2bed 1bath",  # Quick command
    ]

    print("SLOT PARSING TESTS")
    print("=" * 60)

    for test in tests:
        print(f"\nInput: {test}")
        result = parse_llm_output(test)
        print(f"Output: {json.dumps(result, indent=2)}")
