"""
Batch Enhance Textures for Unreal
=================================

Processes textures exported from Revit/Datasmith through the AI server
to create high-quality enhanced versions for VR.

Usage:
    python batch_enhance_textures.py <input_folder> <output_folder>

Example:
    python batch_enhance_textures.py ./exported_textures ./enhanced_textures
"""

import requests
import base64
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import time

AI_SERVER = "http://localhost:5000"

# Material-specific prompts for better results
MATERIAL_PROMPTS = {
    "brick": "photorealistic red brick texture, detailed mortar joints, weathered, 4K",
    "wood": "photorealistic wood grain texture, natural oak, detailed grain, 4K",
    "concrete": "photorealistic concrete texture, subtle aggregate, industrial, 4K",
    "metal": "photorealistic brushed metal texture, subtle reflections, 4K",
    "glass": "photorealistic frosted glass texture, subtle transparency, 4K",
    "stone": "photorealistic natural stone texture, granite, detailed surface, 4K",
    "stucco": "photorealistic stucco texture, mediterranean style, 4K",
    "tile": "photorealistic ceramic tile texture, clean grout lines, 4K",
    "fabric": "photorealistic fabric texture, woven pattern, soft, 4K",
    "carpet": "photorealistic carpet texture, dense pile, subtle pattern, 4K",
    "default": "photorealistic architectural material texture, detailed, 4K quality"
}


def detect_material_type(filename: str) -> str:
    """Guess material type from filename."""
    name = filename.lower()
    for mat_type in MATERIAL_PROMPTS.keys():
        if mat_type in name:
            return mat_type
    return "default"


def enhance_texture(input_path: Path, output_path: Path, prompt: str = None,
                   strength: float = 0.35, upscale: bool = True) -> bool:
    """
    Enhance a single texture through the AI server.

    Args:
        input_path: Source texture file
        output_path: Where to save enhanced texture
        prompt: AI prompt (auto-detected if None)
        strength: Enhancement strength (0.2-0.5 recommended)
        upscale: Whether to 4x upscale after enhancement

    Returns:
        True if successful
    """
    try:
        # Auto-detect material type for better prompts
        if prompt is None:
            mat_type = detect_material_type(input_path.name)
            prompt = MATERIAL_PROMPTS[mat_type]
            print(f"  Detected material: {mat_type}")

        # Upload image
        with open(input_path, 'rb') as f:
            files = {'file': f}
            resp = requests.post(f"{AI_SERVER}/api/upload_base", files=files)
            if resp.status_code != 200:
                print(f"  Upload failed: {resp.text}")
                return False

        # Enhance
        print(f"  Enhancing with prompt: {prompt[:50]}...")
        resp = requests.post(f"{AI_SERVER}/api/enhance", json={
            'prompt': prompt,
            'negative': 'blurry, low quality, distorted, artifacts',
            'strength': strength,
            'guidance': 7.5,
            'use_depth': False,  # No depth for texture enhancement
            'use_edges': True    # Preserve edges
        }, timeout=120)

        if resp.status_code != 200:
            print(f"  Enhance failed: {resp.text}")
            return False

        data = resp.json()
        if 'error' in data:
            print(f"  Error: {data['error']}")
            return False

        # Optionally upscale
        if upscale:
            print(f"  Upscaling 4x...")
            resp = requests.post(f"{AI_SERVER}/api/upscale", json={
                'upscaler': 'realesrgan',
                'prompt': prompt
            }, timeout=300)

            if resp.status_code == 200:
                data = resp.json()
            else:
                print(f"  Upscale failed, using enhanced only")

        # Save result
        if 'image' in data:
            img_bytes = base64.b64decode(data['image'])
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, 'wb') as f:
                f.write(img_bytes)
            print(f"  Saved: {output_path}")
            return True
        else:
            print(f"  No image in response")
            return False

    except Exception as e:
        print(f"  Error: {e}")
        return False


def batch_enhance(input_folder: Path, output_folder: Path,
                 strength: float = 0.35, upscale: bool = True,
                 max_workers: int = 1):
    """
    Enhance all textures in a folder.

    Args:
        input_folder: Folder with source textures
        output_folder: Where to save enhanced textures
        strength: Enhancement strength
        upscale: Whether to 4x upscale
        max_workers: Parallel workers (1 recommended for GPU)
    """
    input_folder = Path(input_folder)
    output_folder = Path(output_folder)

    # Find all image files
    extensions = {'.png', '.jpg', '.jpeg', '.tga', '.bmp'}
    textures = [f for f in input_folder.rglob('*') if f.suffix.lower() in extensions]

    if not textures:
        print(f"No textures found in {input_folder}")
        return

    print(f"Found {len(textures)} textures to enhance")
    print(f"Output folder: {output_folder}")
    print(f"Settings: strength={strength}, upscale={upscale}")
    print("-" * 50)

    # Check server is running
    try:
        requests.get(f"{AI_SERVER}/", timeout=5)
    except:
        print(f"ERROR: AI server not running at {AI_SERVER}")
        print("Start it with: python render_server.py")
        return

    success = 0
    failed = 0
    start_time = time.time()

    for i, tex_path in enumerate(textures):
        # Preserve folder structure
        rel_path = tex_path.relative_to(input_folder)
        out_path = output_folder / rel_path.with_stem(rel_path.stem + "_enhanced")

        print(f"\n[{i+1}/{len(textures)}] {tex_path.name}")

        if enhance_texture(tex_path, out_path, strength=strength, upscale=upscale):
            success += 1
        else:
            failed += 1

    elapsed = time.time() - start_time
    print("\n" + "=" * 50)
    print(f"Complete: {success} succeeded, {failed} failed")
    print(f"Time: {elapsed/60:.1f} minutes ({elapsed/len(textures):.1f}s per texture)")
    print(f"Output: {output_folder}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__)
        print("\nExample usage:")
        print("  python batch_enhance_textures.py ./textures ./enhanced")
        sys.exit(1)

    input_dir = Path(sys.argv[1])
    output_dir = Path(sys.argv[2])

    if not input_dir.exists():
        print(f"Input folder not found: {input_dir}")
        sys.exit(1)

    batch_enhance(input_dir, output_dir)
