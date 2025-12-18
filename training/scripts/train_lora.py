# train_lora.py
# Wrapper script for LoRA training
#
# This script simplifies LoRA training by:
# 1. Checking prerequisites
# 2. Setting up the environment
# 3. Running kohya_ss or diffusers training
# 4. Post-training evaluation

import os
import sys
import subprocess
import argparse
from pathlib import Path
import json

SCRIPT_DIR = Path(__file__).parent
PROJECT_ROOT = SCRIPT_DIR.parent.parent
CONFIG_DIR = SCRIPT_DIR.parent / "configs"
DATA_DIR = SCRIPT_DIR.parent / "data" / "processed"
OUTPUT_DIR = PROJECT_ROOT / "models" / "loras"


def check_prerequisites():
    """Check that required packages are installed."""
    print("Checking prerequisites...")

    required = {
        "torch": "PyTorch",
        "diffusers": "Diffusers",
        "transformers": "Transformers",
        "accelerate": "Accelerate",
        "safetensors": "Safetensors"
    }

    missing = []
    for module, name in required.items():
        try:
            __import__(module)
            print(f"  [OK] {name}")
        except ImportError:
            print(f"  [MISSING] {name}")
            missing.append(module)

    if missing:
        print(f"\nMissing packages: {', '.join(missing)}")
        print("Install with: pip install " + " ".join(missing))
        return False

    # Check CUDA
    import torch
    if torch.cuda.is_available():
        print(f"  [OK] CUDA: {torch.cuda.get_device_name(0)}")
        print(f"       VRAM: {torch.cuda.get_device_properties(0).total_memory / 1e9:.1f} GB")
    else:
        print("  [WARNING] CUDA not available - training will be very slow")

    return True


def check_dataset():
    """Verify dataset is prepared."""
    if not DATA_DIR.exists():
        print(f"Dataset directory not found: {DATA_DIR}")
        print("Run prepare_dataset.py first")
        return False, 0

    images = list(DATA_DIR.glob("*.png")) + list(DATA_DIR.glob("*.jpg"))
    captions = list(DATA_DIR.glob("*.txt"))

    print(f"Dataset: {len(images)} images, {len(captions)} captions")

    if len(images) == 0:
        print("No images found in dataset!")
        print(f"Add images to: {SCRIPT_DIR.parent / 'data' / 'raw'}")
        print("Then run: python prepare_dataset.py")
        return False, 0

    if len(images) != len(captions):
        print("Warning: Image/caption count mismatch")

    return True, len(images)


def train_with_diffusers(config_path: Path, output_name: str):
    """
    Train LoRA using diffusers library.

    This is a simplified training loop. For production, use kohya_ss.
    """
    print("\n" + "=" * 60)
    print("Starting LoRA Training (diffusers)")
    print("=" * 60)

    import torch
    from diffusers import StableDiffusionXLPipeline, AutoencoderKL
    from diffusers.utils import convert_state_dict_to_diffusers
    from peft import LoraConfig, get_peft_model

    # This is a simplified example - real training needs more code
    print("""
    NOTE: For full LoRA training, we recommend using kohya_ss:

    1. Clone kohya_ss:
       git clone https://github.com/kohya-ss/sd-scripts.git

    2. Install requirements:
       cd sd-scripts
       pip install -r requirements.txt

    3. Run training:
       accelerate launch --num_cpu_threads_per_process=2 sdxl_train_network.py \\
         --pretrained_model_name_or_path="stabilityai/stable-diffusion-xl-base-1.0" \\
         --train_data_dir="{DATA_DIR}" \\
         --output_dir="{OUTPUT_DIR}" \\
         --output_name="{output_name}" \\
         --resolution=1024 \\
         --train_batch_size=1 \\
         --learning_rate=1e-4 \\
         --max_train_epochs=15 \\
         --network_module=networks.lora \\
         --network_dim=32 \\
         --network_alpha=16 \\
         --mixed_precision=fp16 \\
         --xformers \\
         --gradient_checkpointing \\
         --cache_latents \\
         --sdxl

    Or use the GUI:
       python kohya_gui.py
    """.format(DATA_DIR=DATA_DIR, OUTPUT_DIR=OUTPUT_DIR, output_name=output_name))


def train_with_kohya(config_path: Path):
    """Run training using kohya_ss."""
    # Check if kohya is available
    kohya_path = Path.home() / "sd-scripts"

    if not kohya_path.exists():
        print(f"kohya_ss not found at {kohya_path}")
        print("Clone it with: git clone https://github.com/kohya-ss/sd-scripts.git ~/sd-scripts")
        return False

    # Build command
    cmd = [
        sys.executable, "-m", "accelerate", "launch",
        "--num_cpu_threads_per_process=2",
        str(kohya_path / "sdxl_train_network.py"),
        f"--config_file={config_path}"
    ]

    print(f"Running: {' '.join(cmd)}")

    try:
        subprocess.run(cmd, check=True)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Training failed: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Train ArchViz LoRA")
    parser.add_argument("--config", type=str, default="archviz_sdxl_lora.yaml",
                        help="Config file name")
    parser.add_argument("--name", type=str, default="archviz-environment-v1",
                        help="Output model name")
    parser.add_argument("--method", type=str, choices=["kohya", "diffusers", "info"],
                        default="info", help="Training method")
    args = parser.parse_args()

    print("=" * 60)
    print("ArchViz LoRA Training")
    print("=" * 60)

    # Check prerequisites
    if not check_prerequisites():
        return 1

    # Check dataset
    ok, count = check_dataset()
    if not ok:
        return 1

    print(f"\nDataset ready: {count} images")

    # Config
    config_path = CONFIG_DIR / args.config
    if not config_path.exists():
        print(f"Config not found: {config_path}")
        return 1

    print(f"Config: {config_path}")

    # Train
    if args.method == "kohya":
        train_with_kohya(config_path)
    elif args.method == "diffusers":
        train_with_diffusers(config_path, args.name)
    else:
        # Just show info
        train_with_diffusers(config_path, args.name)

    return 0


if __name__ == "__main__":
    sys.exit(main())
