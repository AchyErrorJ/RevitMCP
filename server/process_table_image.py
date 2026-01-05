"""
Process the table image through the complete photo-to-mesh pipeline
"""

import asyncio
import base64
from pathlib import Path
from simple_mesh_generator import SimplePhotoMeshGenerator
from photo_to_family_processor import PhotoToFamilyProcessor

async def process_table_photo():
    """Process the table image through the complete pipeline"""

    print("=== PHOTO-TO-MESH PIPELINE ===")
    print("Processing table image...")

    # For now, let's simulate the photo analysis since we have the image
    # In a real workflow, this would come from LM Studio vision analysis
    simulated_analysis = {
        "object_type": "table",
        "category": "Furniture",
        "shape_type": "compound",
        "materials": ["wood"],
        "style": "modern_minimalist",
        "confidence": 0.85
    }

    # Estimate dimensions based on visual proportions of the table image
    # This table looks like a standard dining table
    estimated_dimensions = {
        "Width": 4.5,   # feet - reasonable dining table width
        "Height": 2.4,  # feet - standard table height (29 inches)
        "Depth": 2.8    # feet - good depth for dining
    }

    print(f"Detected: {simulated_analysis['object_type']}")
    print(f"Style: {simulated_analysis['style']}")
    print(f"Estimated dimensions: {estimated_dimensions}")

    # Generate mesh
    print("\nGenerating 3D mesh...")
    generator = SimplePhotoMeshGenerator()

    mesh_input = {
        "object_type": simulated_analysis["object_type"],
        "dimensions": estimated_dimensions
    }

    mesh = generator.generate_mesh_from_analysis(mesh_input)

    # Save in multiple formats for Unreal
    output_dir = Path("./generated_meshes")
    output_dir.mkdir(exist_ok=True)

    formats = ["obj", "ply"]
    generated_files = {}

    for fmt in formats:
        filename = output_dir / f"table_from_photo.{fmt}"
        filepath = generator.save_for_unreal(mesh, str(filename.with_suffix("")), fmt)
        generated_files[fmt] = filepath

    # Create Unreal metadata
    metadata = {
        "unreal_import_settings": {
            "scale_factor": 1.0,
            "import_as_static_mesh": True,
            "generate_lightmap_uvs": True,
            "auto_generate_collision": True,
            "material_suggestions": ["Wood/Oak", "Wood/Birch", "Wood/Pine"]
        },
        "object_info": {
            "name": "table_from_photo",
            "type": simulated_analysis["object_type"],
            "style": simulated_analysis["style"],
            "original_dimensions_feet": estimated_dimensions,
            "materials": simulated_analysis["materials"],
            "confidence": simulated_analysis["confidence"]
        },
        "usage_notes": [
            "Ready for direct import into Unreal Engine",
            "Collision mesh will be auto-generated",
            "Consider applying wood materials for realism",
            "Scale is already set to meters"
        ]
    }

    # Save metadata
    metadata_file = output_dir / "table_from_photo_metadata.json"
    with open(metadata_file, 'w') as f:
        import json
        json.dump(metadata, f, indent=2)

    print(f"\n=== PIPELINE COMPLETE ===")
    print(f"Generated files in: {output_dir}")
    for fmt, filepath in generated_files.items():
        print(f"  {fmt.upper()}: {Path(filepath).name}")
    print(f"  Metadata: {metadata_file.name}")
    print(f"\nReady for Unreal Engine import!")

    return {
        "status": "success",
        "files": generated_files,
        "metadata": metadata,
        "output_directory": str(output_dir)
    }

# Function to integrate with actual LM Studio vision analysis
async def process_with_lm_studio(image_base64: str):
    """Process image with actual LM Studio analysis"""

    print("=== FULL LM STUDIO PIPELINE ===")

    try:
        # Initialize processors
        photo_processor = PhotoToFamilyProcessor()
        mesh_generator = SimplePhotoMeshGenerator()

        # Prepare image data
        images = [{"data": image_base64, "view": "main"}]

        print("Analyzing image with LM Studio...")

        # Run actual photo analysis
        analysis = await asyncio.to_thread(
            photo_processor.analyze_photos,
            images
        )

        print(f"LM Studio detected: {analysis.get('object_type', 'unknown')}")

        # Estimate dimensions
        dimensions = photo_processor.estimate_dimensions(analysis)
        print(f"Estimated dimensions: {dimensions}")

        # Generate mesh
        mesh_input = {
            "object_type": analysis.get("object_type", "table"),
            "dimensions": dimensions
        }

        mesh = mesh_generator.generate_mesh_from_analysis(mesh_input)

        # Save results
        output_dir = Path("./generated_meshes")
        output_dir.mkdir(exist_ok=True)

        base_name = f"{analysis.get('object_type', 'object')}_from_photo"
        obj_file = mesh_generator.save_for_unreal(
            mesh,
            str(output_dir / base_name),
            "obj"
        )

        print(f"\nLM Studio pipeline complete!")
        print(f"Generated: {Path(obj_file).name}")

        return {
            "status": "success",
            "analysis": analysis,
            "dimensions": dimensions,
            "mesh_file": obj_file
        }

    except Exception as e:
        print(f"LM Studio pipeline failed: {e}")
        return {"status": "error", "message": str(e)}

if __name__ == "__main__":
    # Run the simulated analysis for now
    result = asyncio.run(process_table_photo())
    print(f"\nResult: {result['status']}")