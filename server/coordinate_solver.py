"""
Coordinate Solver
=================
Places rooms in space and generates wall coordinates.

Input: LayoutSpec (wall graph + constraints + room areas)
Output: PlacedLayout (rooms with coordinates, walls with coordinates)

Algorithm:
1. Build adjacency graph from constraints
2. Use priority-based placement (entry first, then connected rooms)
3. Grid-based positioning with constraint checking
4. Generate wall coordinates from room boundaries
"""

from typing import Dict, List, Optional, Set, Tuple, NamedTuple
from dataclasses import dataclass, field
from enum import Enum
import math
import heapq

from room_relationships import (
    SpatialGraph, Zone, ExteriorRequirement, ROOM_TYPES
)
from wall_graph import (
    WallGraph, WallSegment, WallOpening, LayoutSpec,
    AdjacencyConstraints, RoomAreaSpec, OpeningType, WallType
)


# =============================================================================
# GEOMETRY PRIMITIVES
# =============================================================================

class Point(NamedTuple):
    x: float
    y: float


class Rect(NamedTuple):
    """Axis-aligned rectangle"""
    x: float
    y: float
    width: float
    height: float

    @property
    def x2(self) -> float:
        return self.x + self.width

    @property
    def y2(self) -> float:
        return self.y + self.height

    @property
    def area(self) -> float:
        return self.width * self.height

    @property
    def center(self) -> Point:
        return Point(self.x + self.width / 2, self.y + self.height / 2)

    @property
    def aspect(self) -> float:
        if self.width == 0 or self.height == 0:
            return 0
        return min(self.width, self.height) / max(self.width, self.height)

    def overlaps(self, other: 'Rect', tolerance: float = 0.01) -> bool:
        return (self.x < other.x2 - tolerance and
                self.x2 > other.x + tolerance and
                self.y < other.y2 - tolerance and
                self.y2 > other.y + tolerance)

    def touches(self, other: 'Rect', tolerance: float = 0.5) -> bool:
        """Check if rectangles share an edge (adjacent but not overlapping)"""
        if self.overlaps(other):
            return False

        # Vertical adjacency (side by side)
        if abs(self.x2 - other.x) < tolerance or abs(self.x - other.x2) < tolerance:
            return self.y < other.y2 and self.y2 > other.y

        # Horizontal adjacency (top/bottom)
        if abs(self.y2 - other.y) < tolerance or abs(self.y - other.y2) < tolerance:
            return self.x < other.x2 and self.x2 > other.x

        return False

    def shared_edge(self, other: 'Rect', tolerance: float = 0.5) -> Optional[Tuple[Point, Point]]:
        """Get the shared edge between two touching rectangles"""
        if not self.touches(other, tolerance):
            return None

        # Right edge of self touches left edge of other
        if abs(self.x2 - other.x) < tolerance:
            y1 = max(self.y, other.y)
            y2 = min(self.y2, other.y2)
            if y2 > y1:
                return (Point(self.x2, y1), Point(self.x2, y2))

        # Left edge of self touches right edge of other
        if abs(self.x - other.x2) < tolerance:
            y1 = max(self.y, other.y)
            y2 = min(self.y2, other.y2)
            if y2 > y1:
                return (Point(self.x, y1), Point(self.x, y2))

        # Top edge of self touches bottom edge of other
        if abs(self.y2 - other.y) < tolerance:
            x1 = max(self.x, other.x)
            x2 = min(self.x2, other.x2)
            if x2 > x1:
                return (Point(x1, self.y2), Point(x2, self.y2))

        # Bottom edge of self touches top edge of other
        if abs(self.y - other.y2) < tolerance:
            x1 = max(self.x, other.x)
            x2 = min(self.x2, other.x2)
            if x2 > x1:
                return (Point(x1, self.y), Point(x2, self.y))

        return None

    def is_on_boundary(self, bounds: 'Rect', edge: str, tolerance: float = 0.5) -> bool:
        """Check if this rect touches a specific edge of bounds"""
        if edge == "south":
            return abs(self.y - bounds.y) < tolerance
        elif edge == "north":
            return abs(self.y2 - bounds.y2) < tolerance
        elif edge == "west":
            return abs(self.x - bounds.x) < tolerance
        elif edge == "east":
            return abs(self.x2 - bounds.x2) < tolerance
        return False

    def touches_any_boundary(self, bounds: 'Rect', tolerance: float = 0.5) -> bool:
        """Check if this rect touches any edge of bounds"""
        return any(self.is_on_boundary(bounds, edge, tolerance)
                   for edge in ["south", "north", "east", "west"])


