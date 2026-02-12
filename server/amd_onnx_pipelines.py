# amd_onnx_pipelines.py
# ONNX-based pipelines for AMD GPU acceleration via DirectML

import os
import gc
from pathlib import Path

# Check for ONNX Runtime with DirectML
ONNX_DIRECTML_AVAILABLE = False
DML_DEVICE_ID = 0

try:
    import onnxruntime as ort
    if 'DmlExecutionProvider' in ort.get_available_providers():
        ONNX_DIRECTML_AVAILABLE = True
        print("[OK] ONNX DirectML available for AMD GPU acceleration")
    else:
        print("[WARN] DirectML provider not found in ONNX Runtime")
except ImportError:
    print("[WARN] onnxruntime-directml not installed")

# Check for optimum
OPTIMUM_AVAILABLE = False
try:
    from optimum.onnxruntime import ORTStableDiffusionPipeline, ORTStableDiffusionImg2ImgPipeline
    OPTIMUM_AVAILABLE = True
    print("[OK] Optimum ONNX pipelines available")
except ImportError:
    print("[WARN] optimum not installed - run: pip install optimum[onnxruntime]")


class AMDPipelineManager:
    """Manages ONNX pipelines for AMD GPU acceleration via DirectML."""

    def __init__(self):
        self.pipelines = {}
        self.provider = "DmlExecutionProvider" if ONNX_DIRECTML_AVAILABLE else "CPUExecutionProvider"
        self.provider_options = {"device_id": DML_DEVICE_ID} if ONNX_DIRECTML_AVAILABLE else {}
        self.cache_dir = Path.home() / ".cache" / "revitmcp" / "onnx_models"
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        # Known pre-downloaded ONNX model paths
        self.sd15_fp16_path = self.cache_dir / "sd15-fp16"

        print(f"[AMD Mode] Using provider: {self.provider}")
        if self.sd15_fp16_path.exists():
            print(f"[AMD Mode] Found pre-downloaded SD 1.5 FP16 model")

    def _get_session_options(self):
        """Get optimized session options for DirectML."""
        import onnxruntime as ort

        sess_options = ort.SessionOptions()
        sess_options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        sess_options.enable_mem_pattern = True
        sess_options.enable_cpu_mem_arena = True

        return sess_options

    def get_txt2img_pipeline(self, model_id="runwayml/stable-diffusion-v1-5"):
        """Get or create ONNX text-to-image pipeline."""
        cache_key = f"txt2img_{model_id.replace('/', '_')}"

        if cache_key in self.pipelines:
            return self.pipelines[cache_key]

        if not OPTIMUM_AVAILABLE:
            raise RuntimeError("Optimum not available. Install with: pip install optimum[onnxruntime]")

        from optimum.onnxruntime import ORTStableDiffusionPipeline

        print(f"[AMD Mode] Loading ONNX txt2img pipeline: {model_id}")

        # Check for local ONNX model
        onnx_model_path = self.cache_dir / cache_key

        if onnx_model_path.exists() and (onnx_model_path / "model_index.json").exists():
            print(f"  Loading from cache: {onnx_model_path}")
            try:
                pipe = ORTStableDiffusionPipeline.from_pretrained(
                    str(onnx_model_path),
                    provider=self.provider,
                    provider_options=self.provider_options
                )
                self.pipelines[cache_key] = pipe
                print(f"[AMD Mode] Pipeline ready on {self.provider}")
                return pipe
            except Exception as e:
                print(f"  [WARN] Cache load failed: {e}")

        # Try known working ONNX model repos
        known_onnx_repos = [
            "OnnxDiffusersHub/stable-diffusion-v1-5-onnx",
            "optimum/stable-diffusion-v1-5-onnx",
        ]

        for repo in known_onnx_repos:
            print(f"  Trying pre-exported model: {repo}")
            try:
                pipe = ORTStableDiffusionPipeline.from_pretrained(
                    repo,
                    provider=self.provider,
                    provider_options=self.provider_options
                )
                self.pipelines[cache_key] = pipe
                print(f"[AMD Mode] Pipeline ready on {self.provider}")
                return pipe
            except Exception as e:
                print(f"    Failed: {e}")
                continue

        # Last resort: try export (may fail due to ONNX version issues)
        print(f"  Attempting on-the-fly export (may take a while)...")
        try:
            pipe = ORTStableDiffusionPipeline.from_pretrained(
                model_id,
                export=True,
                provider=self.provider,
                provider_options=self.provider_options
            )
            # Save for future use
            pipe.save_pretrained(str(onnx_model_path))
            self.pipelines[cache_key] = pipe
            print(f"[AMD Mode] Pipeline ready on {self.provider}")
            return pipe
        except Exception as e:
            raise RuntimeError(f"Could not load ONNX pipeline: {e}. AMD Mode requires pre-exported ONNX models.")

    def get_img2img_pipeline(self, model_id="runwayml/stable-diffusion-v1-5"):
        """Get or create ONNX image-to-image pipeline."""
        cache_key = "img2img_sd15_fp16"

        if cache_key in self.pipelines:
            return self.pipelines[cache_key]

        if not OPTIMUM_AVAILABLE:
            raise RuntimeError("Optimum not available")

        from optimum.onnxruntime import ORTStableDiffusionImg2ImgPipeline

        # Use pre-downloaded SD 1.5 FP16 model
        if self.sd15_fp16_path.exists() and (self.sd15_fp16_path / "model_index.json").exists():
            print(f"[AMD Mode] Loading pre-downloaded ONNX img2img pipeline...")
            try:
                pipe = ORTStableDiffusionImg2ImgPipeline.from_pretrained(
                    str(self.sd15_fp16_path),
                    provider=self.provider,
                    provider_options=self.provider_options
                )
                self.pipelines[cache_key] = pipe
                print(f"[AMD Mode] Pipeline ready on {self.provider}")
                return pipe
            except Exception as e:
                print(f"[AMD Mode] Failed to load cached model: {e}")

        # Fallback: try to download and convert
        print(f"[AMD Mode] Downloading ONNX model from HuggingFace...")
        try:
            from huggingface_hub import snapshot_download

            # Download known working model
            snapshot_download(
                'nmkd/stable-diffusion-1.5-onnx-fp16',
                local_dir=str(self.sd15_fp16_path),
                local_dir_use_symlinks=False
            )

            pipe = ORTStableDiffusionImg2ImgPipeline.from_pretrained(
                str(self.sd15_fp16_path),
                provider=self.provider,
                provider_options=self.provider_options
            )
            self.pipelines[cache_key] = pipe
            print(f"[AMD Mode] Pipeline ready on {self.provider}")
            return pipe
        except Exception as e:
            raise RuntimeError(f"Could not load ONNX pipeline: {e}")

    def get_inpaint_pipeline(self, model_id="runwayml/stable-diffusion-inpainting"):
        """Get or create ONNX inpainting pipeline."""
        cache_key = f"inpaint_{model_id.replace('/', '_')}"

        if cache_key in self.pipelines:
            return self.pipelines[cache_key]

        if not OPTIMUM_AVAILABLE:
            raise RuntimeError("Optimum not available")

        try:
            from optimum.onnxruntime import ORTStableDiffusionInpaintPipeline
        except ImportError:
            print("[WARN] ONNX inpaint pipeline not available, falling back to img2img")
            return self.get_img2img_pipeline()

        print(f"[AMD Mode] Loading ONNX inpaint pipeline: {model_id}")

        onnx_model_path = self.cache_dir / cache_key

        if onnx_model_path.exists():
            pipe = ORTStableDiffusionInpaintPipeline.from_pretrained(
                str(onnx_model_path),
                provider=self.provider,
                provider_options=self.provider_options
            )
        else:
            print(f"  Converting model to ONNX...")
            pipe = ORTStableDiffusionInpaintPipeline.from_pretrained(
                model_id,
                export=True,
                provider=self.provider,
                provider_options=self.provider_options
            )
            pipe.save_pretrained(str(onnx_model_path))

        self.pipelines[cache_key] = pipe
        return pipe

    def unload_all(self):
        """Unload all pipelines to free memory."""
        for name in list(self.pipelines.keys()):
            del self.pipelines[name]
        self.pipelines.clear()
        gc.collect()
        print("[AMD Mode] All pipelines unloaded")

    def run_txt2img(self, prompt, negative_prompt="", width=512, height=512,
                    num_inference_steps=30, guidance_scale=7.5, seed=None):
        """Run text-to-image generation."""
        import numpy as np

        pipe = self.get_txt2img_pipeline()

        generator = None
        if seed is not None:
            generator = np.random.RandomState(seed)

        result = pipe(
            prompt=prompt,
            negative_prompt=negative_prompt,
            width=width,
            height=height,
            num_inference_steps=num_inference_steps,
            guidance_scale=guidance_scale,
            generator=generator
        )

        return result.images[0]

    def run_img2img(self, prompt, image, negative_prompt="", strength=0.75,
                    num_inference_steps=30, guidance_scale=7.5, seed=None):
        """Run image-to-image generation."""
        import numpy as np
        from PIL import Image

        pipe = self.get_img2img_pipeline()

        # Ensure image is PIL
        if not isinstance(image, Image.Image):
            image = Image.fromarray(image)

        generator = None
        if seed is not None:
            generator = np.random.RandomState(seed)

        result = pipe(
            prompt=prompt,
            image=image,
            negative_prompt=negative_prompt,
            strength=strength,
            num_inference_steps=num_inference_steps,
            guidance_scale=guidance_scale,
            generator=generator
        )

        return result.images[0]

    def run_inpaint(self, prompt, image, mask, negative_prompt="",
                    num_inference_steps=30, guidance_scale=7.5, seed=None):
        """Run inpainting generation."""
        import numpy as np
        from PIL import Image

        pipe = self.get_inpaint_pipeline()

        # Ensure images are PIL
        if not isinstance(image, Image.Image):
            image = Image.fromarray(image)
        if not isinstance(mask, Image.Image):
            mask = Image.fromarray(mask)

        generator = None
        if seed is not None:
            generator = np.random.RandomState(seed)

        result = pipe(
            prompt=prompt,
            image=image,
            mask_image=mask,
            negative_prompt=negative_prompt,
            num_inference_steps=num_inference_steps,
            guidance_scale=guidance_scale,
            generator=generator
        )

        return result.images[0]


# Global instance
_amd_manager = None

def get_amd_pipeline_manager():
    """Get the global AMD pipeline manager instance."""
    global _amd_manager
    if _amd_manager is None:
        _amd_manager = AMDPipelineManager()
    return _amd_manager


def is_amd_mode_available():
    """Check if AMD mode can be used."""
    return ONNX_DIRECTML_AVAILABLE and OPTIMUM_AVAILABLE


# Quick test
if __name__ == "__main__":
    print("\n=== AMD ONNX Pipeline Test ===")
    print(f"ONNX DirectML available: {ONNX_DIRECTML_AVAILABLE}")
    print(f"Optimum available: {OPTIMUM_AVAILABLE}")

    if is_amd_mode_available():
        print("\nAMD mode is ready!")
        manager = get_amd_pipeline_manager()
        print(f"Provider: {manager.provider}")
    else:
        print("\nAMD mode not available. Install requirements:")
        print("  pip install onnxruntime-directml optimum[onnxruntime]")
