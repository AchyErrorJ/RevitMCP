# upscaler.py
import torch
import numpy as np
from PIL import Image, ImageFilter, ImageEnhance
from pathlib import Path

print("=== UPSCALER MODULE LOADED ===")


class TileUpscaler:
    """AI-powered upscaler using Real-ESRGAN for architectural renders."""

    def __init__(self, model_name: str = "realesrgan-x4plus"):
        """
        Initialize the upscaler.

        Args:
            model_name: Model to use. Options:
                - "realesrgan-x4plus" (default) - Best quality, 4x
                - "realesrgan-x4plus-anime" - For anime/illustration style
                - "realesrnet-x4plus" - Faster, slightly lower quality
                - "simple" - Lanczos fallback (no AI)
        """
        self.model_name = model_name
        self.model = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"Upscaler initialized (model={model_name}, device={self.device})")

    def _load_model(self):
        """Lazy load the Real-ESRGAN model."""
        if self.model is not None:
            return

        if self.model_name == "simple":
            print("Using simple Lanczos upscaler (no AI)")
            return

        try:
            from basicsr.archs.rrdbnet_arch import RRDBNet
            from realesrgan import RealESRGANer
            from huggingface_hub import hf_hub_download
            import os

            print(f"Loading Real-ESRGAN model: {self.model_name}...")

            # Model paths - download from HuggingFace if needed
            models_dir = Path(__file__).parent / "models"
            models_dir.mkdir(exist_ok=True)

            # Configure model architecture and weights based on name
            if self.model_name == "realesrgan-x4plus":
                model = RRDBNet(
                    num_in_ch=3, num_out_ch=3, num_feat=64,
                    num_block=23, num_grow_ch=32, scale=4
                )
                # Download model if not present
                model_path = models_dir / "RealESRGAN_x4plus.pth"
                if not model_path.exists():
                    print("Downloading RealESRGAN_x4plus model...")
                    try:
                        downloaded = hf_hub_download(
                            repo_id="ai-forever/Real-ESRGAN",
                            filename="RealESRGAN_x4.pth",
                            local_dir=str(models_dir)
                        )
                        # Rename to expected name
                        if Path(downloaded).exists():
                            Path(downloaded).rename(model_path)
                    except Exception as e:
                        print(f"HuggingFace download failed: {e}")
                        # Try direct URL
                        import urllib.request
                        url = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth"
                        print(f"Downloading from GitHub: {url}")
                        urllib.request.urlretrieve(url, str(model_path))
                netscale = 4
            else:
                # Default to x4plus
                model = RRDBNet(
                    num_in_ch=3, num_out_ch=3, num_feat=64,
                    num_block=23, num_grow_ch=32, scale=4
                )
                model_path = models_dir / "RealESRGAN_x4plus.pth"
                if not model_path.exists():
                    import urllib.request
                    url = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth"
                    print(f"Downloading model from: {url}")
                    urllib.request.urlretrieve(url, str(model_path))
                netscale = 4

            # Create upsampler
            self.model = RealESRGANer(
                scale=netscale,
                model_path=str(model_path),
                dni_weight=None,
                model=model,
                tile=512,  # Tile size for memory efficiency
                tile_pad=32,
                pre_pad=0,
                half=True if self.device == "cuda" else False,
                device=self.device
            )

            print(f"Real-ESRGAN model loaded successfully!")

        except Exception as e:
            print(f"Failed to load Real-ESRGAN: {e}")
            print("Falling back to simple upscaler")
            self.model_name = "simple"

    def upscale(self, input_path: str, output_path: str,
                prompt: str = None, scale: int = 4,
                progress_callback=None, **kwargs) -> str:
        """
        Upscale image using Real-ESRGAN.

        Args:
            input_path: Path to input image
            output_path: Path to save upscaled image
            prompt: Not used for Real-ESRGAN (kept for API compatibility)
            scale: Upscale factor (2 or 4)
            progress_callback: Optional callback(current, total) for progress

        Returns:
            Path to the upscaled image
        """
        img = Image.open(input_path).convert('RGB')
        w, h = img.size

        print(f"Upscaling {w}x{h} -> {w*scale}x{h*scale}...")

        # Load model if needed
        self._load_model()

        if self.model_name == "simple" or self.model is None:
            return self._upscale_simple(img, output_path, scale)

        try:
            # Convert to numpy for Real-ESRGAN (BGR format)
            img_np = np.array(img)[:, :, ::-1]  # RGB to BGR

            if progress_callback:
                progress_callback(1, 3)

            # Upscale
            output, _ = self.model.enhance(img_np, outscale=scale)

            if progress_callback:
                progress_callback(2, 3)

            # Convert back to PIL (BGR to RGB)
            output_rgb = output[:, :, ::-1]
            result = Image.fromarray(output_rgb)

            # Save
            result.save(output_path, 'PNG', quality=95)

            if progress_callback:
                progress_callback(3, 3)

            print(f"Upscaled: {w}x{h} -> {result.size[0]}x{result.size[1]}")
            return output_path

        except Exception as e:
            print(f"Real-ESRGAN failed: {e}, falling back to simple")
            return self._upscale_simple(img, output_path, scale)

    def _upscale_simple(self, img: Image.Image, output_path: str, scale: int = 4) -> str:
        """Simple Lanczos upscale with sharpening fallback."""
        w, h = img.size

        # Upscale with Lanczos
        upscaled = img.resize((w * scale, h * scale), Image.Resampling.LANCZOS)

        # Sharpen to compensate for interpolation blur
        upscaled = upscaled.filter(ImageFilter.UnsharpMask(radius=2, percent=120, threshold=2))

        # Slight contrast boost for architectural renders
        enhancer = ImageEnhance.Contrast(upscaled)
        upscaled = enhancer.enhance(1.05)

        upscaled.save(output_path, 'PNG')
        print(f"Simple upscale: {w}x{h} -> {w*scale}x{h*scale}")

        return output_path

    def cancel(self):
        """Cancel any running operation."""
        pass  # Real-ESRGAN doesn't have built-in cancellation