# =============================================================================
# PLACED ROOM
# =============================================================================

@dataclass
class PlacedRoom:
    """A room with its position"""
    room_id: str
    rect: Rect

    @property
    def area(self) -> float:
        return self.rect.area

    @property
    def center(self) -> Point:
        return self.rect.center


# =============================================================================
# WALL COORDINATE
# =============================================================================

@dataclass
class WallCoordinate:
    """A wall with its coordinates"""
    wall_id: str
    start: Point
    end: Point
    wall_type: WallType
    room1: str
    room2: str
    openings: List[Tuple[Point, Point, OpeningType]] = field(default_factory=list)

    @property
    def length(self) -> float:
        return math.sqrt((self.end.x - self.start.x)**2 + (self.end.y - self.start.y)**2)

    @property
    def is_horizontal(self) -> bool:
        return abs(self.end.y - self.start.y) < 0.1

    @property
    def is_vertical(self) -> bool:
        return abs(self.end.x - self.start.x) < 0.1

    def to_dict(self) -> Dict:
        """Convert to dict for JSON output"""
        return {
            "wall_id": self.wall_id,
            "start": {"x": self.start.x, "y": self.start.y},
            "end": {"x": self.end.x, "y": self.end.y},
            "wall_type": self.wall_type.value,
            "room1": self.room1,
            "room2": self.room2,
            "length": self.length,
            "openings": [
                {"start": {"x": s.x, "y": s.y}, "end": {"x": e.x, "y": e.y}, "type": t.value}
                for s, e, t in self.openings
            ]
        }


# =============================================================================
# PLACED LAYOUT (Output)
# =============================================================================

@dataclass
class PlacedLayout:
    """Complete layout with coordinates"""
    rooms: Dict[str, PlacedRoom] = field(default_factory=dict)
    walls: List[WallCoordinate] = field(default_factory=list)
    building_bounds: Rect = None

    # Metrics
    is_complete: bool = False
    unplaced_rooms: List[str] = field(default_factory=list)
    score: float = 0.0

    def get_room(self, room_id: str) -> Optional[PlacedRoom]:
        return self.rooms.get(room_id)

    def get_walls_for_room(self, room_id: str) -> List[WallCoordinate]:
        return [w for w in self.walls if w.room1 == room_id or w.room2 == room_id]

    def get_exterior_walls(self) -> List[WallCoordinate]:
        return [w for w in self.walls if w.room1 == "exterior" or w.room2 == "exterior"]

    def get_interior_walls(self) -> List[WallCoordinate]:
        return [w for w in self.walls if w.room1 != "exterior" and w.room2 != "exterior"]

    def to_dict(self) -> Dict:
        """Convert to dict for JSON output"""
        return {
            "rooms": {
                room_id: {
                    "x": room.rect.x,
                    "y": room.rect.y,
                    "width": room.rect.width,
                    "height": room.rect.height,
                    "area": room.area
                }
                for room_id, room in self.rooms.items()
            },
            "walls": [w.to_dict() for w in self.walls],
            "building_bounds": {
                "x": self.building_bounds.x,
                "y": self.building_bounds.y,
                "width": self.building_bounds.width,
                "height": self.building_bounds.height
            } if self.building_bounds else None,
            "is_complete": self.is_complete,
            "unplaced_rooms": self.unplaced_rooms,
            "score": self.score
        }

    def summary(self) -> str:
        """Get text summary"""
        lines = [
            f"Placed Layout: {len(self.rooms)} rooms, {len(self.walls)} walls",
            f"Complete: {self.is_complete}",
            f"Score: {self.score:.1f}",
        ]
        if self.unplaced_rooms:
            lines.append(f"Unplaced: {self.unplaced_rooms}")

        lines.append("\nRooms:")
        for room_id, room in self.rooms.items():
            r = room.rect
            lines.append(f"  {room_id}: ({r.x:.0f},{r.y:.0f}) {r.width:.0f}x{r.height:.0f} = {room.area:.0f}sqft")

        return "\n".join(lines)


