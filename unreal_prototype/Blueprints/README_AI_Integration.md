# AI Server Integration for Unreal

## Overview
Connect UE5 to the Python AI render server for real-time texture enhancement.

## Option 1: VaRest Plugin (Recommended)

### Install VaRest
1. Marketplace → Search "VaRest"
2. Install to project
3. Restart editor

### Blueprint: Call AI Enhance

```
Event: On Material Selected
    ↓
[Create VaRest Request Object]
    ↓
[Set URL: "http://localhost:5000/api/enhance"]
[Set Verb: POST]
[Set Header: "Content-Type", "application/json"]
    ↓
[Create JSON Object]
    - "prompt": "photorealistic brick texture, 4K, detailed"
    - "strength": 0.35
    - "use_depth": true
    ↓
[Set JSON Body]
    ↓
[Process URL] → On Complete
    ↓
[Decode JSON Response]
    ↓
[Get "image" field (base64)]
    ↓
[Base64 to Texture2D]
    ↓
[Apply to Material Instance]
```

## Option 2: Built-in HTTP Module

### Blueprint: HTTP Request

```
Event: Request AI Enhancement
    ↓
[Construct HTTP Request]
    URL: "http://localhost:5000/api/enhance"
    Verb: POST
    Headers: Content-Type: application/json
    ↓
[Build JSON Payload]
    {
      "prompt": (String Input),
      "strength": (Float Input),
      "guidance": 7.5,
      "use_depth": true
    }
    ↓
[Process Request]
    ↓
Bind to OnRequestComplete
    ↓
[Parse Response JSON]
    ↓
[Decode Base64 Image]
    ↓
[Create Texture2D from bytes]
    ↓
[Update Material Parameter]
```

## Texture Enhancement Workflow

### For Pre-baked Textures (Recommended)

Best quality, do this offline:

1. Export textures from Revit/Datasmith
2. Run through AI upscaler (4x)
3. Import enhanced textures to UE5
4. Apply to materials

```python
# Python script to batch enhance textures
import requests
from pathlib import Path

def enhance_texture(input_path, output_path, prompt):
    # Upload to AI server
    with open(input_path, 'rb') as f:
        files = {'file': f}
        requests.post('http://localhost:5000/api/upload_base', files=files)

    # Enhance
    resp = requests.post('http://localhost:5000/api/enhance', json={
        'prompt': prompt,
        'strength': 0.4,
        'use_depth': False
    })

    # Save
    import base64
    img_data = base64.b64decode(resp.json()['image'])
    with open(output_path, 'wb') as f:
        f.write(img_data)

# Batch process
textures_dir = Path("exported_textures")
for tex in textures_dir.glob("*.png"):
    enhance_texture(tex, tex.parent / f"{tex.stem}_enhanced.png",
                   "photorealistic texture, 4K, detailed materials")
```

### For Real-time Enhancement (Experimental)

For live AI enhancement during VR:

1. Render current view to texture
2. Send to AI server
3. Display result on UI or material
4. ~2-5 second latency

```
Event Tick (throttled to 0.5 Hz)
    ↓
[Scene Capture 2D] → Render Target
    ↓
[Export Render Target to PNG bytes]
    ↓
[HTTP POST to /api/enhance]
    ↓
[On Response: Update preview material]
```

## Material Setup

### Dynamic Material Instance

```
In Material Editor:
1. Create Material with Texture Parameter named "BaseTexture"
2. Create Material Instance
3. In Blueprint:
   - Create Dynamic Material Instance
   - Set Texture Parameter from AI response
   - Apply to mesh
```

### Blueprint: Apply AI Texture

```
[Create Dynamic Material Instance]
    Parent: M_AI_Enhanced
    ↓
[Set Texture Parameter Value]
    Name: "BaseTexture"
    Value: (Texture2D from AI)
    ↓
[Set Material on Static Mesh Component]
    Element Index: 0
    Material: (Dynamic Mat Instance)
```

## API Reference

### POST /api/enhance
Enhance image with AI.

Request:
```json
{
  "prompt": "architectural photography, detailed",
  "negative": "blurry, distorted",
  "strength": 0.35,
  "guidance": 7.5,
  "use_depth": true,
  "use_edges": false
}
```

Response:
```json
{
  "status": "ok",
  "time": 2.5,
  "image": "<base64 PNG>"
}
```

### POST /api/upscale
4x upscale image.

Request:
```json
{
  "upscaler": "realesrgan",
  "prompt": "detailed architecture"
}
```

Response:
```json
{
  "status": "ok",
  "time": 10.2,
  "image": "<base64 PNG>"
}
```

### POST /api/inpaint_environment
Generate environment (sky, landscape).

Request:
```json
{
  "prompt": "blue sky, green lawn, trees",
  "model": "sd15",
  "threshold": 0.3
}
```

Response:
```json
{
  "status": "ok",
  "time": 8.3,
  "url": "/channel/enhanced"
}
```
