# amd_directml_pipeline.py
# Custom Stable Diffusion pipeline using ONNX Runtime with DirectML
# Bypasses broken diffusers/optimum wrappers

import os
import numpy as np
from pathlib import Path
from PIL import Image
import onnxruntime as ort
from transformers import CLIPTokenizer

print("=== AMD DirectML Pipeline ===")

class DirectMLStableDiffusion:
    """Stable Diffusion using ONNX Runtime with DirectML for AMD GPUs."""

    def __init__(self, model_path: str = None):
        if model_path is None:
            model_path = os.path.expanduser('~/.cache/revitmcp/onnx_models/sd15-fp16')

        self.model_path = Path(model_path)
        self.provider = 'DmlExecutionProvider'

        print(f"Loading SD from: {self.model_path}")
        print(f"Using provider: {self.provider}")

        # Session options
        sess_options = ort.SessionOptions()
        sess_options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL

        # Load tokenizer
        print("  Loading tokenizer...")
        self.tokenizer = CLIPTokenizer.from_pretrained(str(self.model_path / "tokenizer"))

        # Load ONNX models with DirectML
        print("  Loading text encoder...")
        self.text_encoder = ort.InferenceSession(
            str(self.model_path / "text_encoder" / "model.onnx"),
            sess_options,
            providers=[self.provider, 'CPUExecutionProvider']
        )

        print("  Loading UNet...")
        self.unet = ort.InferenceSession(
            str(self.model_path / "unet" / "model.onnx"),
            sess_options,
            providers=[self.provider, 'CPUExecutionProvider']
        )

        print("  Loading VAE decoder...")
        self.vae_decoder = ort.InferenceSession(
            str(self.model_path / "vae_decoder" / "model.onnx"),
            sess_options,
            providers=[self.provider, 'CPUExecutionProvider']
        )

        print("  Loading VAE encoder...")
        self.vae_encoder = ort.InferenceSession(
            str(self.model_path / "vae_encoder" / "model.onnx"),
            sess_options,
            providers=[self.provider, 'CPUExecutionProvider']
        )

        # Load scheduler config
        import json
        with open(self.model_path / "scheduler" / "scheduler_config.json") as f:
            self.scheduler_config = json.load(f)

        print("  Pipeline ready on DirectML!")
        print(f"  UNet provider: {self.unet.get_providers()[0]}")

    def encode_prompt(self, prompt: str, negative_prompt: str = ""):
        """Encode text prompts."""
        # Tokenize
        text_input = self.tokenizer(
            prompt,
            padding="max_length",
            max_length=77,
            truncation=True,
            return_tensors="np"
        )

        # Encode
        text_embeddings = self.text_encoder.run(
            None, {"input_ids": text_input.input_ids.astype(np.int32)}
        )[0]

        # Negative prompt
        uncond_input = self.tokenizer(
            negative_prompt,
            padding="max_length",
            max_length=77,
            truncation=True,
            return_tensors="np"
        )
        uncond_embeddings = self.text_encoder.run(
            None, {"input_ids": uncond_input.input_ids.astype(np.int32)}
        )[0]

        # Concatenate for classifier-free guidance
        text_embeddings = np.concatenate([uncond_embeddings, text_embeddings])
        return text_embeddings.astype(np.float16)

    def encode_image(self, image: Image.Image):
        """Encode image to latent space."""
        # Preprocess
        image = image.resize((512, 512))
        image = np.array(image).astype(np.float32) / 255.0
        image = (image - 0.5) / 0.5  # Normalize to [-1, 1]
        image = image.transpose(2, 0, 1)  # HWC -> CHW
        image = np.expand_dims(image, 0).astype(np.float16)

        # Encode
        latent = self.vae_encoder.run(None, {"sample": image})[0]
        return latent * 0.18215  # Scaling factor

    def decode_latents(self, latents):
        """Decode latents to image."""
        latents = latents / 0.18215
        image = self.vae_decoder.run(None, {"latent_sample": latents.astype(np.float16)})[0]

        # Postprocess
        image = (image / 2 + 0.5).clip(0, 1)
        image = image[0].transpose(1, 2, 0)  # CHW -> HWC
        image = (image * 255).astype(np.uint8)
        return Image.fromarray(image)

    def get_timesteps(self, num_steps: int, strength: float):
        """Get timesteps for img2img."""
        # Simple linear schedule
        timesteps = np.linspace(999, 0, num_steps).astype(np.int64)
        init_timestep = min(int(num_steps * strength), num_steps)
        t_start = max(num_steps - init_timestep, 0)
        return timesteps[t_start:]

    def add_noise(self, latents, noise, timestep):
        """Add noise to latents."""
        # Simplified noise schedule
        alpha = 1.0 - (timestep / 1000.0) * 0.9
        return latents * alpha + noise * (1 - alpha)

    def img2img(
        self,
        prompt: str,
        image: Image.Image,
        negative_prompt: str = "",
        num_inference_steps: int = 20,
        guidance_scale: float = 7.5,
        strength: float = 0.75,
        seed: int = None
    ) -> Image.Image:
        """Run img2img generation."""
        print(f"  Generating with {num_inference_steps} steps, strength={strength}")

        # Set seed
        if seed is not None:
            np.random.seed(seed)

        # Encode prompt
        text_embeddings = self.encode_prompt(prompt, negative_prompt)

        # Encode image
        init_latents = self.encode_image(image)

        # Get timesteps
        timesteps = self.get_timesteps(num_inference_steps, strength)

        # Add noise
        noise = np.random.randn(*init_latents.shape).astype(np.float16)
        latents = self.add_noise(init_latents, noise, timesteps[0])

        # Denoising loop
        for i, t in enumerate(timesteps):
            print(f"    Step {i+1}/{len(timesteps)}", end='\r')

            # Expand latents for classifier-free guidance
            latent_model_input = np.concatenate([latents, latents])

            # Prepare timestep
            timestep = np.array([t, t], dtype=np.int64)

            # Predict noise
            noise_pred = self.unet.run(None, {
                "sample": latent_model_input.astype(np.float16),
                "timestep": timestep,
                "encoder_hidden_states": text_embeddings
            })[0]

            # Classifier-free guidance
            noise_pred_uncond, noise_pred_text = np.split(noise_pred, 2)
            noise_pred = noise_pred_uncond + guidance_scale * (noise_pred_text - noise_pred_uncond)

            # Simple step (Euler-like)
            step_size = 1.0 / len(timesteps)
            latents = latents - noise_pred * step_size

        print()

        # Decode
        image = self.decode_latents(latents)
        return image


# Global instance
_pipeline = None

def get_directml_pipeline():
    """Get the DirectML SD pipeline."""
    global _pipeline
    if _pipeline is None:
        _pipeline = DirectMLStableDiffusion()
    return _pipeline


if __name__ == "__main__":
    print("\nTesting DirectML Pipeline...")
    pipe = get_directml_pipeline()

    # Quick test
    test_img = Image.fromarray(np.random.randint(0, 255, (512, 512, 3), dtype=np.uint8))
    result = pipe.img2img("a house", test_img, num_inference_steps=5)
    print(f"Generated: {result.size}")
    print("SUCCESS!")
