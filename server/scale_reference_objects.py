"""
Create reference objects with known real-world dimensions to calibrate Unreal Engine scale
"""

import trimesh

def create_scale_reference_objects():
    """Create objects with known dimensions to test scale in Unreal Engine"""

    print("=== SCALE REFERENCE OBJECTS ===")

    # Test different scale factors
    scale_factors = [
        ("100x", 100.0),
        ("500x", 500.0),
        ("1000x", 1000.0),
        ("cm", 1.0),      # Direct centimeters
    ]

    for scale_name, scale in scale_factors:
        print(f"\nCreating {scale_name} scale references...")

        meshes = []

        # 1. Standard door (2m high x 0.8m wide x 0.05m thick)
        door_width = 80 * scale if scale_name == "cm" else 0.8 * scale
        door_height = 200 * scale if scale_name == "cm" else 2.0 * scale
        door_thickness = 5 * scale if scale_name == "cm" else 0.05 * scale

        door = trimesh.creation.box(extents=[door_width, door_thickness, door_height])
        door.apply_translation([0, 0, door_height/2])  # Z-up: lift to ground level
        door.visual.face_colors = [139, 69, 19, 255]  # Brown door
        meshes.append(door)

        # 2. Human figure (1.75m tall x 0.5m wide x 0.3m deep)
        human_width = 50 * scale if scale_name == "cm" else 0.5 * scale
        human_depth = 30 * scale if scale_name == "cm" else 0.3 * scale
        human_height = 175 * scale if scale_name == "cm" else 1.75 * scale

        human = trimesh.creation.box(extents=[human_width, human_depth, human_height])
        human.apply_translation([200 * scale if scale_name == "cm" else 2.0 * scale, 0, human_height/2])
        human.visual.face_colors = [255, 180, 120, 255]  # Skin color
        meshes.append(human)

        # 3. Car (4.5m long x 1.8m wide x 1.5m high)
        car_length = 450 * scale if scale_name == "cm" else 4.5 * scale
        car_width = 180 * scale if scale_name == "cm" else 1.8 * scale
        car_height = 150 * scale if scale_name == "cm" else 1.5 * scale

        car = trimesh.creation.box(extents=[car_length, car_width, car_height])
        car.apply_translation([0, 400 * scale if scale_name == "cm" else 4.0 * scale, car_height/2])
        car.visual.face_colors = [255, 0, 0, 255]  # Red car
        meshes.append(car)

        # 4. Room reference (12m x 7m x 3m - like your walls)
        room_width = 1200 * scale if scale_name == "cm" else 12.0 * scale
        room_depth = 700 * scale if scale_name == "cm" else 7.0 * scale
        room_height = 300 * scale if scale_name == "cm" else 3.0 * scale
        wall_thickness = 20 * scale if scale_name == "cm" else 0.2 * scale

        # Create room outline (4 walls)
        walls = [
            # Front wall
            ([room_width, wall_thickness, room_height], [0, room_depth/2, room_height/2]),
            # Back wall
            ([room_width, wall_thickness, room_height], [0, -room_depth/2, room_height/2]),
            # Left wall
            ([wall_thickness, room_depth, room_height], [-room_width/2, 0, room_height/2]),
            # Right wall
            ([wall_thickness, room_depth, room_height], [room_width/2, 0, room_height/2]),
        ]

        for i, (size, pos) in enumerate(walls):
            wall = trimesh.creation.box(extents=size)
            wall.apply_translation(pos)
            wall.visual.face_colors = [200, 200, 200, 255]  # Gray walls
            meshes.append(wall)

        # 5. Dining table (1.4m x 0.9m x 0.75m - our table size)
        table_width = 140 * scale if scale_name == "cm" else 1.4 * scale
        table_depth = 90 * scale if scale_name == "cm" else 0.9 * scale
        table_height = 75 * scale if scale_name == "cm" else 0.75 * scale
        table_thickness = 4 * scale if scale_name == "cm" else 0.04 * scale

        # Tabletop
        tabletop = trimesh.creation.box(extents=[table_width, table_depth, table_thickness])
        tabletop.apply_translation([300 * scale if scale_name == "cm" else 3.0 * scale,
                                   200 * scale if scale_name == "cm" else 2.0 * scale,
                                   table_height - table_thickness/2])
        tabletop.visual.face_colors = [200, 165, 120, 255]  # Wood
        meshes.append(tabletop)

        # Combine all reference objects
        combined = trimesh.util.concatenate(meshes)
        filename = f"scale_reference_{scale_name}.obj"
        combined.export(filename)

        print(f"   Exported: {filename}")
        if scale_name == "cm":
            print(f"   Objects in centimeters: door=200cm, human=175cm, car=450cm, room=1200x700cm")
        else:
            print(f"   Objects at {scale}x scale: door=2m, human=1.75m, car=4.5m, room=12x7m")

def create_measurement_rulers():
    """Create ruler objects for measuring scale"""

    print(f"\n=== MEASUREMENT RULERS ===")

    scales = [1.0, 100.0, 1000.0]  # cm, 100x, 1000x

    for scale in scales:
        meshes = []

        # Create 1-meter ruler marks
        for meter in range(1, 11):  # 1m to 10m marks
            # Vertical marker
            marker_height = 10 * scale if scale == 1.0 else 0.1 * scale
            marker = trimesh.creation.cylinder(radius=1 * scale if scale == 1.0 else 0.01 * scale,
                                             height=marker_height)
            marker.apply_translation([meter * (100 * scale if scale == 1.0 else 1.0 * scale), 0, marker_height/2])

            # Color code: every 5m is red, others blue
            color = [255, 0, 0, 255] if meter % 5 == 0 else [0, 0, 255, 255]
            marker.visual.face_colors = color
            meshes.append(marker)

        # Base line
        base_length = 10 * (100 * scale if scale == 1.0 else 1.0 * scale)
        base = trimesh.creation.cylinder(radius=0.5 * scale if scale == 1.0 else 0.005 * scale,
                                       height=base_length)
        # Rotate to lie flat
        import numpy as np
        base.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2, [0, 1, 0]))
        base.apply_translation([base_length/2, 0, 1 * scale if scale == 1.0 else 0.01 * scale])
        base.visual.face_colors = [128, 128, 128, 255]  # Gray
        meshes.append(base)

        combined = trimesh.util.concatenate(meshes)
        scale_name = "cm" if scale == 1.0 else f"{int(scale)}x"
        filename = f"ruler_{scale_name}.obj"
        combined.export(filename)
        print(f"   Ruler: {filename} (10-meter ruler with 1m markers)")

if __name__ == "__main__":
    create_scale_reference_objects()
    create_measurement_rulers()

    print(f"\n=== SCALE CALIBRATION FILES CREATED ===")
    print(f"Reference objects (door, human, car, room, table):")
    print(f"  - scale_reference_100x.obj")
    print(f"  - scale_reference_500x.obj")
    print(f"  - scale_reference_1000x.obj")
    print(f"  - scale_reference_cm.obj")
    print(f"")
    print(f"Measurement rulers (10m with 1m marks):")
    print(f"  - ruler_100x.obj")
    print(f"  - ruler_1000x.obj")
    print(f"  - ruler_cm.obj")
    print(f"")
    print(f"IMPORT THESE TO FIND THE RIGHT SCALE:")
    print(f"1. Import your 12m x 7m wall geometry")
    print(f"2. Import each scale_reference_*.obj file")
    print(f"3. See which room outline matches your walls")
    print(f"4. That tells you the correct scale factor!")