# =============================================================================
# COORDINATE SOLVER
# =============================================================================

class CoordinateSolver:
    """
    Solves for room positions and generates wall coordinates.
    """

    def __init__(self, layout_spec: LayoutSpec, grid_size: float = 2.0):
        self.spec = layout_spec
        self.grid = grid_size
        self.bounds = Rect(0, 0, layout_spec.building_width, layout_spec.building_depth)

        # Track placement state
        self.placed: Dict[str, PlacedRoom] = {}
        self.best_partial: Dict[str, PlacedRoom] = {}
        self.nodes_explored = 0

    def solve(self, max_nodes: int = 50000) -> PlacedLayout:
        """Solve for room positions and generate wall coordinates"""

        print(f"[Solver] Starting: {len(self.spec.room_areas)} rooms in {self.spec.building_width}x{self.spec.building_depth}")

        # Get placement order (prioritized)
        order = self._get_placement_order()
        print(f"[Solver] Placement order: {[r for r in order]}")

        # Place rooms
        self._place_rooms(order, max_nodes)

        # Use best partial if no complete solution found
        if not self.placed and self.best_partial:
            self.placed = self.best_partial
            print(f"[Solver] Using best partial solution: {len(self.placed)} rooms")

        # Generate wall coordinates from placed rooms
        walls = self._generate_wall_coordinates()

        # Build result
        layout = PlacedLayout(
            rooms=dict(self.placed),
            walls=walls,
            building_bounds=self.bounds,
            is_complete=len(self.placed) == len(self.spec.room_areas),
            unplaced_rooms=[r for r in self.spec.room_areas if r not in self.placed],
            score=self._calculate_score()
        )

        print(f"[Solver] Done: {len(self.placed)}/{len(self.spec.room_areas)} rooms placed")
        print(f"[Solver] Nodes explored: {self.nodes_explored}")

        return layout

    def _get_placement_order(self) -> List[str]:
        """Get rooms in order of placement priority"""

        # Priority: entry first, then by zone, then by connections
        priorities = []

        for room_id, area_spec in self.spec.room_areas.items():
            room_type = room_id.split("_")[0]  # e.g., "bedroom_2" -> "bedroom"
            room_spec = ROOM_TYPES.get(room_type, ROOM_TYPES.get("bedroom"))

            # Base priority by zone
            zone_priority = {
                Zone.PUBLIC: 10,
                Zone.CIRCULATION: 20,
                Zone.PRIVATE: 30,
                Zone.SERVICE: 40
            }.get(room_spec.zone, 50)

            # Entry is always first
            if room_id == "entry":
                priority = 0
            # Living/foyer next
            elif room_type in ["living", "foyer", "great_room"]:
                priority = 5
            # Hallway connects everything
            elif room_type == "hallway":
                priority = 15
            else:
                priority = zone_priority

            # Rooms with more must-touch constraints come earlier
            must_touch_count = len(self.spec.constraints.must_touch.get(room_id, set()))
            priority -= must_touch_count  # More connections = lower priority = earlier

            priorities.append((priority, room_id))

        priorities.sort(key=lambda x: x[0])
        return [room_id for _, room_id in priorities]

    def _place_rooms(self, order: List[str], max_nodes: int):
        """Place rooms using backtracking search"""

        self._search(order, 0, max_nodes)

    def _search(self, order: List[str], index: int, max_nodes: int) -> bool:
        """Recursive backtracking search with partial solution tracking"""

        self.nodes_explored += 1

        # Track best partial solution
        if len(self.placed) > len(self.best_partial):
            self.best_partial = dict(self.placed)

        if self.nodes_explored >= max_nodes:
            return False

        # All rooms placed
        if index >= len(order):
            return True

        room_id = order[index]
        area_spec = self.spec.room_areas[room_id]

        # Generate candidate positions
        candidates = self._generate_candidates(room_id, area_spec)

        if not candidates:
            # No valid positions - save current state as partial and skip this room
            # Try to continue with remaining rooms
            return self._search(order, index + 1, max_nodes)

        # Sort by score (best first)
        scored = [(self._score_position(room_id, rect), rect) for rect in candidates]
        scored.sort(reverse=True, key=lambda x: x[0])

        # Try each candidate
        for score, rect in scored[:30]:  # Limit branches
            if score < 0:
                continue  # Invalid position

            # Place room
            self.placed[room_id] = PlacedRoom(room_id, rect)

            # Recurse
            if self._search(order, index + 1, max_nodes):
                return True

            # Backtrack
            del self.placed[room_id]

        # If we couldn't place this room, try skipping it
        return self._search(order, index + 1, max_nodes)

    def _generate_candidates(self, room_id: str, area_spec: RoomAreaSpec) -> List[Rect]:
        """Generate candidate rectangles for a room"""

        candidates = []
        min_area = area_spec.min_area

        # Only try target area (faster)
        area = min_area * 1.1

        # Fewer aspect ratios
        for aspect in [0.8, 0.6, 1.0]:
            if aspect < area_spec.aspect_min:
                continue

            # Calculate dimensions
            height = math.sqrt(area / aspect)
            width = area / height

            # Snap to grid
            width = round(width / self.grid) * self.grid
            height = round(height / self.grid) * self.grid

            if width < 6 or height < 6:
                continue

            # OPTIMIZATION: Only try positions near already-placed rooms
            positions = self._get_strategic_positions(room_id, width, height)

            for x, y in positions:
                rect = Rect(x, y, width, height)
                if self._is_valid_position(room_id, rect):
                    candidates.append(rect)

                # Also try rotated
                if abs(width - height) > 1:
                    rect_rot = Rect(x, y, height, width)
                    if self._is_valid_position(room_id, rect_rot):
                        candidates.append(rect_rot)

        return candidates

    def _get_strategic_positions(self, room_id: str, width: float, height: float) -> List[Tuple[float, float]]:
        """Get strategic positions to try (near placed rooms or on edges)"""

        positions = []

        if not self.placed:
            # First room: try entry edge positions
            if self.spec.entry_edge == "south":
                for x in range(0, int(self.bounds.width - width) + 1, int(self.grid)):
                    positions.append((x, 0))
            elif self.spec.entry_edge == "north":
                for x in range(0, int(self.bounds.width - width) + 1, int(self.grid)):
                    positions.append((x, self.bounds.height - height))
            elif self.spec.entry_edge == "west":
                for y in range(0, int(self.bounds.height - height) + 1, int(self.grid)):
                    positions.append((0, y))
            else:
                for y in range(0, int(self.bounds.height - height) + 1, int(self.grid)):
                    positions.append((self.bounds.width - width, y))
            return positions

        # Adjacent to already-placed rooms
        must_touch = self.spec.constraints.must_touch.get(room_id, set())

        for placed_id, placed_room in self.placed.items():
            # Prioritize rooms we must touch
            if must_touch and placed_id not in must_touch:
                continue

            pr = placed_room.rect

            # Right of placed room
            x = pr.x2
            for y in range(max(0, int(pr.y - height)), min(int(self.bounds.height - height), int(pr.y2)) + 1, int(self.grid)):
                if x + width <= self.bounds.width:
                    positions.append((x, y))

            # Left of placed room
            x = pr.x - width
            for y in range(max(0, int(pr.y - height)), min(int(self.bounds.height - height), int(pr.y2)) + 1, int(self.grid)):
                if x >= 0:
                    positions.append((x, y))

            # Above placed room
            y = pr.y2
            for x in range(max(0, int(pr.x - width)), min(int(self.bounds.width - width), int(pr.x2)) + 1, int(self.grid)):
                if y + height <= self.bounds.height:
                    positions.append((x, y))

            # Below placed room
            y = pr.y - height
            for x in range(max(0, int(pr.x - width)), min(int(self.bounds.width - width), int(pr.x2)) + 1, int(self.grid)):
                if y >= 0:
                    positions.append((x, y))

        # If no positions yet (must_touch rooms not placed), try all rooms
        if not positions:
            for placed_id, placed_room in self.placed.items():
                pr = placed_room.rect

                # Right of placed room
                x = pr.x2
                for y in range(max(0, int(pr.y - height)), min(int(self.bounds.height - height), int(pr.y2)) + 1, int(self.grid)):
                    if x + width <= self.bounds.width:
                        positions.append((x, y))

                # Left of placed room
                x = pr.x - width
                for y in range(max(0, int(pr.y - height)), min(int(self.bounds.height - height), int(pr.y2)) + 1, int(self.grid)):
                    if x >= 0:
                        positions.append((x, y))

                # Above placed room
                y = pr.y2
                for x in range(max(0, int(pr.x - width)), min(int(self.bounds.width - width), int(pr.x2)) + 1, int(self.grid)):
                    if y + height <= self.bounds.height:
                        positions.append((x, y))

                # Below placed room
                y = pr.y - height
                for x in range(max(0, int(pr.x - width)), min(int(self.bounds.width - width), int(pr.x2)) + 1, int(self.grid)):
                    if y >= 0:
                        positions.append((x, y))

        # Remove duplicates
        return list(set(positions))

    def _is_valid_position(self, room_id: str, rect: Rect) -> bool:
        """Check if a position is valid"""

        # Must fit in building
        if rect.x < -0.01 or rect.y < -0.01:
            return False
        if rect.x2 > self.bounds.width + 0.01:
            return False
        if rect.y2 > self.bounds.height + 0.01:
            return False

        # Must not overlap with placed rooms
        for placed in self.placed.values():
            if rect.overlaps(placed.rect):
                return False

        # Check must-touch constraints (RELAXED: prefer but don't require)
        # Only strictly require if >50% of must-touch rooms are placed
        must_touch = self.spec.constraints.must_touch.get(room_id, set())
        placed_must_touch = [other_id for other_id in must_touch if other_id in self.placed]

        if placed_must_touch:
            # Must touch at least ONE of the placed must-touch rooms
            touches_any = any(rect.touches(self.placed[other_id].rect) for other_id in placed_must_touch)
            if not touches_any:
                return False

        # Check must-not-touch constraints (strict)
        must_not = self.spec.constraints.must_not_touch.get(room_id, set())
        for other_id in must_not:
            if other_id in self.placed:
                if rect.touches(self.placed[other_id].rect):
                    return False

        # Check exterior requirement
        if room_id in self.spec.constraints.must_have_exterior:
            if not rect.touches_any_boundary(self.bounds):
                return False

        return True

    def _score_position(self, room_id: str, rect: Rect) -> float:
        """Score a candidate position (higher = better)"""

        if not self._is_valid_position(room_id, rect):
            return -1

        score = 100.0

        # Prefer touching already-placed rooms (connectivity)
        touches_count = sum(1 for p in self.placed.values() if rect.touches(p.rect))
        score += touches_count * 20

        # Prefer good aspect ratio
        score += rect.aspect * 10

        # Entry should be on entry edge
        if room_id == "entry":
            if rect.is_on_boundary(self.bounds, self.spec.entry_edge):
                score += 50
            # Near entry position
            if self.spec.entry_edge == "south":
                dist = abs(rect.center.x - self.bounds.width * self.spec.entry_position)
                score -= dist * 2

        # Exterior preference
        if room_id in self.spec.constraints.prefer_exterior:
            if rect.touches_any_boundary(self.bounds):
                score += 15

        # Penalize wasted space (corners are good for small rooms)
        area_spec = self.spec.room_areas[room_id]
        if area_spec.min_area < 50:  # Small room
            # Corners are good
            corner_dist = min(rect.x, self.bounds.width - rect.x2,
                            rect.y, self.bounds.height - rect.y2)
            if corner_dist < 1:
                score += 10

        return score

    def _generate_wall_coordinates(self) -> List[WallCoordinate]:
        """Generate wall coordinates from placed rooms"""

        walls = []
        processed_pairs = set()

        # Interior walls: between adjacent placed rooms
        for room_id, room in self.placed.items():
            for other_id, other in self.placed.items():
                if room_id >= other_id:  # Avoid duplicates
                    continue

                pair = (room_id, other_id)
                if pair in processed_pairs:
                    continue

                if room.rect.touches(other.rect):
                    processed_pairs.add(pair)

                    # Get shared edge
                    edge = room.rect.shared_edge(other.rect)
                    if edge:
                        start, end = edge

                        # Find wall segment from wall graph
                        wall_seg = self.spec.wall_graph.get_wall(room_id, other_id)
                        if wall_seg and not wall_seg.is_open:
                            # Create wall coordinate
                            wall_coord = WallCoordinate(
                                wall_id=wall_seg.id,
                                start=start,
                                end=end,
                                wall_type=wall_seg.wall_type,
                                room1=room_id,
                                room2=other_id
                            )

                            # Add openings
                            for opening in wall_seg.openings:
                                opening_coords = self._calculate_opening(start, end, opening)
                                if opening_coords:
                                    wall_coord.openings.append(opening_coords)

                            walls.append(wall_coord)

        # Exterior walls: around the building perimeter
        walls.extend(self._generate_exterior_walls())

        return walls

    def _calculate_opening(self, wall_start: Point, wall_end: Point,
                          opening: WallOpening) -> Optional[Tuple[Point, Point, OpeningType]]:
        """Calculate opening coordinates along a wall"""

        length = math.sqrt((wall_end.x - wall_start.x)**2 + (wall_end.y - wall_start.y)**2)
        if length < opening.width:
            return None

        # Direction vector
        dx = (wall_end.x - wall_start.x) / length
        dy = (wall_end.y - wall_start.y) / length

        # Opening center
        center_dist = length * opening.position
        center_x = wall_start.x + dx * center_dist
        center_y = wall_start.y + dy * center_dist

        # Opening start/end
        half_width = opening.width / 2
        open_start = Point(center_x - dx * half_width, center_y - dy * half_width)
        open_end = Point(center_x + dx * half_width, center_y + dy * half_width)

        return (open_start, open_end, opening.opening_type)

    def _generate_exterior_walls(self) -> List[WallCoordinate]:
        """Generate exterior wall coordinates"""

        walls = []
        wall_counter = 1000  # Start high to avoid ID conflicts

        # Collect all room edges that touch the boundary
        # For simplicity, create 4 perimeter walls

        edges = {
            "south": (Point(0, 0), Point(self.bounds.width, 0)),
            "east": (Point(self.bounds.width, 0), Point(self.bounds.width, self.bounds.height)),
            "north": (Point(self.bounds.width, self.bounds.height), Point(0, self.bounds.height)),
            "west": (Point(0, self.bounds.height), Point(0, 0))
        }

        for edge_name, (start, end) in edges.items():
            # Find rooms on this edge
            rooms_on_edge = [
                room_id for room_id, room in self.placed.items()
                if room.rect.is_on_boundary(self.bounds, edge_name)
            ]

            wall_coord = WallCoordinate(
                wall_id=f"ext_{edge_name}",
                start=start,
                end=end,
                wall_type=WallType.EXTERIOR,
                room1="exterior",
                room2=rooms_on_edge[0] if rooms_on_edge else "unassigned"
            )

            # Add front door to entry edge
            if edge_name == self.spec.entry_edge and "entry" in rooms_on_edge:
                # Find entry room and add door
                entry_room = self.placed.get("entry")
                if entry_room:
                    door_x = entry_room.rect.center.x
                    door_y = entry_room.rect.y if edge_name == "south" else entry_room.rect.y2
                    half_door = 1.5

                    if edge_name in ["south", "north"]:
                        door_start = Point(door_x - half_door, door_y)
                        door_end = Point(door_x + half_door, door_y)
                    else:
                        door_start = Point(door_x, door_y - half_door)
                        door_end = Point(door_x, door_y + half_door)

                    wall_coord.openings.append((door_start, door_end, OpeningType.DOOR))

            walls.append(wall_coord)

        return walls

    def _calculate_score(self) -> float:
        """Calculate layout quality score"""

        if not self.placed:
            return 0

        score = 0

        # Completeness
        completeness = len(self.placed) / len(self.spec.room_areas)
        score += completeness * 100

        # Area efficiency
        for room_id, room in self.placed.items():
            area_spec = self.spec.room_areas.get(room_id)
            if area_spec:
                ratio = room.area / area_spec.min_area
                if 1.0 <= ratio <= 1.3:
                    score += 5
                elif ratio < 1.0:
                    score -= 10

        # Adjacency satisfaction
        for room_id, must_touch in self.spec.constraints.must_touch.items():
            if room_id not in self.placed:
                continue
            room = self.placed[room_id]
            for other_id in must_touch:
                if other_id in self.placed:
                    if room.rect.touches(self.placed[other_id].rect):
                        score += 3

        return score


