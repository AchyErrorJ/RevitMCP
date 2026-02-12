# krea_enhancer.py
# Krea AI integration for architectural rendering enhancement

import os
import requests
import base64
from io import BytesIO
from PIL import Image
import json

print("=== Krea AI Enhancer Module ===")

class KreaEnhancer:
    """Krea AI API integration for architectural render enhancement."""

    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.environ.get("KREA_API_KEY")
        if not self.api_key:
            print("[WARN] KREA_API_KEY not set. API calls will fail.")

        self.base_url = "https://api.krea.ai"
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        print(f"Krea AI initialized: {'API key configured' if self.api_key else 'No API key'}")

    def enhance_image(
        self,
        image_path: str,
        prompt: str = "architectural photography, professional rendering",
        upscale_factor: int = 2,
        model: str = "bfl/flux-1-dev"
    ) -> Image.Image:
        """
        Enhance architectural render using Krea AI.

        Args:
            image_path: Path to input render
            prompt: Enhancement prompt
            upscale_factor: 1x, 2x, 4x, 8x, 16x, or 32x
            model: Model to use (flux-1-dev, seedream-4, etc.)
        """
        if not self.api_key:
            raise ValueError("KREA_API_KEY not configured")

        # Read and encode image
        with open(image_path, "rb") as f:
            image_data = base64.b64encode(f.read()).decode('utf-8')

        # Prepare request
        endpoint = f"{self.base_url}/generate/image/{model}"
        payload = {
            "prompt": prompt,
            "image": image_data,
            "image_strength": 0.7,  # Balance between original and AI
            "num_inference_steps": 28,
            "guidance_scale": 7.5,
            "width": None,  # Auto-detect
            "height": None,
            "seed": None
        }

        print(f"  [Krea AI] Enhancing with {model}...")
        print(f"  [Krea AI] Prompt: {prompt}")

        # Call API
        response = requests.post(endpoint, headers=self.headers, json=payload, timeout=120)

        if response.status_code != 200:
            error_msg = response.text
            print(f"  [Krea AI] Error: {error_msg}")
            raise Exception(f"Krea AI API error: {response.status_code}")

        # Parse response
        result = response.json()

        if "images" in result and len(result["images"]) > 0:
            image_b64 = result["images"][0]["image"]
            image_bytes = base64.b64decode(image_b64)
            enhanced_image = Image.open(BytesIO(image_bytes))
            print(f"  [Krea AI] Enhancement complete: {enhanced_image.size}")
            return enhanced_image
        else:
            raise Exception("No image returned from Krea AI")

    def upscale_image(
        self,
        image_path: str,
        upscale_factor: int = 4
    ) -> Image.Image:
        """
        Upscale architectural render using Krea AI.

        Args:
            image_path: Path to input render
            upscale_factor: 2, 4, 8, 16, or 32
        """
        if not self.api_key:
            raise ValueError("KREA_API_KEY not configured")

        # Read and encode image
        with open(image_path, "rb") as f:
            image_data = base64.b64encode(f.read()).decode('utf-8')

        # Use upscale endpoint
        endpoint = f"{self.base_url}/v1/upscale"
        payload = {
            "image": image_data,
            "scale_factor": upscale_factor
        }

        print(f"  [Krea AI] Upscaling {upscale_factor}x...")

        response = requests.post(endpoint, headers=self.headers, json=payload, timeout=180)

        if response.status_code != 200:
            raise Exception(f"Krea AI upscale error: {response.status_code}")

        result = response.json()

        if "image" in result:
            image_b64 = result["image"]
            image_bytes = base64.b64decode(image_b64)
            upscaled = Image.open(BytesIO(image_bytes))
            print(f"  [Krea AI] Upscale complete: {upscaled.size}")
            return upscaled
        else:
            raise Exception("No image returned from upscale")


# Singleton instance
_krea_enhancer = None

def get_krea_enhancer():
    """Get or create Krea AI enhancer instance."""
    global _krea_enhancer
    if _krea_enhancer is None:
        _krea_enhancer = KreaEnhancer()
    return _krea_enhancer


if __name__ == "__main__":
    # Test with API key
    enhancer = get_krea_enhancer()

    if enhancer.api_key:
        print("\nTesting Krea AI...")
        # You'll need a real image for testing
        # result = enhancer.enhance_image("test_render.png", "modern building, architectural photography")
        # result.save("krea_enhanced.png")
        print("Krea AI module ready!")
    else:
        print("\nSet KREA_API_KEY environment variable to use Krea AI")
        print("Get API key at: https://krea.ai/settings/api-tokens")
