"""
Debug - Create the simplest possible mesh to test the pipeline
"""

import trimesh
import numpy as np

def create_simple_test_mesh():
    """Create the simplest possible table for debugging"""

    print("Creating simple debug mesh...")

    # Create a very simple table - just a box
    # Standard Unreal scale (1 unit = 1 cm)
    width = 150   # 150cm wide
    height = 75   # 75cm tall
    depth = 100   # 100cm deep

    # Create a single box
    box = trimesh.creation.box(extents=[width, depth, height])

    # Position it so bottom is at Y=0 (Unreal ground level)
    box.apply_translation([0, 0, height/2])

    print(f"Created box: {width}cm x {depth}cm x {height}cm")
    print(f"Vertices: {len(box.vertices)}")
    print(f"Faces: {len(box.faces)}")

    # Export
    output_file = "debug_simple_table.obj"
    box.export(output_file)
    print(f"Exported: {output_file}")

    return box

def create_table_with_legs():
    """Create table with legs - step by step debugging"""

    print("Creating table with legs...")

    # Dimensions in centimeters (Unreal friendly)
    table_width = 150   # 150cm
    table_depth = 100   # 100cm
    table_height = 75   # 75cm
    top_thickness = 5   # 5cm thick top
    leg_radius = 3      # 3cm radius legs

    meshes = []

    # 1. Tabletop
    print("Creating tabletop...")
    tabletop = trimesh.creation.box(extents=[table_width, table_depth, top_thickness])
    tabletop.apply_translation([0, 0, table_height - top_thickness/2])
    tabletop.visual.face_colors = [139, 69, 19, 255]  # Brown
    meshes.append(tabletop)

    # 2. Four legs
    print("Creating legs...")
    leg_height = table_height - top_thickness

    leg_positions = [
        [table_width/2 - 10, table_depth/2 - 10],    # Front-right
        [-table_width/2 + 10, table_depth/2 - 10],   # Front-left
        [table_width/2 - 10, -table_depth/2 + 10],   # Back-right
        [-table_width/2 + 10, -table_depth/2 + 10],  # Back-left
    ]

    for i, (x, y) in enumerate(leg_positions):
        leg = trimesh.creation.cylinder(radius=leg_radius, height=leg_height)
        leg.apply_translation([x, y, leg_height/2])
        leg.visual.face_colors = [101, 67, 33, 255]  # Dark brown
        meshes.append(leg)
        print(f"  Leg {i+1} at ({x}, {y})")

    # Combine all meshes
    combined = trimesh.util.concatenate(meshes)
    print(f"Combined mesh - Vertices: {len(combined.vertices)}, Faces: {len(combined.faces)}")

    # Export
    output_file = "debug_table_with_legs.obj"
    combined.export(output_file)
    print(f"Exported: {output_file}")

    return combined

if __name__ == "__main__":
    print("=== MESH DEBUG TEST ===")

    # Test 1: Simple box
    print("\n1. Testing simple box...")
    simple = create_simple_test_mesh()

    # Test 2: Table with legs
    print("\n2. Testing table with legs...")
    table = create_table_with_legs()

    print("\n=== DEBUG COMPLETE ===")
    print("Try importing these files into Unreal:")
    print("1. debug_simple_table.obj")
    print("2. debug_table_with_legs.obj")