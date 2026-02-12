# Krea AI Integration for RevitMCP

## Overview
Krea AI is a cloud-based AI service specifically trained on architectural photography and rendering. It provides superior quality compared to local Stable Diffusion models.

## Features
- **Architecture-trained models** - Better understanding of buildings, materials, lighting
- **Flux-1-dev** - State-of-the-art image generation
- **Seedream 4** - Photorealistic rendering
- **Upscaling** - Up to 32x with AI enhancement
- **No GPU required** - Runs in the cloud

## Setup Instructions

### 1. Get API Key
1. Visit [krea.ai](https://krea.ai)
2. Sign up/login
3. Go to [Settings > API Tokens](https://krea.ai/settings/api-tokens)
4. Create a new API token
5. Copy the API key

### 2. Configure RevitMCP

**Option A: Environment Variable (Recommended)**
```powershell
# Windows
setx KREA_API_KEY "your_api_key_here"

# Then restart the server
```

**Option B: Set in Code**
```python
# In enhancer_server.py
import os
os.environ["KREA_API_KEY"] = "your_api_key_here"
```

### 3. Usage

**From Revit:**
1. Render your scene as usual
2. Click "Enhance with Krea AI" (new button)
3. Choose enhancement style:
   - Architectural photography
   - Interior design
   - Exterior visualization
   - Custom prompt
4. Wait for cloud processing
5. Result is automatically downloaded

**API Endpoints:**
```javascript
// Check status
GET http://localhost:5000/api/krea/status

// Enhance render
POST http://localhost:5000/api/krea/enhance
{
  "prompt": "architectural photography, modern building, golden hour",
  "model": "bfl/flux-1-dev"  // or "seedream-4"
}

// Upscale render
POST http://localhost:5000/api/krea/upscale
{
  "scale": 4  // 2, 4, 8, 16, or 32
}
```

## Pricing
Krea AI uses "compute units" system:
- **Flux-1**: ~5 units per image
- **Seedream 4**: ~24 units per image
- **ChatGPT Image**: ~183 units per image

Typical pricing (check [krea.ai/pricing](https://krea.ai/pricing) for current rates):
- ~$0.01-0.05 per architectural render enhancement
- Free tier available for testing

## Comparison: Krea AI vs Local SD

| Feature | Krea AI | Local SD (Realistic Vision) |
|---------|----------|------------------------------|
| Quality | ⭐⭐⭐⭐⭐ Best | ⭐⭐⭐ Good |
| Speed | Medium (cloud) | Fast (DirectML) |
| GPU | Not required | AMD APU/dGPU |
| Cost | $ per image | Free |
| Offline | No | Yes |
| Architecture training | Yes | Partial |

## Recommendation
- **Use Krea AI** for: Final presentation renders, client deliverables, high-stakes visualizations
- **Use Local SD** for: Iterative design, quick previews, offline work, cost savings

## Troubleshooting

**"KREA_API_KEY not configured"**
- Set the API key as shown above
- Restart the server

**"API quota exceeded"**
- Check your Krea dashboard for remaining credits
- Purchase more compute units if needed

**"Connection error"**
- Check internet connection
- Verify API key is valid
- Check status at [status.krea.ai](https://status.krea.ai)

## Documentation
- [Krea Docs](https://docs.krea.ai)
- [API Reference](https://docs.krea.ai/api-reference/introduction)
- [Examples](https://docs.krea.ai/developers/examples)
