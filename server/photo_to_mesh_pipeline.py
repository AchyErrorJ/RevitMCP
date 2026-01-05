"""
Complete Photo-to-Mesh Pipeline
Integrates LM Studio photo analysis with Open3D mesh generation
"""

import asyncio
import base64
from pathlib import Path
from mesh_generator import PhotoToMeshGenerator
from photo_to_family_processor import PhotoToFamilyProcessor

class PhotoToMeshPipeline:
    """Complete pipeline from photo to Unreal Engine mesh"""

    def __init__(self):
        self.photo_processor = PhotoToFamilyProcessor()
        self.mesh_generator = PhotoToMeshGenerator()

    async def process_photo_to_mesh(self,
                                    image_data: str,
                                    object_name: str = "generated_object",
                                    output_dir: str = "./generated_meshes") -> dict:
        """
        Complete pipeline: Photo → Analysis → 3D Mesh → Unreal Asset

        Args:
            image_data: Base64 encoded image data
            object_name: Name for the output files
            output_dir: Directory to save generated meshes

        Returns:
            Result dictionary with mesh file paths and analysis data
        """

        print(f"\n🎬 Starting Photo-to-Mesh Pipeline")
        print(f"📁 Output directory: {output_dir}")
        print("=" * 60)

        # Ensure output directory exists
        Path(output_dir).mkdir(exist_ok=True)

        try:
            # Step 1: Analyze photo with LM Studio
            print("📸 Step 1: Analyzing photo with AI...")

            # Prepare image for analysis
            images = [{"data": image_data, "view": "main"}]

            # Run photo analysis
            analysis = await asyncio.create_task(
                asyncio.to_thread(self.photo_processor.analyze_photos, images)
            )

            print(f"🎯 Detected: {analysis.get('object_type', 'unknown')}")
            print(f"📐 Shape: {analysis.get('shape_type', 'simple')}")

            # Step 2: Extract dimensions
            print("\n📏 Step 2: Processing dimensions...")
            dimensions = self.photo_processor.estimate_dimensions(analysis)

            print(f"💡 Estimated dimensions: {dimensions}")

            # Step 3: Generate 3D mesh
            print("\n🎲 Step 3: Generating 3D mesh...")

            mesh_input = {
                "object_type": analysis.get("object_type", "generic"),
                "shape_type": analysis.get("shape_type", "simple"),
                "dimensions": dimensions
            }

            mesh = self.mesh_generator.generate_mesh_from_analysis(mesh_input)

            # Step 4: Save multiple formats for Unreal
            print("\n💾 Step 4: Exporting for Unreal Engine...")

            file_paths = {}
            formats = ["obj", "ply"]  # Common Unreal-compatible formats

            for fmt in formats:
                filepath = Path(output_dir) / f"{object_name}.{fmt}"
                full_path = self.mesh_generator.save_for_unreal(mesh, str(filepath.with_suffix("")), fmt)
                file_paths[fmt] = full_path

            # Step 5: Generate metadata for Unreal import
            metadata = self.generate_unreal_metadata(analysis, dimensions, object_name)
            metadata_path = Path(output_dir) / f"{object_name}_metadata.json"

            with open(metadata_path, 'w') as f:
                import json
                json.dump(metadata, f, indent=2)

            print(f"📋 Metadata saved: {metadata_path}")

            # Return complete result
            result = {
                "status": "success",
                "object_name": object_name,
                "analysis": analysis,
                "dimensions": dimensions,
                "mesh_files": file_paths,
                "metadata_file": str(metadata_path),
                "unreal_import_ready": True
            }

            print("\n🎉 Pipeline Complete!")
            print(f"✅ Generated files in: {output_dir}")
            for fmt, path in file_paths.items():
                print(f"   📄 {fmt.upper()}: {Path(path).name}")

            return result

        except Exception as e:
            print(f"❌ Pipeline failed: {str(e)}")
            return {
                "status": "error",
                "message": str(e),
                "object_name": object_name
            }

    def generate_unreal_metadata(self, analysis: dict, dimensions: dict, object_name: str) -> dict:
        """Generate metadata for Unreal Engine import"""

        # Convert dimensions to Unreal units (cm)
        unreal_dimensions = {}
        for key, value in dimensions.items():
            if isinstance(value, (int, float)):
                unreal_dimensions[key] = value * 30.48  # feet to cm

        return {
            "unreal_import_settings": {
                "scale_factor": 1.0,  # Already scaled to meters in mesh
                "import_as_static_mesh": True,
                "generate_lightmap_uvs": True,
                "auto_generate_collision": True
            },
            "object_info": {
                "name": object_name,
                "type": analysis.get("object_type", "generic"),
                "category": analysis.get("category", "Props"),
                "original_dimensions_feet": dimensions,
                "unreal_dimensions_cm": unreal_dimensions,
                "generated_from": "photo_analysis",
                "ai_confidence": analysis.get("confidence", 0.8)
            },
            "recommended_materials": self.suggest_unreal_materials(analysis.get("object_type", "generic")),
            "usage_notes": [
                "Import scale is set to meters - no additional scaling needed",
                "Collision mesh will be auto-generated",
                "Consider adding custom materials for better realism",
                f"Original analysis detected: {analysis.get('object_type', 'unknown')} furniture"
            ]
        }

    def suggest_unreal_materials(self, object_type: str) -> list:
        """Suggest appropriate materials for Unreal Engine"""

        material_suggestions = {
            "table": ["Wood/Oak", "Wood/Walnut", "Metal/Steel", "Glass/Clear"],
            "chair": ["Wood/Pine", "Fabric/Leather", "Metal/Aluminum", "Plastic/Matte"],
            "desk": ["Wood/Mahogany", "Metal/BlackSteel", "Glass/Frosted"],
            "cabinet": ["Wood/Cherry", "Paint/White", "Metal/Handles"],
            "generic": ["Material/DefaultMaterial", "Wood/Generic", "Metal/Generic"]
        }

        return material_suggestions.get(object_type.lower(), material_suggestions["generic"])


# Example usage and test function
async def test_pipeline():
    """Test the complete pipeline with a sample image"""

    pipeline = PhotoToMeshPipeline()

    # For testing - you would replace this with actual image data
    # sample_image_data = "data:image/png;base64,..."

    print("🧪 To test the pipeline:")
    print("1. pip install -r requirements-mesh.txt")
    print("2. Have LM Studio running on localhost:1234")
    print("3. Call pipeline.process_photo_to_mesh(image_data, 'my_table')")
    print("\n📁 Generated files will be saved to './generated_meshes/'")
    print("📦 Import the .obj files directly into Unreal Engine!")


if __name__ == "__main__":
    asyncio.run(test_pipeline())