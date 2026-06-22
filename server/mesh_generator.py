"""
3D Mesh Generation from Photo Analysis using Trimesh
Converts photo analysis output to Unreal Engine compatible assets
"""

import trimesh
import numpy as np
from typing import Dict, List, Tuple
import json

class PhotoToMeshGenerator:
    """Generate 3D meshes from photo analysis using Open3D"""

    def __init__(self):
        self.meshes = []
        self.materials = {}

    def create_box_mesh(self, width: float, height: float, depth: float, center: Tuple[float, float, float] = (0, 0, 0)) -> o3d.geometry.TriangleMesh:
        """Create a box mesh with specified dimensions"""
        mesh = o3d.geometry.TriangleMesh.create_box(width=width, height=height, depth=depth)

        # Center the mesh at specified position
        mesh.translate([center[0] - width/2, center[1] - height/2, center[2] - depth/2])

        # Add some basic coloring
        mesh.paint_uniform_color([0.7, 0.7, 0.9])  # Light blue-gray
        mesh.compute_vertex_normals()

        return mesh

    def create_cylinder_mesh(self, radius: float, height: float, center: Tuple[float, float, float] = (0, 0, 0)) -> o3d.geometry.TriangleMesh:
        """Create a cylinder mesh (useful for table legs, posts, etc.)"""
        mesh = o3d.geometry.TriangleMesh.create_cylinder(radius=radius, height=height)

        # Center the mesh
        mesh.translate([center[0], center[1], center[2] - height/2])

        # Add coloring
        mesh.paint_uniform_color([0.6, 0.4, 0.2])  # Brown wood color
        mesh.compute_vertex_normals()

        return mesh

    def generate_table_mesh(self, analysis: Dict) -> o3d.geometry.TriangleMesh:
        """Generate a table mesh from photo analysis"""

        # Extract dimensions (convert to meters, assuming input is in feet)
        width = analysis.get("Width", 4.0) * 0.3048  # feet to meters
        depth = analysis.get("Depth", 2.4) * 0.3048
        height = analysis.get("Height", 1.8) * 0.3048

        # Table parameters
        top_thickness = 0.05  # 5cm thick tabletop
        leg_radius = 0.04     # 4cm radius legs
        leg_height = height - top_thickness

        print(f"📐 Creating table: {width:.2f}m x {depth:.2f}m x {height:.2f}m")

        combined_mesh = o3d.geometry.TriangleMesh()

        # 1. Create tabletop
        tabletop = self.create_box_mesh(
            width=width,
            height=top_thickness,
            depth=depth,
            center=(0, height - top_thickness/2, 0)
        )
        tabletop.paint_uniform_color([0.8, 0.6, 0.4])  # Wood color
        combined_mesh += tabletop

        # 2. Create 4 table legs
        leg_positions = [
            # Corner positions (slightly inset)
            ( width/2 - 0.1,  0, -depth/2 + 0.1),   # Front-right
            (-width/2 + 0.1,  0, -depth/2 + 0.1),   # Front-left
            ( width/2 - 0.1,  0,  depth/2 - 0.1),   # Back-right
            (-width/2 + 0.1,  0,  depth/2 - 0.1),   # Back-left
        ]

        for i, pos in enumerate(leg_positions):
            leg = self.create_cylinder_mesh(
                radius=leg_radius,
                height=leg_height,
                center=(pos[0], leg_height/2, pos[2])
            )
            combined_mesh += leg
            print(f"   🦵 Added leg {i+1} at {pos}")

        print("   ✅ Table mesh generated successfully")
        return combined_mesh

    def generate_chair_mesh(self, analysis: Dict) -> o3d.geometry.TriangleMesh:
        """Generate a chair mesh from photo analysis"""

        width = analysis.get("Width", 1.5) * 0.3048
        depth = analysis.get("Depth", 1.5) * 0.3048
        height = analysis.get("Height", 3.0) * 0.3048

        seat_height = height * 0.45  # Seat at ~45% of total height
        back_height = height - seat_height

        combined_mesh = o3d.geometry.TriangleMesh()

        # Seat
        seat = self.create_box_mesh(width, 0.05, depth, (0, seat_height, 0))
        seat.paint_uniform_color([0.3, 0.3, 0.8])  # Blue seat
        combined_mesh += seat

        # Backrest
        backrest = self.create_box_mesh(width, back_height, 0.05, (0, seat_height + back_height/2, depth/2 - 0.025))
        backrest.paint_uniform_color([0.3, 0.3, 0.8])
        combined_mesh += backrest

        # 4 legs
        leg_positions = [
            ( width/2 - 0.05, 0, -depth/2 + 0.05),
            (-width/2 + 0.05, 0, -depth/2 + 0.05),
            ( width/2 - 0.05, 0,  depth/2 - 0.05),
            (-width/2 + 0.05, 0,  depth/2 - 0.05),
        ]

        for pos in leg_positions:
            leg = self.create_cylinder_mesh(0.025, seat_height, (pos[0], seat_height/2, pos[2]))
            combined_mesh += leg

        return combined_mesh

    def generate_generic_box(self, analysis: Dict) -> o3d.geometry.TriangleMesh:
        """Generate a generic box for unknown objects"""

        width = analysis.get("Width", 1.0) * 0.3048
        depth = analysis.get("Depth", 1.0) * 0.3048
        height = analysis.get("Height", 1.0) * 0.3048

        mesh = self.create_box_mesh(width, height, depth, (0, height/2, 0))
        mesh.paint_uniform_color([0.5, 0.5, 0.5])  # Gray
        return mesh

    def generate_mesh_from_analysis(self, photo_analysis: Dict) -> o3d.geometry.TriangleMesh:
        """Main method - generate mesh from photo analysis output"""

        object_type = photo_analysis.get("object_type", "generic").lower()
        dimensions = photo_analysis.get("dimensions", {})

        print(f"🎯 Generating mesh for: {object_type}")
        print(f"📏 Dimensions: {dimensions}")

        if object_type in ["table", "desk", "counter"]:
            return self.generate_table_mesh(dimensions)
        elif object_type in ["chair", "stool", "seat"]:
            return self.generate_chair_mesh(dimensions)
        else:
            print(f"⚠️ Unknown object type '{object_type}', creating generic box")
            return self.generate_generic_box(dimensions)

    def save_for_unreal(self, mesh: o3d.geometry.TriangleMesh, filename: str, format: str = "obj"):
        """Save mesh in Unreal Engine compatible format"""

        if format.lower() == "obj":
            filepath = f"{filename}.obj"
            success = o3d.io.write_triangle_mesh(filepath, mesh)

        elif format.lower() == "ply":
            filepath = f"{filename}.ply"
            success = o3d.io.write_triangle_mesh(filepath, mesh)

        elif format.lower() == "stl":
            filepath = f"{filename}.stl"
            success = o3d.io.write_triangle_mesh(filepath, mesh)

        else:
            raise ValueError(f"Unsupported format: {format}")

        if success:
            print(f"💾 Saved mesh: {filepath}")
            return filepath
        else:
            raise Exception(f"Failed to save mesh: {filepath}")

    def visualize_mesh(self, mesh: o3d.geometry.TriangleMesh):
        """Visualize the generated mesh"""
        print("👁️ Opening 3D visualization...")
        o3d.visualization.draw_geometries([mesh])


# Example usage and testing
if __name__ == "__main__":

    # Example photo analysis output (similar to your LM Studio output)
    sample_analysis = {
        "object_type": "table",
        "category": "Furniture",
        "shape_type": "compound",
        "dimensions": {
            "Width": 4.0,   # feet
            "Height": 1.8,  # feet
            "Depth": 2.4    # feet
        }
    }

    # Generate mesh
    generator = PhotoToMeshGenerator()
    mesh = generator.generate_mesh_from_analysis(sample_analysis)

    # Save for Unreal Engine
    output_file = "generated_table"
    generator.save_for_unreal(mesh, output_file, "obj")

    # Visualize (optional - opens 3D viewer)
    generator.visualize_mesh(mesh)

    print("🎉 Mesh generation complete!")