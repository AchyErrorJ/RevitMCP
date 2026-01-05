"""
Generate mesh using ACTUAL LM Studio geometry data
Instead of just dimensions, use the detailed component analysis
"""

import trimesh
import numpy as np
import json

def create_mesh_from_lmstudio_geometry():
    """Use LM Studio's actual geometric analysis to create mesh"""

    print("=== USING REAL LM STUDIO GEOMETRY ===")

    # Load the real LM Studio analysis
    with open("lmstudio_real_analysis.json", 'r') as f:
        data = json.load(f)

    analysis = data["lmstudio_analysis"]
    print(f"LM Studio detected: {analysis['object_type']}")
    print(f"Components found: {len(analysis['solids'])} solids")

    # Get base dimensions (convert to cm for Unreal)
    base_width = 140   # cm (reasonable table size)
    proportions = analysis["proportions"]

    # Calculate actual dimensions from LM Studio proportions
    width = base_width
    depth = base_width * proportions["depth"] / proportions["width"]    # width ratio
    height = base_width * proportions["height"] / proportions["width"]  # height ratio

    print(f"Calculated dimensions: {width:.0f}cm × {depth:.0f}cm × {height:.0f}cm")

    meshes = []

    # Process each solid component from LM Studio
    for i, solid in enumerate(analysis["solids"]):
        name = solid["name"]
        solid_type = solid["type"]
        offset = solid["offset"]

        print(f"Processing {name} (component {i+1})")

        if name == "top":
            # Create tabletop - fix orientation (flat on XZ plane)
            print("  Creating tabletop...")
            top_thickness = 4  # cm

            # Tabletop: width=X, depth=Z, thickness=Y
            tabletop = trimesh.creation.box(extents=[width, top_thickness, depth])

            # Position at top of table (Y = height - thickness/2)
            tabletop.apply_translation([0, height - top_thickness/2, 0])
            tabletop.visual.face_colors = [200, 165, 120, 255]  # Light oak
            meshes.append(tabletop)

        elif name == "legs":
            # Create leg using LM Studio's offset position
            print(f"  Creating leg at offset: {offset}")

            leg_radius = 2.5  # cm
            leg_height = height - 4  # table height minus tabletop thickness

            # Convert LM Studio proportional offset to actual position
            leg_x = (offset[0] - proportions["width"]/2) * width / proportions["width"]
            leg_z = (offset[1] - proportions["depth"]/2) * depth / proportions["depth"]
            leg_y = leg_height / 2  # Center of leg height

            # Create cylinder leg
            leg = trimesh.creation.cylinder(radius=leg_radius, height=leg_height)
            leg.apply_translation([leg_x, leg_y, leg_z])
            leg.visual.face_colors = [180, 145, 100, 255]  # Darker wood
            meshes.append(leg)

            print(f"    Positioned at: ({leg_x:.1f}, {leg_y:.1f}, {leg_z:.1f})")

    # Combine all meshes
    if meshes:
        combined = trimesh.util.concatenate(meshes)
        print(f"\nCombined {len(meshes)} components")
        print(f"Total vertices: {len(combined.vertices)}")

        # Export
        output_file = "lmstudio_geometry_fixed.obj"
        combined.export(output_file)
        print(f"Exported: {output_file}")

        return combined
    else:
        print("No meshes created!")
        return None

def create_debug_simple_table():
    """Create a simple table with correct orientation for debugging"""

    print("\n=== DEBUG: SIMPLE CORRECT TABLE ===")

    # Simple table dimensions (cm)
    width = 140
    depth = 90
    height = 75
    top_thickness = 4
    leg_radius = 2.5

    meshes = []

    # Tabletop (correct orientation: flat on XZ plane)
    print("Creating tabletop - flat orientation...")
    tabletop = trimesh.creation.box(extents=[width, top_thickness, depth])
    tabletop.apply_translation([0, height - top_thickness/2, 0])  # At table height
    tabletop.visual.face_colors = [200, 165, 120, 255]
    meshes.append(tabletop)

    # 4 legs at corners
    print("Creating 4 legs at corners...")
    leg_height = height - top_thickness
    leg_inset = 10  # cm from edges

    leg_positions = [
        [ width/2 - leg_inset, leg_height/2,  depth/2 - leg_inset],  # +X, +Z
        [-width/2 + leg_inset, leg_height/2,  depth/2 - leg_inset],  # -X, +Z
        [ width/2 - leg_inset, leg_height/2, -depth/2 + leg_inset],  # +X, -Z
        [-width/2 + leg_inset, leg_height/2, -depth/2 + leg_inset],  # -X, -Z
    ]

    for i, (x, y, z) in enumerate(leg_positions):
        leg = trimesh.creation.cylinder(radius=leg_radius, height=leg_height)
        leg.apply_translation([x, y, z])
        leg.visual.face_colors = [150, 115, 80, 255]
        meshes.append(leg)
        print(f"  Leg {i+1}: ({x:.0f}, {y:.0f}, {z:.0f})")

    # Combine
    combined = trimesh.util.concatenate(meshes)

    # Export
    output_file = "debug_correct_orientation.obj"
    combined.export(output_file)
    print(f"Exported: {output_file}")

    print("This table should have:")
    print("- Flat tabletop (not rotated)")
    print("- 4 visible legs at corners")
    print("- Correct scale for Unreal")

    return combined

if __name__ == "__main__":

    # First, create a simple debug table with correct orientation
    print("Creating debug table with correct orientation...")
    debug_table = create_debug_simple_table()

    print("\n" + "="*50)

    # Then try using LM Studio's geometry data
    print("Creating table from LM Studio geometry...")
    try:
        lmstudio_table = create_mesh_from_lmstudio_geometry()
    except Exception as e:
        print(f"LM Studio geometry failed: {e}")

    print("\nTRY BOTH FILES IN UNREAL:")
    print("1. debug_correct_orientation.obj - should be perfect")
    print("2. lmstudio_geometry_fixed.obj - using AI geometry")