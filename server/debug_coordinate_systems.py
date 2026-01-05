"""
Test different coordinate systems to find what works in Unreal Engine
"""

import trimesh
import numpy as np

def test_coordinate_systems():
    """Test different coordinate system orientations for Unreal Engine"""

    print("=== COORDINATE SYSTEM TESTS FOR UNREAL ENGINE ===")
    print("Testing Y-up vs Z-up coordinate systems...")

    # Test 1: Y-up system (what I was using)
    print("1. Y-UP SYSTEM (current approach):")
    meshes_y_up = []

    # Simple box with Y-up
    box1 = trimesh.creation.box(extents=[20, 5, 10])  # width=20, height=5, depth=10
    box1.apply_translation([0, 2.5, 0])  # lift by half height
    box1.visual.face_colors = [255, 0, 0, 255]  # Red
    meshes_y_up.append(box1)

    # Four corners with Y-up
    corners_y = [
        [10, 2.5, 5],   # +X, +Z
        [-10, 2.5, 5],  # -X, +Z
        [10, 2.5, -5],  # +X, -Z
        [-10, 2.5, -5], # -X, -Z
    ]

    for i, (x, y, z) in enumerate(corners_y):
        corner_box = trimesh.creation.box(extents=[2, 5, 2])
        corner_box.apply_translation([x, y, z])
        corner_box.visual.face_colors = [[0, 255, 0, 255], [0, 0, 255, 255],
                                       [255, 255, 0, 255], [255, 0, 255, 255]][i]
        meshes_y_up.append(corner_box)

    combined_y_up = trimesh.util.concatenate(meshes_y_up)
    combined_y_up.export("test_y_up_system.obj")
    print("   Exported: test_y_up_system.obj")

    # Test 2: Z-up system (Unreal Engine standard)
    print("2. Z-UP SYSTEM (Unreal Engine standard):")
    meshes_z_up = []

    # Simple box with Z-up (Z is vertical)
    box2 = trimesh.creation.box(extents=[20, 10, 5])  # width=20, depth=10, height=5
    box2.apply_translation([0, 0, 2.5])  # lift by half height in Z
    box2.visual.face_colors = [255, 0, 0, 255]  # Red
    meshes_z_up.append(box2)

    # Four corners with Z-up
    corners_z = [
        [10, 5, 2.5],   # +X, +Y
        [-10, 5, 2.5],  # -X, +Y
        [10, -5, 2.5],  # +X, -Y
        [-10, -5, 2.5], # -X, -Y
    ]

    for i, (x, y, z) in enumerate(corners_z):
        corner_box = trimesh.creation.box(extents=[2, 2, 5])
        corner_box.apply_translation([x, y, z])
        corner_box.visual.face_colors = [[0, 255, 0, 255], [0, 0, 255, 255],
                                       [255, 255, 0, 255], [255, 0, 255, 255]][i]
        meshes_z_up.append(corner_box)

    combined_z_up = trimesh.util.concatenate(meshes_z_up)
    combined_z_up.export("test_z_up_system.obj")
    print("   Exported: test_z_up_system.obj")

    # Test 3: Rotated coordinate system test
    print("3. ROTATION TEST:")

    # Take the Y-up system and rotate it to match Z-up
    rotated_mesh = combined_y_up.copy()

    # Rotate 90 degrees around X axis to convert Y-up to Z-up
    rotation_matrix = trimesh.transformations.rotation_matrix(
        angle=np.radians(90),
        direction=[1, 0, 0]  # Rotate around X-axis
    )
    rotated_mesh.apply_transform(rotation_matrix)
    rotated_mesh.export("test_rotated_y_to_z.obj")
    print("   Exported: test_rotated_y_to_z.obj")

def create_unreal_engine_table():
    """Create a table using proper Unreal Engine Z-up coordinate system"""

    print("\n4. PROPER UNREAL ENGINE TABLE (Z-up):")

    # Table dimensions in cm (convert to meters for better Unreal scale)
    width = 1.4   # 140cm -> 1.4m
    depth = 0.9   # 90cm -> 0.9m
    height = 0.75 # 75cm -> 0.75m
    top_thickness = 0.04  # 4cm -> 0.04m
    leg_radius = 0.025    # 2.5cm -> 0.025m

    meshes = []

    # Tabletop - flat on XY plane, thin in Z direction
    print(f"   Tabletop: {width}m x {depth}m x {top_thickness}m")
    tabletop = trimesh.creation.box(extents=[width, depth, top_thickness])
    tabletop.apply_translation([0, 0, height - top_thickness/2])  # Position at table height
    tabletop.visual.face_colors = [200, 165, 120, 255]  # Light wood
    meshes.append(tabletop)

    # 4 legs - positioned at corners, extending in Z direction
    leg_height = height - top_thickness
    leg_inset = 0.1  # 10cm inset from edges

    leg_positions = [
        [ width/2 - leg_inset,  depth/2 - leg_inset, leg_height/2],  # +X, +Y
        [-width/2 + leg_inset,  depth/2 - leg_inset, leg_height/2],  # -X, +Y
        [ width/2 - leg_inset, -depth/2 + leg_inset, leg_height/2],  # +X, -Y
        [-width/2 + leg_inset, -depth/2 + leg_inset, leg_height/2],  # -X, -Y
    ]

    print("   Legs:")
    for i, (x, y, z) in enumerate(leg_positions):
        leg = trimesh.creation.cylinder(radius=leg_radius, height=leg_height)
        leg.apply_translation([x, y, z])
        leg.visual.face_colors = [150, 115, 80, 255]  # Dark wood
        meshes.append(leg)
        print(f"     Leg {i+1}: ({x:.2f}, {y:.2f}, {z:.2f})")

    # Combine all meshes
    table = trimesh.util.concatenate(meshes)
    table.export("unreal_engine_table.obj")
    print("   Exported: unreal_engine_table.obj")

    return table

if __name__ == "__main__":
    test_coordinate_systems()
    create_unreal_engine_table()

    print("\nTEST FILES CREATED:")
    print("1. test_y_up_system.obj - Y-up coordinate system (old approach)")
    print("2. test_z_up_system.obj - Z-up coordinate system (Unreal standard)")
    print("3. test_rotated_y_to_z.obj - Y-up rotated to Z-up")
    print("4. unreal_engine_table.obj - Proper Z-up table")
    print("\nImport ALL 4 files into Unreal and compare!")
    print("The Z-up versions should show correct orientation with separated legs.")