class SDUpscaler:
    """Stable Diffusion based upscaler for creative upscaling with text guidance."""

    def __init__(self):
        self.pipe = None
        print("SD Upscaler initialized (lazy loading)")

    def _load_model(self):
        """Lazy load the SD x4 upscaler."""
        if self.pipe is not None:
            return

        from diffusers import StableDiffusionUpscalePipeline
        import torch

        print("Loading Stable Diffusion x4 Upscaler...")

        self.pipe = StableDiffusionUpscalePipeline.from_pretrained(
            "stabilityai/stable-diffusion-x4-upscaler",
            torch_dtype=torch.float16
        )
        self.pipe.to("cuda")
        self.pipe.enable_attention_slicing(1)

        print("SD Upscaler loaded!")

    def upscale(self, input_path: str, output_path: str,
                prompt: str = "high quality architectural visualization, detailed, sharp",
                negative_prompt: str = "blurry, low quality, artifacts",
                num_inference_steps: int = 25,
                guidance_scale: float = 7.5,
                **kwargs) -> str:
        """
        Upscale image 4x using Stable Diffusion.

        This method is more creative and can add details, but may change
        the image more than Real-ESRGAN.
        """
        self._load_model()

        img = Image.open(input_path).convert('RGB')
        w, h = img.size

        # SD upscaler works best with smaller inputs
        max_size = 512
        if w > max_size or h > max_size:
            ratio = min(max_size / w, max_size / h)
            img = img.resize((int(w * ratio), int(h * ratio)), Image.Resampling.LANCZOS)
            print(f"Resized input to {img.size} for SD upscaler")

        print(f"SD Upscaling with prompt: {prompt[:50]}...")

        result = self.pipe(
            prompt=prompt,
            negative_prompt=negative_prompt,
            image=img,
            num_inference_steps=num_inference_steps,
            guidance_scale=guidance_scale
        ).images[0]

        result.save(output_path, 'PNG')
        print(f"SD Upscaled: {w}x{h} -> {result.size[0]}x{result.size[1]}")

        return output_path


