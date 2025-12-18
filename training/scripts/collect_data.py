# collect_data.py
# Helper for collecting and organizing training data
#
# Features:
# - Watch a folder for new images (drag & drop workflow)
# - Categorize images interactively
# - Quick caption editing
# - Quality scoring
# - Duplicate detection

import os
import sys
import shutil
import hashlib
import json
from pathlib import Path
from PIL import Image
import argparse

SCRIPT_DIR = Path(__file__).parent
RAW_DIR = SCRIPT_DIR.parent / "data" / "raw"
METADATA_DIR = SCRIPT_DIR.parent / "data" / "metadata"

CATEGORIES = ["skies", "vegetation", "people", "ground", "complete_scenes"]

# Tracking file for already-processed images
PROCESSED_LOG = METADATA_DIR / "processed_hashes.json"


def get_image_hash(img_path: Path) -> str:
    """Generate hash for deduplication."""
    with open(img_path, 'rb') as f:
        return hashlib.md5(f.read()).hexdigest()


def load_processed_hashes() -> set:
    """Load set of already processed image hashes."""
    if PROCESSED_LOG.exists():
        with open(PROCESSED_LOG) as f:
            return set(json.load(f))
    return set()


def save_processed_hashes(hashes: set):
    """Save processed hashes."""
    METADATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(PROCESSED_LOG, 'w') as f:
        json.dump(list(hashes), f)


def show_image_info(img_path: Path):
    """Display image information."""
    try:
        img = Image.open(img_path)
        w, h = img.size
        mode = img.mode
        size_kb = img_path.stat().st_size / 1024
        print(f"\n  File: {img_path.name}")
        print(f"  Size: {w}x{h} ({mode})")
        print(f"  Disk: {size_kb:.1f} KB")

        # Quality check
        if min(w, h) < 768:
            print("  [WARNING] Low resolution - may not be suitable")
        if min(w, h) >= 1024:
            print("  [OK] Good resolution for training")

        return True
    except Exception as e:
        print(f"  [ERROR] Cannot open image: {e}")
        return False


def interactive_categorize(img_path: Path) -> str:
    """Interactively categorize an image."""
    print("\nCategories:")
    for i, cat in enumerate(CATEGORIES, 1):
        print(f"  {i}. {cat}")
    print("  s. Skip this image")
    print("  q. Quit")

    while True:
        choice = input("\nCategory [1-5/s/q]: ").strip().lower()

        if choice == 'q':
            return 'quit'
        if choice == 's':
            return 'skip'
        if choice.isdigit() and 1 <= int(choice) <= len(CATEGORIES):
            return CATEGORIES[int(choice) - 1]

        print("Invalid choice")


def interactive_caption(img_path: Path, category: str) -> str:
    """Get or edit caption for image."""
    # Default caption based on category
    defaults = {
        "skies": "archviz sky, blue gradient, soft clouds, architectural visualization, 3D render style",
        "vegetation": "archviz vegetation, stylized trees, green landscaping, architectural visualization, 3D render",
        "people": "archviz people, architectural scale figures, semi-transparent, professional visualization",
        "ground": "archviz ground plane, grass lawn, paving, soft shadows, architectural visualization",
        "complete_scenes": "architectural visualization, complete exterior render, professional archviz, 3D render style"
    }

    default = defaults.get(category, "architectural visualization, professional archviz")

    print(f"\nDefault caption: {default}")
    custom = input("Custom caption (Enter to use default): ").strip()

    return custom if custom else default


def process_inbox(inbox_dir: Path, auto_category: str = None):
    """
    Process images from an inbox folder.

    Args:
        inbox_dir: Folder to scan for new images
        auto_category: If set, auto-assign this category (no prompts)
    """
    if not inbox_dir.exists():
        print(f"Inbox not found: {inbox_dir}")
        return

    processed_hashes = load_processed_hashes()

    # Find new images
    image_files = []
    for ext in ['*.jpg', '*.jpeg', '*.png', '*.webp']:
        image_files.extend(inbox_dir.glob(ext))
        image_files.extend(inbox_dir.glob(ext.upper()))

    print(f"\nFound {len(image_files)} images in inbox")

    new_count = 0
    skip_count = 0

    for img_path in sorted(image_files):
        # Check for duplicates
        img_hash = get_image_hash(img_path)
        if img_hash in processed_hashes:
            print(f"  [SKIP] Already processed: {img_path.name}")
            skip_count += 1
            continue

        # Show info
        if not show_image_info(img_path):
            continue

        # Categorize
        if auto_category:
            category = auto_category
            print(f"  Auto-category: {category}")
        else:
            category = interactive_categorize(img_path)

            if category == 'quit':
                break
            if category == 'skip':
                skip_count += 1
                continue

        # Get caption (only in interactive mode)
        if not auto_category:
            caption = interactive_caption(img_path, category)
        else:
            caption = None  # Will be auto-generated during prepare_dataset

        # Copy to category folder
        dest_dir = RAW_DIR / category
        dest_dir.mkdir(parents=True, exist_ok=True)

        dest_path = dest_dir / f"{img_hash}_{img_path.name}"
        shutil.copy2(img_path, dest_path)

        # Save caption if provided
        if caption:
            caption_path = dest_dir / f"{img_hash}_{img_path.stem}.txt"
            with open(caption_path, 'w') as f:
                f.write(caption)

        # Mark as processed
        processed_hashes.add(img_hash)
        new_count += 1

        print(f"  [ADDED] -> {category}/{dest_path.name}")

    save_processed_hashes(processed_hashes)

    print(f"\n{'=' * 40}")
    print(f"Processed: {new_count} new, {skip_count} skipped")


def show_stats():
    """Show current dataset statistics."""
    print("\n" + "=" * 40)
    print("Dataset Statistics")
    print("=" * 40)

    total = 0
    for category in CATEGORIES:
        cat_dir = RAW_DIR / category
        if cat_dir.exists():
            images = list(cat_dir.glob("*.jpg")) + list(cat_dir.glob("*.png"))
            count = len(images)
            total += count
            status = "[OK]" if count >= 50 else "[LOW]" if count >= 20 else "[NEED MORE]"
            print(f"  {category:20s}: {count:4d} images {status}")
        else:
            print(f"  {category:20s}:    0 images [EMPTY]")

    print("-" * 40)
    print(f"  {'TOTAL':20s}: {total:4d} images")

    if total < 100:
        print("\n  [!] Need at least 100-200 images for good results")
    elif total < 300:
        print("\n  [!] Good start! 300-500 images recommended")
    else:
        print("\n  [OK] Dataset size looks good!")


def main():
    parser = argparse.ArgumentParser(description="Collect training data")
    parser.add_argument("--inbox", type=str, default=None,
                        help="Folder to scan for new images")
    parser.add_argument("--category", type=str, choices=CATEGORIES,
                        help="Auto-assign this category (no prompts)")
    parser.add_argument("--stats", action="store_true",
                        help="Show dataset statistics")
    args = parser.parse_args()

    print("=" * 40)
    print("ArchViz Training Data Collector")
    print("=" * 40)

    if args.stats:
        show_stats()
        return

    if args.inbox:
        inbox = Path(args.inbox)
    else:
        # Default inbox location
        inbox = SCRIPT_DIR.parent / "data" / "inbox"
        inbox.mkdir(parents=True, exist_ok=True)
        print(f"\nDrop images into: {inbox}")
        print("Then run this script again.\n")

    if inbox.exists():
        process_inbox(inbox, auto_category=args.category)
        show_stats()


if __name__ == "__main__":
    main()