# =============================================================================
# CONVENIENCE FUNCTION
# =============================================================================

def solve_layout(spatial_graph: SpatialGraph,
                width: float, depth: float,
                grid_size: float = 2.0,
                max_nodes: int = 50000) -> PlacedLayout:
    """
    Convenience function to solve a layout from a spatial graph.

    Args:
        spatial_graph: Room relationships
        width: Building width
        depth: Building depth
        grid_size: Grid snap size
        max_nodes: Max search nodes

    Returns:
        PlacedLayout with room and wall coordinates
    """
    spec = LayoutSpec.from_spatial_graph(spatial_graph, width, depth)
    solver = CoordinateSolver(spec, grid_size)
    return solver.solve(max_nodes)


# =============================================================================
# TEST
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("COORDINATE SOLVER TEST - SIMPLE")
    print("=" * 60)

    # Very simple test: just 4 rooms
    spatial = SpatialGraph()
    spatial.add_room("entry", "entry", min_area=50)
    spatial.add_room("living", "living", min_area=200)
    spatial.add_room("kitchen", "kitchen", min_area=120)
    spatial.add_room("bedroom", "bedroom", min_area=150)

    # Simple relationships
    spatial.connect("entry", "living")
    spatial.adjacent("living", "kitchen")
    spatial.connect("living", "bedroom")

    # Solve
    layout = solve_layout(spatial, width=40, depth=30, grid_size=4.0, max_nodes=10000)

    # Summary
    print("\n" + layout.summary())

    # Wall coordinates
    print("\nWall Coordinates:")
    for wall in layout.walls:
        print(f"  {wall.wall_id}: ({wall.start.x:.0f},{wall.start.y:.0f}) -> ({wall.end.x:.0f},{wall.end.y:.0f}) [{wall.wall_type.value}]")
        for start, end, otype in wall.openings:
            print(f"    Opening: ({start.x:.1f},{start.y:.1f}) -> ({end.x:.1f},{end.y:.1f}) [{otype.value}]")