class UltraQualityUpscaler:
    """
    Maximum quality upscaler using multi-pass approach.

    Pipeline:
    1. Real-ESRGAN 4x for clean structural upscale
    2. ControlNet + SD refinement for detail enhancement
    3. Optional second refinement pass

    Takes 5-40 minutes depending on settings but produces exceptional detail.
    """

    def __init__(self):
        self.realesrgan = None
        self.pipe = None
        self.controlnet = None
        print("Ultra Quality Upscaler initialized (lazy loading)")

    def _load_realesrgan(self):
        """Load Real-ESRGAN for initial upscale."""
        if self.realesrgan is not None:
            return

        base_upscaler = TileUpscaler(model_name="realesrgan-x4plus")
        base_upscaler._load_model()
        self.realesrgan = base_upscaler

    def _load_refinement_pipeline(self):
        """Load ControlNet + SD for refinement."""
        if self.pipe is not None:
            return

        from diffusers import (
            StableDiffusionControlNetImg2ImgPipeline,
            ControlNetModel,
            UniPCMultistepScheduler
        )

        print("Loading ControlNet for refinement...")
        self.controlnet = ControlNetModel.from_pretrained(
            "lllyasviel/control_v11f1p_sd15_depth",
            torch_dtype=torch.float16
        )

        print("Loading SD pipeline for refinement...")
        self.pipe = StableDiffusionControlNetImg2ImgPipeline.from_pretrained(
            "SG161222/Realistic_Vision_V5.1_noVAE",
            controlnet=self.controlnet,
            torch_dtype=torch.float16,
            safety_checker=None
        )
        self.pipe.scheduler = UniPCMultistepScheduler.from_config(self.pipe.scheduler.config)
        self.pipe.to("cuda")
        self.pipe.enable_attention_slicing(1)
        self.pipe.enable_vae_slicing()
        self.pipe.enable_vae_tiling()

        print("Refinement pipeline ready!")

    def upscale(self, input_path: str, output_path: str,
                prompt: str = "highly detailed architectural visualization, photorealistic, sharp details, professional photography, 8k uhd",
                negative_prompt: str = "blurry, low quality, artifacts, distorted, deformed",
                depth_path: str = None,
                num_passes: int = 2,
                refinement_strength: float = 0.25,
                refinement_steps: int = 30,
                tile_size: int = 768,
                tile_overlap: int = 128,
                progress_callback=None,
                **kwargs) -> str:
        """
        Ultra quality upscale with refinement.

        Args:
            input_path: Input image path
            output_path: Output image path
            prompt: Text prompt for detail enhancement
            negative_prompt: What to avoid
            depth_path: Optional depth map for better structure preservation
            num_passes: Number of refinement passes (1-3, more = better but slower)
            refinement_strength: How much to change (0.15-0.35 recommended)
            refinement_steps: Diffusion steps per tile (20-50)
            tile_size: Processing tile size (512-1024)
            tile_overlap: Overlap between tiles for seamless blending
            progress_callback: Optional progress callback(current, total, stage)

        Returns:
            Path to upscaled image
        """
        import time

        start_time = time.time()

        # Load base image
        img = Image.open(input_path).convert('RGB')
        w, h = img.size
        print(f"Ultra Quality Upscale: {w}x{h} -> {w*4}x{h*4}")
        print(f"Settings: {num_passes} passes, {refinement_steps} steps, strength={refinement_strength}")

        # Stage 1: Real-ESRGAN 4x upscale
        print("\n=== Stage 1: Real-ESRGAN 4x Upscale ===")
        self._load_realesrgan()

        if progress_callback:
            progress_callback(1, 10, "Real-ESRGAN upscale")

        # Use Real-ESRGAN
        temp_path = Path(output_path).parent / "temp_upscaled.png"
        self.realesrgan.upscale(input_path, str(temp_path))
        upscaled = Image.open(temp_path).convert('RGB')

        elapsed = time.time() - start_time
        print(f"Stage 1 complete ({elapsed:.1f}s)")

        # Stage 2: ControlNet refinement passes
        if num_passes > 0:
            print(f"\n=== Stage 2: {num_passes} Refinement Pass(es) ===")
            self._load_refinement_pipeline()

            # Load or generate depth for control
            if depth_path and Path(depth_path).exists():
                depth = Image.open(depth_path).convert('RGB')
                # Upscale depth to match
                depth = depth.resize(upscaled.size, Image.Resampling.LANCZOS)
            else:
                # Generate depth from upscaled image
                depth = self._estimate_depth(upscaled)

            for pass_num in range(num_passes):
                print(f"\nRefinement pass {pass_num + 1}/{num_passes}")

                if progress_callback:
                    progress_callback(2 + pass_num * 3, 10, f"Refinement pass {pass_num + 1}")

                # Process in tiles for large images
                upscaled = self._process_tiles(
                    upscaled, depth, prompt, negative_prompt,
                    tile_size, tile_overlap,
                    refinement_strength, refinement_steps,
                    progress_callback
                )

                elapsed = time.time() - start_time
                print(f"Pass {pass_num + 1} complete ({elapsed:.1f}s total)")

        # Save final result
        upscaled.save(output_path, 'PNG', quality=95)

        # Clean up temp file
        if temp_path.exists():
            temp_path.unlink()

        elapsed = time.time() - start_time
        print(f"\n=== Ultra Quality Upscale Complete ===")
        print(f"Total time: {elapsed/60:.1f} minutes")
        print(f"Output: {upscaled.size[0]}x{upscaled.size[1]}")

        if progress_callback:
            progress_callback(10, 10, "Complete")

        return output_path

    def _estimate_depth(self, img: Image.Image) -> Image.Image:
        """Simple depth estimation from image luminance."""
        gray = img.convert('L')
        # Invert so darker = closer (typical depth map convention)
        inverted = Image.eval(gray, lambda x: 255 - x)
        return inverted.convert('RGB')

    def _process_tiles(self, img: Image.Image, depth: Image.Image,
                       prompt: str, negative_prompt: str,
                       tile_size: int, overlap: int,
                       strength: float, steps: int,
                       progress_callback=None) -> Image.Image:
        """Process image in overlapping tiles for memory efficiency."""

        w, h = img.size
        result = img.copy()

        # Calculate tile grid
        x_tiles = max(1, (w - overlap) // (tile_size - overlap) + 1)
        y_tiles = max(1, (h - overlap) // (tile_size - overlap) + 1)
        total_tiles = x_tiles * y_tiles

        print(f"Processing {total_tiles} tiles ({x_tiles}x{y_tiles})")

        tile_num = 0
        for y in range(y_tiles):
            for x in range(x_tiles):
                tile_num += 1

                # Calculate tile bounds
                x0 = x * (tile_size - overlap)
                y0 = y * (tile_size - overlap)
                x1 = min(x0 + tile_size, w)
                y1 = min(y0 + tile_size, h)

                # Adjust for edge tiles
                if x1 - x0 < tile_size // 2:
                    x0 = max(0, w - tile_size)
                    x1 = w
                if y1 - y0 < tile_size // 2:
                    y0 = max(0, h - tile_size)
                    y1 = h

                # Extract tiles
                img_tile = img.crop((x0, y0, x1, y1))
                depth_tile = depth.crop((x0, y0, x1, y1))

                # Resize to SD resolution if needed
                tile_w, tile_h = img_tile.size
                process_size = (
                    (tile_w // 8) * 8,
                    (tile_h // 8) * 8
                )

                img_tile_resized = img_tile.resize(process_size, Image.Resampling.LANCZOS)
                depth_tile_resized = depth_tile.resize(process_size, Image.Resampling.LANCZOS)

                # Process tile
                try:
                    refined = self.pipe(
                        prompt=prompt,
                        negative_prompt=negative_prompt,
                        image=img_tile_resized,
                        control_image=depth_tile_resized,
                        strength=strength,
                        num_inference_steps=steps,
                        guidance_scale=7.5,
                        controlnet_conditioning_scale=0.8
                    ).images[0]

                    # Resize back if needed
                    if refined.size != (tile_w, tile_h):
                        refined = refined.resize((tile_w, tile_h), Image.Resampling.LANCZOS)

                    # Blend tile into result (simple paste, overlap handles blending)
                    # For better blending, use feathered edges
                    result = self._blend_tile(result, refined, x0, y0, overlap)

                except Exception as e:
                    print(f"Tile {tile_num} failed: {e}, keeping original")

                if tile_num % 5 == 0 or tile_num == total_tiles:
                    print(f"  Tiles: {tile_num}/{total_tiles}")

                torch.cuda.empty_cache()

        return result

    def _blend_tile(self, canvas: Image.Image, tile: Image.Image,
                    x: int, y: int, overlap: int) -> Image.Image:
        """Blend tile into canvas with feathered edges."""

        tile_w, tile_h = tile.size

        # Create feather mask for smooth blending
        mask = Image.new('L', (tile_w, tile_h), 255)
        mask_array = np.array(mask, dtype=np.float32)

        # Feather edges (except at image boundaries)
        feather = min(overlap // 2, 32)
        if x > 0:  # Left edge
            for i in range(feather):
                mask_array[:, i] *= i / feather
        if y > 0:  # Top edge
            for i in range(feather):
                mask_array[i, :] *= i / feather

        mask = Image.fromarray(mask_array.astype(np.uint8))

        # Composite
        canvas.paste(tile, (x, y), mask)
        return canvas


# Factory function
def get_upscaler(upscaler_type: str = "realesrgan"):
    """
    Get an upscaler instance.

    Args:
        upscaler_type:
            - "realesrgan" (default) - Fast, good quality
            - "sd" - Stable Diffusion creative upscale
            - "ultra" - Maximum quality (slow, 5-40 min)
            - "simple" - Lanczos fallback
    """
    if upscaler_type == "sd":
        return SDUpscaler()
    elif upscaler_type == "ultra":
        return UltraQualityUpscaler()
    elif upscaler_type == "simple":
        return TileUpscaler(model_name="simple")
    else:
        return TileUpscaler(model_name="realesrgan-x4plus")
