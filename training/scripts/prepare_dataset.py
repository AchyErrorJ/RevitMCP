# prepare_dataset.py
# Prepare images for LoRA training
#
# This script:
# 1. Scans raw image folders
# 2. Resizes/crops to training resolution
# 3. Auto-generates captions using BLIP
# 4. Creates metadata JSON
# 5. Outputs processed dataset ready for training

import os
import json
import hashlib
from pathlib import Path
from PIL import Image
from typing import Optional, List, Dict
import argparse

# Configuration
RAW_DIR = Path(__file__).parent.parent / "data" / "raw"
PROCESSED_DIR = Path(__file__).parent.parent / "data" / "processed"
METADATA_DIR = Path(__file__).parent.parent / "data" / "metadata"

TARGET_RESOLUTION = 1024  # SDXL native
MIN_RESOLUTION = 768  # Skip images smaller than this

# Category-specific caption prefixes
CAPTION_PREFIXES = {
    "skies": "archviz sky, architectural visualization,",
    "vegetation": "archviz vegetation, architectural visualization, stylized trees and plants,",
    "people": "archviz people, architectural visualization, stylized human figures,",
    "ground": "archviz ground plane, architectural visualization,",
    "complete_scenes": "architectural visualization render,"
}

# Category-specific caption suffixes (style reinforcement)
CAPTION_SUFFIXES = {
    "skies": ", 3D render style, professional archviz",
    "vegetation": ", 3D render style, not photorealistic, professional archviz",
    "people": ", semi-transparent, architectural scale figures, professional archviz",
    "ground": ", 3D render style, soft shadows, professional archviz",
    "complete_scenes": ", 3D render style, professional quality, archviz"
}


def get_image_hash(img_path: Path) -> str:
    """Generate hash for deduplication."""
    with open(img_path, 'rb') as f:
        return hashlib.md5(f.read()).hexdigest()[:12]


def resize_image(img: Image.Image, target_size: int) -> Image.Image:
    """Resize image to target size, maintaining aspect ratio, then center crop."""
    w, h = img.size

    # Scale so smaller dimension = target_size
    if w < h:
        new_w = target_size
        new_h = int(h * target_size / w)
    else:
        new_h = target_size
        new_w = int(w * target_size / h)

    img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)

    # Center crop to square
    left = (new_w - target_size) // 2
    top = (new_h - target_size) // 2
    img = img.crop((left, top, left + target_size, top + target_size))

    return img


def auto_caption(img_path: Path, category: str) -> str:
    """
    Generate caption for image.

    For now, uses simple template-based captions.
    TODO: Integrate BLIP-2 for better auto-captioning.
    """
    prefix = CAPTION_PREFIXES.get(category, "architectural visualization,")
    suffix = CAPTION_SUFFIXES.get(category, ", professional archviz")

    # Basic caption from filename
    name = img_path.stem.replace("_", " ").replace("-", " ")

    # TODO: Use BLIP-2 here for actual image analysis
    # from transformers import Blip2Processor, Blip2ForConditionalGeneration
    # processor = Blip2Processor.from_pretrained("Salesforce/blip2-opt-2.7b")
    # model = Blip2ForConditionalGeneration.from_pretrained("Salesforce/blip2-opt-2.7b")
    # inputs = processor(images=image, return_tensors="pt")
    # generated_ids = model.generate(**inputs)
    # generated_text = processor.batch_decode(generated_ids, skip_special_tokens=True)[0]

    return f"{prefix} {name}{suffix}"


def process_category(category: str, use_blip: bool = False) -> List[Dict]:
    """Process all images in a category folder."""
    raw_path = RAW_DIR / category
    if not raw_path.exists():
        print(f"  Category folder not found: {raw_path}")
        return []

    processed = []
    seen_hashes = set()

    # Find all images
    image_files = list(raw_path.glob("*.jpg")) + list(raw_path.glob("*.png")) + list(raw_path.glob("*.jpeg"))

    print(f"  Found {len(image_files)} images in {category}")

    for img_path in image_files:
        try:
            # Check for duplicates
            img_hash = get_image_hash(img_path)
            if img_hash in seen_hashes:
                print(f"    Skipping duplicate: {img_path.name}")
                continue
            seen_hashes.add(img_hash)

            # Open and check resolution
            img = Image.open(img_path).convert("RGB")
            w, h = img.size

            if min(w, h) < MIN_RESOLUTION:
                print(f"    Skipping low-res: {img_path.name} ({w}x{h})")
                continue

            # Resize
            img_processed = resize_image(img, TARGET_RESOLUTION)

            # Generate caption
            caption = auto_caption(img_path, category)

            # Save processed image
            output_name = f"{category}_{img_hash}.png"
            output_path = PROCESSED_DIR / output_name
            img_processed.save(output_path, "PNG")

            # Save caption as .txt file (kohya format)
            caption_path = PROCESSED_DIR / f"{category}_{img_hash}.txt"
            with open(caption_path, 'w') as f:
                f.write(caption)

            # Metadata
            metadata = {
                "filename": output_name,
                "original": str(img_path),
                "category": category,
                "caption": caption,
                "original_size": [w, h],
                "hash": img_hash
            }
            processed.append(metadata)

            print(f"    Processed: {img_path.name} -> {output_name}")

        except Exception as e:
            print(f"    Error processing {img_path.name}: {e}")

    return processed


def main():
    parser = argparse.ArgumentParser(description="Prepare dataset for LoRA training")
    parser.add_argument("--categories", nargs="+",
                        default=["skies", "vegetation", "people", "ground", "complete_scenes"],
                        help="Categories to process")
    parser.add_argument("--blip", action="store_true",
                        help="Use BLIP-2 for auto-captioning (slower, better)")
    parser.add_argument("--resolution", type=int, default=1024,
                        help="Target resolution")
    args = parser.parse_args()

    global TARGET_RESOLUTION
    TARGET_RESOLUTION = args.resolution

    # Create output directories
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    METADATA_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("ArchViz Dataset Preparation")
    print("=" * 60)
    print(f"Raw data: {RAW_DIR}")
    print(f"Output: {PROCESSED_DIR}")
    print(f"Resolution: {TARGET_RESOLUTION}x{TARGET_RESOLUTION}")
    print()

    all_metadata = []

    for category in args.categories:
        print(f"\nProcessing: {category}")
        metadata = process_category(category, use_blip=args.blip)
        all_metadata.extend(metadata)

    # Save combined metadata
    metadata_path = METADATA_DIR / "dataset.json"
    with open(metadata_path, 'w') as f:
        json.dump({
            "total_images": len(all_metadata),
            "categories": {cat: len([m for m in all_metadata if m["category"] == cat])
                          for cat in args.categories},
            "resolution": TARGET_RESOLUTION,
            "images": all_metadata
        }, f, indent=2)

    print("\n" + "=" * 60)
    print(f"Dataset prepared: {len(all_metadata)} images")
    print(f"Metadata saved to: {metadata_path}")
    print("=" * 60)

    # Summary
    print("\nPer-category counts:")
    for cat in args.categories:
        count = len([m for m in all_metadata if m["category"] == cat])
        print(f"  {cat}: {count}")


if __name__ == "__main__":
    main()
