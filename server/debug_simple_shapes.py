"""
Super simple debug shapes to figure out coordinate system
"""

import trimesh

def create_simple_test_shapes():
    """Create individual simple shapes to test positioning and orientation"""

    print("=== SIMPLE SHAPE DEBUG TEST ===")

    # Test 1: Just a box on the ground
    print("1. Creating simple box on ground...")
    box = trimesh.creation.box(extents=[50, 10, 30])  # 50cm wide, 10cm tall, 30cm deep
    box.apply_translation([0, 5, 0])  # Lift so bottom is at Y=0
    box.visual.face_colors = [255, 0, 0, 255]  # Red
    box.export("test1_red_box.obj")
    print("   Exported: test1_red_box.obj (50x10x30cm red box)")

    # Test 2: Four separate small boxes at corners
    print("2. Creating 4 corner boxes...")
    corner_boxes = []
    positions = [
        [20, 5, 10],   # Front-right
        [-20, 5, 10],  # Front-left
        [20, 5, -10],  # Back-right
        [-20, 5, -10], # Back-left
    ]

    for i, (x, y, z) in enumerate(positions):
        box = trimesh.creation.box(extents=[5, 10, 5])
        box.apply_translation([x, y, z])

        # Different colors for each corner
        colors = [[0, 255, 0, 255], [0, 0, 255, 255], [255, 255, 0, 255], [255, 0, 255, 255]]
        box.visual.face_colors = colors[i]
        corner_boxes.append(box)
        print(f"   Corner {i+1} at ({x}, {y}, {z})")

    combined_corners = trimesh.util.concatenate(corner_boxes)
    combined_corners.export("test2_four_corners.obj")
    print("   Exported: test2_four_corners.obj (4 colored corner boxes)")

    # Test 3: Flat rectangle (tabletop test)
    print("3. Creating flat rectangle...")
    flat_rect = trimesh.creation.box(extents=[60, 3, 40])  # Wide, thin, deep
    flat_rect.apply_translation([0, 20, 0])  # Elevated
    flat_rect.visual.face_colors = [139, 69, 19, 255]  # Brown
    flat_rect.export("test3_flat_rectangle.obj")
    print("   Exported: test3_flat_rectangle.obj (60x3x40cm brown rectangle)")

    # Test 4: Complete simple table - manual positioning
    print("4. Creating manual simple table...")

    # Tabletop - flat and thin
    tabletop = trimesh.creation.box(extents=[100, 4, 60])  # 100cm wide, 4cm thick, 60cm deep
    tabletop.apply_translation([0, 70, 0])  # 70cm high (top of legs + thickness/2)
    tabletop.visual.face_colors = [200, 150, 100, 255]  # Light wood

    # 4 legs - well separated
    leg_meshes = [tabletop]
    leg_positions = [
        [40, 34, 25],   # Front-right (well inside corners)
        [-40, 34, 25],  # Front-left
        [40, 34, -25],  # Back-right
        [-40, 34, -25], # Back-left
    ]

    for i, (x, y, z) in enumerate(leg_positions):
        leg = trimesh.creation.cylinder(radius=3, height=68)  # 68cm tall legs
        leg.apply_translation([x, y, z])  # Y=34 = half of leg height
        leg.visual.face_colors = [150, 100, 50, 255]  # Dark wood
        leg_meshes.append(leg)
        print(f"   Leg {i+1} at ({x}, {y}, {z})")

    simple_table = trimesh.util.concatenate(leg_meshes)
    simple_table.export("test4_simple_table.obj")
    print("   Exported: test4_simple_table.obj (complete manual table)")

    print("\nTEST IN UNREAL:")
    print("1. test1_red_box.obj - Should be red box on ground")
    print("2. test2_four_corners.obj - Should show 4 colored boxes at corners")
    print("3. test3_flat_rectangle.obj - Should be flat brown rectangle")
    print("4. test4_simple_table.obj - Should be complete table with 4 legs")

    print("\nThis will help identify:")
    print("- Which orientation works in Unreal")
    print("- If legs are actually separated")
    print("- What coordinate system Unreal expects")

if __name__ == "__main__":
    create_simple_test_shapes()