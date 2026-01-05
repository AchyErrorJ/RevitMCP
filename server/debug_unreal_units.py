"""
Fix Unreal Engine unit interpretation - scale up for proper size
"""

import trimesh

def create_unreal_scale_table():
    """Create table scaled for Unreal Engine unit interpretation"""

    print("=== UNREAL ENGINE UNIT SCALE FIX ===")
    print("Scaling up 1000x to convert meters to Unreal units...")

    # Base dimensions in meters, then scale up 1000x for Unreal
    unreal_scale = 1000.0  # Convert meters to Unreal units

    # Table dimensions (realistic dining table)
    width = 1.4 * unreal_scale    # 1400 units (140cm)
    depth = 0.9 * unreal_scale    # 900 units (90cm)
    height = 0.75 * unreal_scale  # 750 units (75cm)

    top_thickness = 0.04 * unreal_scale  # 40 units (4cm)
    leg_radius = 0.025 * unreal_scale    # 25 units (2.5cm)

    print(f"Table dimensions: {width} x {depth} x {height} Unreal units")

    meshes = []

    # Tabletop - Z-up coordinate system (flat on XY plane)
    print("Creating tabletop...")
    tabletop = trimesh.creation.box(extents=[width, depth, top_thickness])
    tabletop.apply_translation([0, 0, height - top_thickness/2])  # Z is up
    tabletop.visual.face_colors = [200, 165, 120, 255]  # Light wood
    meshes.append(tabletop)

    # 4 legs at corners
    leg_height = height - top_thickness
    leg_inset = 100  # 10cm inset in Unreal units

    # Z-up: X=left/right, Y=forward/back, Z=up/down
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
        print(f"  Leg {i+1}: ({x:.0f}, {y:.0f}, {z:.0f})")

    # Combine all meshes
    table = trimesh.util.concatenate(meshes)
    table.export("unreal_proper_scale.obj")
    print("Exported: unreal_proper_scale.obj")

    print(f"\nThis should be dining table size in Unreal Engine:")
    print(f"- Width: {width/1000:.1f}m ({width:.0f} units)")
    print(f"- Depth: {depth/1000:.1f}m ({depth:.0f} units)")
    print(f"- Height: {height/1000:.1f}m ({height:.0f} units)")

    return table

def create_multiple_unreal_scales():
    """Create multiple scales to test in Unreal"""

    scales = [
        ("100x", 100.0),    # 100x scale
        ("500x", 500.0),    # 500x scale
        ("1000x", 1000.0),  # 1000x scale (main)
        ("2000x", 2000.0),  # 2000x scale
    ]

    print(f"\n=== MULTIPLE UNREAL SCALES ===")

    for name, scale in scales:
        print(f"Creating {name} scale...")

        # Base table: 1.4m x 0.9m x 0.75m
        width = 1.4 * scale
        depth = 0.9 * scale
        height = 0.75 * scale

        top_thickness = 0.04 * scale
        leg_radius = 0.025 * scale

        meshes = []

        # Tabletop (Z-up)
        tabletop = trimesh.creation.box(extents=[width, depth, top_thickness])
        tabletop.apply_translation([0, 0, height - top_thickness/2])
        tabletop.visual.face_colors = [200, 165, 120, 255]
        meshes.append(tabletop)

        # 4 legs
        leg_height = height - top_thickness
        leg_inset = 0.1 * scale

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
        filename = f"unreal_scale_{name}.obj"
        table.export(filename)
        print(f"  Exported: {filename} (scale: {scale}x)")

if __name__ == "__main__":
    create_unreal_scale_table()
    create_multiple_unreal_scales()

    print(f"\nUNREAL ENGINE SCALE TEST FILES:")
    print(f"1. unreal_proper_scale.obj - 1000x scale (recommended)")
    print(f"2. unreal_scale_100x.obj - 100x scale")
    print(f"3. unreal_scale_500x.obj - 500x scale")
    print(f"4. unreal_scale_1000x.obj - 1000x scale")
    print(f"5. unreal_scale_2000x.obj - 2000x scale")
    print(f"\nTry the 1000x scale first - should be proper dining table size!")