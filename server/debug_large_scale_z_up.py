"""
Create large scale Z-up coordinate system table for Unreal Engine
"""

import trimesh
import numpy as np

def create_large_scale_z_up_table():
    """Create a table using Z-up coordinates with large scale for Unreal visibility"""

    print("=== LARGE SCALE Z-UP TABLE FOR UNREAL ENGINE ===")

    # Use larger scale factor like before (when user said scale looked good)
    scale_factor = 0.3048 * 3  # feet to meters, then 3x larger for Unreal visibility

    # Table dimensions
    width_feet = 4.0
    depth_feet = 2.4
    height_feet = 3.0

    # Convert to scaled meters
    width = width_feet * scale_factor    # ~3.66m
    depth = depth_feet * scale_factor    # ~2.20m
    height = height_feet * scale_factor  # ~2.74m

    top_thickness = 0.04 * scale_factor * 3  # Thicker for visibility
    leg_radius = 0.025 * scale_factor * 4    # Thicker legs

    print(f"Table dimensions: {width:.1f}m x {depth:.1f}m x {height:.1f}m")

    meshes = []

    # Tabletop - flat on XY plane (Z-up system)
    print("Creating tabletop (flat on XY plane)...")
    tabletop = trimesh.creation.box(extents=[width, depth, top_thickness])
    tabletop.apply_translation([0, 0, height - top_thickness/2])  # Z is up
    tabletop.visual.face_colors = [200, 165, 120, 255]  # Light wood
    meshes.append(tabletop)

    # 4 legs - positioned at corners, extending in Z direction (up)
    leg_height = height - top_thickness
    leg_inset = 0.1 * scale_factor * 2  # Proportional inset

    # Z-up coordinate system: X=left/right, Y=forward/back, Z=up/down
    leg_positions = [
        [ width/2 - leg_inset,  depth/2 - leg_inset, leg_height/2],  # Front-right
        [-width/2 + leg_inset,  depth/2 - leg_inset, leg_height/2],  # Front-left
        [ width/2 - leg_inset, -depth/2 + leg_inset, leg_height/2],  # Back-right
        [-width/2 + leg_inset, -depth/2 + leg_inset, leg_height/2],  # Back-left
    ]

    print("Creating legs:")
    for i, (x, y, z) in enumerate(leg_positions):
        leg = trimesh.creation.cylinder(radius=leg_radius, height=leg_height)
        leg.apply_translation([x, y, z])
        leg.visual.face_colors = [150, 115, 80, 255]  # Dark wood
        meshes.append(leg)
        print(f"  Leg {i+1}: ({x:.2f}, {y:.2f}, {z:.2f})")

    # Combine all meshes
    table = trimesh.util.concatenate(meshes)
    table.export("large_scale_z_up_table.obj")
    print("Exported: large_scale_z_up_table.obj")

    print(f"\nThis table should be:")
    print(f"- Large and visible in Unreal ({width:.1f}m wide)")
    print(f"- Flat tabletop (oriented on XY plane)")
    print(f"- 4 separated legs at corners")
    print(f"- Z-up coordinate system (Z is vertical)")

    return table

def create_multiple_scale_tests():
    """Create tables at different scales to find the right size"""

    print("\n=== MULTIPLE SCALE TESTS ===")

    scales = [
        ("small", 1.0),     # 1x scale
        ("medium", 2.0),    # 2x scale
        ("large", 3.0),     # 3x scale
        ("xlarge", 5.0),    # 5x scale
    ]

    for name, scale_mult in scales:
        print(f"Creating {name} scale table (scale factor: {scale_mult})...")

        base_scale = 0.3048  # feet to meters
        total_scale = base_scale * scale_mult

        # Base dimensions in feet
        width = 4.0 * total_scale
        depth = 2.4 * total_scale
        height = 3.0 * total_scale

        meshes = []

        # Tabletop (Z-up: flat on XY plane)
        top_thickness = 0.04 * total_scale * 2
        tabletop = trimesh.creation.box(extents=[width, depth, top_thickness])
        tabletop.apply_translation([0, 0, height - top_thickness/2])
        tabletop.visual.face_colors = [200, 165, 120, 255]
        meshes.append(tabletop)

        # 4 legs
        leg_height = height - top_thickness
        leg_radius = 0.025 * total_scale * 3
        leg_inset = 0.1 * total_scale

        leg_positions = [
            [ width/2 - leg_inset,  depth/2 - leg_inset, leg_height/2],
            [-width/2 + leg_inset,  depth/2 - leg_inset, leg_height/2],
            [ width/2 - leg_inset, -depth/2 + leg_inset, leg_height/2],
            [-width/2 + leg_inset, -depth/2 + leg_inset, leg_height/2],
        ]

        for x, y, z in leg_positions:
            leg = trimesh.creation.cylinder(radius=leg_radius, height=leg_height)
            leg.apply_translation([x, y, z])
            leg.visual.face_colors = [150, 115, 80, 255]
            meshes.append(leg)

        table = trimesh.util.concatenate(meshes)
        filename = f"scale_test_{name}.obj"
        table.export(filename)
        print(f"  Exported: {filename} ({width:.1f}m x {depth:.1f}m)")

if __name__ == "__main__":
    create_large_scale_z_up_table()
    create_multiple_scale_tests()

    print("\nTEST FILES CREATED:")
    print("1. large_scale_z_up_table.obj - Large Z-up table")
    print("2. scale_test_small.obj - 1x scale")
    print("3. scale_test_medium.obj - 2x scale")
    print("4. scale_test_large.obj - 3x scale")
    print("5. scale_test_xlarge.obj - 5x scale")
    print("\nTry the different scales to find the right size for Unreal!")