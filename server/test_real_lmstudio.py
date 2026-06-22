"""
Test photo-to-mesh pipeline with REAL LM Studio analysis
"""

import asyncio
import base64
import json
from pathlib import Path
from simple_mesh_generator import SimplePhotoMeshGenerator
from photo_to_family_processor import PhotoToFamilyProcessor

async def test_with_real_lmstudio():
    """Test the complete pipeline with real LM Studio vision analysis"""

    print("=== REAL LM STUDIO PHOTO-TO-MESH TEST ===")
    print("Setting up LM Studio connection...")

    # Initialize processors
    try:
        photo_processor = PhotoToFamilyProcessor()
        mesh_generator = SimplePhotoMeshGenerator()

        # For testing, let's use a simple base64 encoded test image
        # In practice, you'd load your actual table image here
        print("\nNote: For this test, we'll simulate the image input.")
        print("To use your actual table image:")
        print("1. Save your table image as 'table_test.jpg'")
        print("2. We'll load and process it through LM Studio")

        # Simulate the image data (you would load real image here)
        test_image_b64 = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="

        print("\n1. Testing LM Studio connection...")
        print("   LM Studio should be running on http://localhost:1234")

        # Prepare image data for LM Studio
        images = [{"data": test_image_b64, "view": "main"}]

        print("\n2. Sending to LM Studio for analysis...")

        try:
            # Run actual photo analysis with LM Studio
            analysis = await asyncio.to_thread(
                photo_processor.analyze_photos,
                images
            )

            print(f"\n3. ✅ LM Studio Analysis Results:")
            print(f"   Object Type: {analysis.get('object_type', 'unknown')}")
            print(f"   Shape Type: {analysis.get('shape_type', 'unknown')}")
            print(f"   Confidence: {analysis.get('confidence', 0)}")

            # Get dimensions from analysis
            dimensions = photo_processor.estimate_dimensions(analysis)
            print(f"\n4. 📏 Estimated Dimensions:")
            for dim, value in dimensions.items():
                print(f"   {dim}: {value:.1f} feet")

            print(f"\n5. 🎲 Generating 3D mesh from LM Studio analysis...")

            # Create mesh using REAL analysis data
            mesh_input = {
                "object_type": analysis.get("object_type", "table"),
                "dimensions": dimensions
            }

            mesh = mesh_generator.generate_mesh_from_analysis(mesh_input)

            # Save with descriptive name
            output_file = f"lmstudio_analyzed_{analysis.get('object_type', 'object')}.obj"
            filepath = mesh_generator.save_for_unreal(mesh, output_file.replace('.obj', ''), "obj")

            print(f"\n6. ✅ SUCCESS! Generated from real LM Studio analysis:")
            print(f"   File: {output_file}")
            print(f"   Based on AI detection: {analysis.get('object_type', 'unknown')}")
            print(f"   AI estimated size: {dimensions}")

            # Create detailed metadata
            metadata = {
                "pipeline": "Real LM Studio Photo Analysis → 3D Mesh",
                "lmstudio_analysis": analysis,
                "estimated_dimensions": dimensions,
                "generated_mesh": output_file,
                "notes": [
                    "Generated using actual AI vision analysis",
                    "LM Studio processed the image and detected object type",
                    "Dimensions estimated by AI based on visual proportions",
                    "Mesh created automatically from AI results"
                ]
            }

            metadata_file = output_file.replace('.obj', '_metadata.json')
            with open(metadata_file, 'w') as f:
                json.dump(metadata, f, indent=2)

            print(f"\n🎉 REAL LM STUDIO PIPELINE COMPLETE!")
            print(f"📁 Files created: {output_file}, {metadata_file}")

            return {
                "status": "success",
                "analysis": analysis,
                "dimensions": dimensions,
                "mesh_file": output_file,
                "metadata": metadata
            }

        except Exception as e:
            print(f"\n❌ LM Studio connection failed: {e}")
            print("\n🔧 Troubleshooting:")
            print("   1. Is LM Studio running on localhost:1234?")
            print("   2. Is a vision model loaded?")
            print("   3. Try: curl http://localhost:1234/v1/models")

            return {"status": "error", "message": str(e)}

    except ImportError as e:
        print(f"❌ Import error: {e}")
        print("Make sure all dependencies are installed")
        return {"status": "error", "message": f"Import failed: {e}"}

async def test_with_actual_image(image_path: str):
    """Test with an actual image file"""

    print(f"=== TESTING WITH REAL IMAGE: {image_path} ===")

    try:
        # Load and encode image
        with open(image_path, 'rb') as f:
            image_data = f.read()
            image_b64 = base64.b64encode(image_data).decode('utf-8')
            image_data_uri = f"data:image/jpeg;base64,{image_b64}"

        print(f"📸 Loaded image: {Path(image_path).name} ({len(image_data)} bytes)")

        # Initialize processors
        photo_processor = PhotoToFamilyProcessor()
        mesh_generator = SimplePhotoMeshGenerator()

        # Prepare for LM Studio
        images = [{"data": image_data_uri, "view": "main"}]

        print("🔍 Analyzing with LM Studio...")
        analysis = await asyncio.to_thread(photo_processor.analyze_photos, images)

        print(f"🎯 Detected: {analysis.get('object_type', 'unknown')}")

        # Generate mesh from real analysis
        dimensions = photo_processor.estimate_dimensions(analysis)
        mesh_input = {
            "object_type": analysis.get("object_type", "generic"),
            "dimensions": dimensions
        }

        mesh = mesh_generator.generate_mesh_from_analysis(mesh_input)

        # Save with timestamp
        import datetime
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = f"real_image_analysis_{timestamp}.obj"
        filepath = mesh_generator.save_for_unreal(mesh, output_file.replace('.obj', ''), "obj")

        print(f"✅ Created mesh from your image: {output_file}")

        return {"status": "success", "file": output_file, "analysis": analysis}

    except Exception as e:
        print(f"❌ Failed: {e}")
        return {"status": "error", "message": str(e)}

if __name__ == "__main__":
    print("Testing photo-to-mesh with REAL LM Studio...")

    # Test connection first
    result = asyncio.run(test_with_real_lmstudio())

    # If you have an actual image file, uncomment and modify this:
    # result = asyncio.run(test_with_actual_image("path/to/your/table_image.jpg"))

    print(f"\nFinal result: {result}")