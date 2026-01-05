"""
Clean LM Studio to Mesh Pipeline (no Unicode issues)
"""

import asyncio
import base64
import json
from simple_mesh_generator import SimplePhotoMeshGenerator
from photo_to_family_processor import PhotoToFamilyProcessor

async def lmstudio_to_mesh():
    """Complete LM Studio analysis to mesh generation"""

    print("=== LM STUDIO TO MESH PIPELINE ===")

    # Initialize
    photo_processor = PhotoToFamilyProcessor()
    mesh_generator = SimplePhotoMeshGenerator()

    # Test image (replace with your actual image data)
    test_image = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
    images = [{"data": test_image, "view": "main"}]

    try:
        print("1. Connecting to LM Studio...")

        # Get real analysis from LM Studio
        analysis = await asyncio.to_thread(
            photo_processor.analyze_photos,
            images
        )

        print("2. LM Studio Analysis Complete!")
        print(f"   Object: {analysis.get('object_type', 'unknown')}")
        print(f"   Shape: {analysis.get('shape_type', 'unknown')}")

        # Get dimensions
        dimensions = photo_processor.estimate_dimensions(analysis)
        print("3. Estimated Dimensions:")
        for key, value in dimensions.items():
            print(f"   {key}: {value:.1f} feet")

        # Generate mesh from REAL LM Studio analysis
        print("4. Generating mesh from AI analysis...")
        mesh_input = {
            "object_type": analysis.get("object_type", "table"),
            "dimensions": dimensions
        }

        mesh = mesh_generator.generate_mesh_from_analysis(mesh_input)

        # Save
        output_file = "lmstudio_real_analysis.obj"
        mesh_generator.save_for_unreal(mesh, output_file.replace('.obj', ''), "obj")

        print(f"5. SUCCESS! Generated: {output_file}")
        print(f"   Based on LM Studio detection: {analysis.get('object_type')}")

        # Save analysis details
        result = {
            "lmstudio_analysis": analysis,
            "dimensions": dimensions,
            "mesh_file": output_file
        }

        with open("lmstudio_real_analysis.json", 'w') as f:
            json.dump(result, f, indent=2)

        print("6. Analysis saved to: lmstudio_real_analysis.json")
        print("\nPIPELINE COMPLETE!")
        print("Import lmstudio_real_analysis.obj into Unreal!")

        return result

    except Exception as e:
        print(f"Error: {e}")
        return {"error": str(e)}

if __name__ == "__main__":
    result = asyncio.run(lmstudio_to_mesh())

    if "error" not in result:
        print(f"\nFINAL: Successfully generated mesh from LM Studio analysis")
        print(f"Object detected: {result['lmstudio_analysis'].get('object_type')}")
    else:
        print(f"Failed: {result['error']}")