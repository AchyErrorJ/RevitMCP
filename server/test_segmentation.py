# Quick test for AI segmentation
import sys
print("Python:", sys.version)

# Check transformers
try:
    import transformers
    print("transformers:", transformers.__version__)
except ImportError as e:
    print("transformers NOT installed:", e)

# Check torch
try:
    import torch
    print("torch:", torch.__version__)
    print("CUDA available:", torch.cuda.is_available())
    if torch.cuda.is_available():
        print("GPU:", torch.cuda.get_device_name(0))
except ImportError as e:
    print("torch NOT installed:", e)

# Check PIL
try:
    from PIL import Image
    print("PIL: OK")
except ImportError as e:
    print("PIL NOT installed:", e)

# Test our segmentation module
print("\n--- Testing ai_segmentation module ---")
try:
    from ai_segmentation import segment_image, segment_heuristic
    print("ai_segmentation: imported OK")

    # Load test image
    from pathlib import Path
    test_path = Path(r"C:\Users\jerro\Desktop\channel_test\base.png")

    if test_path.exists():
        img = Image.open(test_path)
        print(f"Test image: {img.size}")

        # Test heuristic (always works)
        print("\nTesting heuristic method...")
        for target in ["sky", "building", "ground"]:
            mask = segment_heuristic(img, target)
            coverage = mask.mean() / 255 * 100
            print(f"  {target}: {coverage:.1f}% coverage")

        # Test full method (may use AI)
        print("\nTesting auto method (will try OneFormer/SAM)...")
        mask, method = segment_image(img, "sky", method="auto", feather=5)
        if mask is not None:
            coverage = mask.mean() / 255 * 100
            print(f"  sky: {coverage:.1f}% coverage (method: {method})")
        else:
            print(f"  sky: FAILED (method: {method})")

    else:
        print(f"Test image not found: {test_path}")

except Exception as e:
    import traceback
    print("ERROR:", e)
    traceback.print_exc()

print("\n--- Done ---")
