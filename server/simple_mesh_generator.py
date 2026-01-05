"""
Simple 3D Mesh Generation using Trimesh (Python 3.13 compatible)
Converts photo analysis output to Unreal Engine compatible assets
"""

import trimesh
import numpy as np
from typing import Dict, List, Tuple
import json
from pathlib import Path

class SimplePhotoMeshGenerator:
    """Generate 3D meshes from photo analysis using Trimesh"""

    def __init__(self):
        self.scene = trimesh.Scene()

    def create_box_mesh(self, width: float, height: float, depth: float,
                        center: Tuple[float, float, float] = (0, 0, 0),
                        color: Tuple[float, float, float] = (0.7, 0.7, 0.9)) -> trimesh.Trimesh:
        """Create a box mesh with specified dimensions"""

        # Create box centered at origin
        box = trimesh.creation.box(extents=[width, height, depth])

        # Translate to desired center
        box.apply_translation(center)

        # Set color
        box.visual.face_colors = [int(c * 255) for c in color] + [255]  # RGBA

        return box

    def create_cylinder_mesh(self, radius: float, height: float,
                            center: Tuple[float, float, float] = (0, 0, 0),
                            color: Tuple[float, float, float] = (0.6, 0.4, 0.2)) -> trimesh.Trimesh:
        """Create a cylinder mesh"""

        # Create cylinder
        cylinder = trimesh.creation.cylinder(radius=radius, height=height)

        # Translate to desired center
        cylinder.apply_translation(center)

        # Set color (wood brown)
        cylinder.visual.face_colors = [int(c * 255) for c in color] + [255]

        return cylinder

    def generate_table_mesh(self, analysis: Dict) -> trimesh.Trimesh:
        """Generate a table mesh from photo analysis using Z-up coordinate system for Unreal Engine"""

        # Extract dimensions and use correct scale for your project (cm or 100x)
        unreal_scale = 100.0  # Use 100x scale (matches your wall geometry)

        # Base dimensions in meters (convert from feet if needed)
        base_width = analysis.get("Width", 4.0) * 0.3048  # feet to meters
        base_depth = analysis.get("Depth", 2.4) * 0.3048
        base_height = analysis.get("Height", 2.5) * 0.3048

        # Scale up for Unreal Engine
        width = base_width * unreal_scale    # X dimension
        depth = base_depth * unreal_scale    # Y dimension
        height = base_height * unreal_scale  # Z dimension (up)

        # Table parameters (scaled for Unreal)
        top_thickness = 0.04 * unreal_scale   # 4cm thick tabletop
        leg_radius = 0.025 * unreal_scale     # 2.5cm radius legs
        leg_height = height - top_thickness

        print(f"Creating table for Unreal Engine:")
        print(f"  Dimensions: {width:.0f} x {depth:.0f} x {height:.0f} units")
        print(f"  Real size: {base_width:.1f}m x {base_depth:.1f}m x {base_height:.1f}m")

        meshes = []

        # 1. Create tabletop using Z-up coordinate system (flat on XY plane)
        tabletop = self.create_box_mesh(
            width=width,           # X dimension (left/right)
            height=depth,          # Y dimension (forward/back)
            depth=top_thickness,   # Z dimension (thickness - thin in vertical)
            center=(0, 0, height - top_thickness/2),  # Position at table height (Z-up)
            color=(0.8, 0.6, 0.4)  # Wood color
        )
        meshes.append(tabletop)

        # 2. Create 4 table legs using Z-up positioning (Z is vertical)
        leg_inset = 0.1 * unreal_scale  # 10cm inset from edges
        leg_positions = [
            # Corner positions (X, Y, Z) - Z is leg center height
            ( width/2 - leg_inset,  depth/2 - leg_inset, leg_height/2),  # Front-right (+X, +Y)
            (-width/2 + leg_inset,  depth/2 - leg_inset, leg_height/2),  # Front-left (-X, +Y)
            ( width/2 - leg_inset, -depth/2 + leg_inset, leg_height/2),  # Back-right (+X, -Y)
            (-width/2 + leg_inset, -depth/2 + leg_inset, leg_height/2),  # Back-left (-X, -Y)
        ]

        for i, pos in enumerate(leg_positions):
            leg = self.create_cylinder_mesh(
                radius=leg_radius,
                height=leg_height,
                center=pos,
                color=(0.6, 0.4, 0.2)  # Dark wood
            )
            meshes.append(leg)
            print(f"   Leg {i+1}: ({pos[0]:.0f}, {pos[1]:.0f}, {pos[2]:.0f})")

        # Combine all meshes
        combined = trimesh.util.concatenate(meshes)
        print("   Table mesh generated successfully")

        return combined

    def generate_chair_mesh(self, analysis: Dict) -> trimesh.Trimesh:
        """Generate a chair mesh from photo analysis"""

        width = analysis.get("Width", 1.5) * 0.3048
        depth = analysis.get("Depth", 1.5) * 0.3048
        height = analysis.get("Height", 3.0) * 0.3048

        seat_height = height * 0.45  # Seat at ~45% of total height
        back_height = height - seat_height
        seat_thickness = 0.05

        meshes = []

        # Seat
        seat = self.create_box_mesh(
            width, seat_thickness, depth,
            (0, seat_height, 0),
            color=(0.3, 0.3, 0.8)  # Blue
        )
        meshes.append(seat)

        # Backrest
        backrest = self.create_box_mesh(
            width, back_height, 0.05,
            (0, seat_height + back_height/2, depth/2 - 0.025),
            color=(0.3, 0.3, 0.8)
        )
        meshes.append(backrest)

        # 4 legs
        leg_positions = [
            ( width/2 - 0.05, seat_height/2, -depth/2 + 0.05),
            (-width/2 + 0.05, seat_height/2, -depth/2 + 0.05),
            ( width/2 - 0.05, seat_height/2,  depth/2 - 0.05),
            (-width/2 + 0.05, seat_height/2,  depth/2 - 0.05),
        ]

        for pos in leg_positions:
            leg = self.create_cylinder_mesh(0.025, seat_height, pos)
            meshes.append(leg)

        return trimesh.util.concatenate(meshes)

    def generate_generic_box(self, analysis: Dict) -> trimesh.Trimesh:
        """Generate a generic box for unknown objects"""

        width = analysis.get("Width", 1.0) * 0.3048
        depth = analysis.get("Depth", 1.0) * 0.3048
        height = analysis.get("Height", 1.0) * 0.3048

        mesh = self.create_box_mesh(
            width, height, depth,
            (0, height/2, 0),
            color=(0.5, 0.5, 0.5)  # Gray
        )
        return mesh

    def generate_mesh_from_analysis(self, photo_analysis: Dict) -> trimesh.Trimesh:
        """Main method - generate mesh from photo analysis output"""

        object_type = photo_analysis.get("object_type", "generic").lower()
        dimensions = photo_analysis.get("dimensions", {})

        print(f"Generating mesh for: {object_type}")
        print(f"Dimensions: {dimensions}")

        if object_type in ["table", "desk", "counter"]:
            return self.generate_table_mesh(dimensions)
        elif object_type in ["chair", "stool", "seat"]:
            return self.generate_chair_mesh(dimensions)
        else:
            print(f"Unknown object type '{object_type}', creating generic box")
            return self.generate_generic_box(dimensions)

    def save_for_unreal(self, mesh: trimesh.Trimesh, filename: str, format: str = "obj") -> str:
        """Save mesh in Unreal Engine compatible format"""

        if format.lower() == "obj":
            filepath = f"{filename}.obj"
            mesh.export(filepath)

        elif format.lower() == "ply":
            filepath = f"{filename}.ply"
            mesh.export(filepath)

        elif format.lower() == "stl":
            filepath = f"{filename}.stl"
            mesh.export(filepath)

        elif format.lower() == "glb":
            filepath = f"{filename}.glb"
            mesh.export(filepath)

        else:
            raise ValueError(f"Unsupported format: {format}")

        print(f"Saved mesh: {filepath}")
        return filepath

    def visualize_mesh(self, mesh: trimesh.Trimesh):
        """Visualize the generated mesh"""
        print("Opening 3D visualization...")
        mesh.show()


# Quick test function
def test_table_generation():
    """Test table generation with sample data"""

    sample_analysis = {
        "object_type": "table",
        "dimensions": {
            "Width": 4.0,   # feet
            "Height": 1.8,  # feet
            "Depth": 2.4    # feet
        }
    }

    generator = SimplePhotoMeshGenerator()
    mesh = generator.generate_mesh_from_analysis(sample_analysis)

    # Save as OBJ for Unreal
    output_file = generator.save_for_unreal(mesh, "test_table", "obj")

    print(f"Test complete! Generated: {output_file}")
    print("Ready for Unreal Engine import!")

    return mesh

if __name__ == "__main__":
    test_table_generation()