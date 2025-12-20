# RevitMCP Installer Build Guide

This folder contains everything needed to build a professional Windows installer for RevitMCP with AI enhancement capabilities.

## Overview

The installer packages two main executables:
1. **RevitAI_Brain.exe** - The MCP server that connects to Revit (~50MB)
2. **RevitMCP_Enhancer.exe** - The AI enhancement server with SD/ControlNet (~15-20GB with models)

## Prerequisites

1. **Inno Setup** - Download from https://jrsoftware.org/isinfo.php
2. **Python 3.11** - For building the executables
3. **PyInstaller** - `pip install pyinstaller`
4. **CUDA Toolkit** - For GPU support (optional but recommended)

---

## Building the Executables

### Option A: Full Packaged Build (Recommended)

This creates standalone .exe files with all dependencies bundled. No Python installation required on target machine.

#### 1. Build RevitAI_Brain.exe

The Brain server handles MCP communication with Revit.

```batch
cd X:\ARCH\Software\RevitMCP\server

# Install pyinstaller in your dev environment
pip install pyinstaller

# Build the Brain server
pyinstaller --onedir ^
    --name RevitAI_Brain ^
    --icon ..\assets\brain_icon.ico ^
    --hidden-import mcp ^
    --hidden-import httpx ^
    --hidden-import uvicorn ^
    --hidden-import fastapi ^
    --collect-all mcp ^
    brain.py

# Output: dist/RevitAI_Brain/RevitAI_Brain.exe (~50-100MB)
```

#### 2. Build RevitMCP_Enhancer.exe

The Enhancer server provides AI image enhancement (Stable Diffusion, ControlNet, etc).

```batch
cd X:\ARCH\Software\RevitMCP-rendering\server

# Rename if not already done
# ren render_server.py enhancer_server.py

# Build the Enhancer server (this is large due to PyTorch/diffusers)
pyinstaller --onedir ^
    --name RevitMCP_Enhancer ^
    --icon ..\assets\enhancer_icon.ico ^
    --hidden-import torch ^
    --hidden-import torchvision ^
    --hidden-import diffusers ^
    --hidden-import transformers ^
    --hidden-import controlnet_aux ^
    --hidden-import xformers ^
    --hidden-import flask ^
    --hidden-import PIL ^
    --hidden-import cv2 ^
    --hidden-import numpy ^
    --hidden-import scipy ^
    --collect-all diffusers ^
    --collect-all transformers ^
    --collect-all controlnet_aux ^
    --collect-data torch ^
    --add-data "render_ui.html;." ^
    --add-data "postprocessor.py;." ^
    --add-data "upscaler.py;." ^
    --add-data "ai_enhancer.py;." ^
    --add-data "ai_segmentation.py;." ^
    --add-data "image_channels.py;." ^
    --add-data "gpu_memory.py;." ^
    enhancer_server.py

# Output: dist/RevitMCP_Enhancer/ (~15-20GB with all dependencies)
```

**Note:** The Enhancer build is large because it includes:
- PyTorch with CUDA (~2GB)
- Diffusers library (~500MB)
- Transformers (~500MB)
- Model weights are downloaded on first run (~4-10GB)

#### 3. Spec File Alternative (Recommended for Reproducibility)

Create `enhancer_server.spec`:

```python
# enhancer_server.spec
block_cipher = None

a = Analysis(
    ['enhancer_server.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('render_ui.html', '.'),
        ('postprocessor.py', '.'),
        ('upscaler.py', '.'),
        ('ai_enhancer.py', '.'),
        ('ai_segmentation.py', '.'),
        ('image_channels.py', '.'),
        ('gpu_memory.py', '.'),
    ],
    hiddenimports=[
        'torch', 'torchvision', 'torchaudio',
        'diffusers', 'transformers', 'controlnet_aux',
        'xformers', 'flask', 'PIL', 'cv2', 'numpy', 'scipy',
        'huggingface_hub', 'safetensors', 'accelerate',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'matplotlib'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='RevitMCP_Enhancer',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,  # Don't compress - causes issues with torch
    console=True,  # Show console for debugging
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name='RevitMCP_Enhancer',
)
```

Then build with:
```batch
pyinstaller enhancer_server.spec
```

---

### Option B: Embedded Python (Smaller Initial Download)

For a smaller installer that downloads models on first run:

#### 1. Download Embedded Python

```batch
# Download from https://www.python.org/downloads/windows/
# Get "Windows embeddable package (64-bit)" for Python 3.11.x
# Extract to: installer/python-embed/
```

#### 2. Enable pip

```batch
cd installer\python-embed

# Download get-pip.py
curl -O https://bootstrap.pypa.io/get-pip.py

# Edit python311._pth - uncomment "import site" line
notepad python311._pth

# Install pip
python.exe get-pip.py
```

#### 3. First-Run Setup Script

The installer includes `setup_enhancer.bat` which runs on first launch:

```batch
@echo off
echo Setting up RevitMCP Enhancer...

cd /d "%~dp0"

REM Create venv if not exists
if not exist ".venv-sd" (
    python\python.exe -m venv .venv-sd
)

REM Install requirements
.venv-sd\Scripts\pip.exe install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu124
.venv-sd\Scripts\pip.exe install -r server\requirements-render.txt
.venv-sd\Scripts\pip.exe install xformers==0.0.29.post3

echo Setup complete!
pause
```

---

## Installer Configuration

### Inno Setup Script Updates

Update `RevitMCP_Setup.iss` to include the new executables:

```iss
[Files]
; Brain server
Source: "dist\RevitAI_Brain\*"; DestDir: "{app}\Brain"; Flags: recursesubdirs

; Enhancer server
Source: "dist\RevitMCP_Enhancer\*"; DestDir: "{app}\Enhancer"; Flags: recursesubdirs

; Revit plugin
Source: "..\RevitMCP_core\bin\Release\RevitMCP.dll"; DestDir: "{app}"

; UI and config
Source: "..\server\render_ui.html"; DestDir: "{app}\Enhancer"

[Icons]
Name: "{group}\RevitMCP Enhancer"; Filename: "{app}\Enhancer\RevitMCP_Enhancer.exe"
Name: "{userdesktop}\RevitMCP Enhancer"; Filename: "{app}\Enhancer\RevitMCP_Enhancer.exe"
```

---

## File Structure After Install

```
C:\RevitMCP\
├── RevitMCP.dll                    # Revit plugin (loads into Revit)
├── Brain\
│   ├── RevitAI_Brain.exe           # MCP server
│   └── [dependencies]
├── Enhancer\
│   ├── RevitMCP_Enhancer.exe       # AI enhancement server
│   ├── render_ui.html              # Web UI
│   └── [dependencies ~15-20GB]
└── models\                         # Downloaded on first run
    ├── stable-diffusion-v1-5\
    ├── controlnet-depth\
    └── realesrgan\
```

---

## Size Estimates

| Component | Packaged Size | Notes |
|-----------|--------------|-------|
| RevitMCP.dll | ~5MB | Revit plugin |
| RevitAI_Brain.exe | ~50-100MB | MCP server |
| RevitMCP_Enhancer.exe | ~2-3GB | Without models |
| AI Models | ~10-15GB | Downloaded on first run |
| **Total Install** | ~15-20GB | Similar to Revit itself |

---

## Testing the Build

### 1. Test Brain Server
```batch
cd dist\RevitAI_Brain
RevitAI_Brain.exe
# Should start MCP server on port 48884
```

### 2. Test Enhancer Server
```batch
cd dist\RevitMCP_Enhancer
RevitMCP_Enhancer.exe
# Should start Flask server on port 5000
# Open http://localhost:5000 in browser
```

### 3. Test Full Integration
1. Run both servers
2. Open Revit with RevitMCP.dll loaded
3. Use AI Enhancer panel in Revit
4. Should connect to Enhancer server

---

## Troubleshooting

### PyInstaller Issues

**"Module not found" errors:**
```batch
# Add the missing module to --hidden-import
pyinstaller --hidden-import missing_module ...
```

**CUDA not working:**
```batch
# Ensure CUDA DLLs are included
# Check dist folder for cublas64_*.dll, cudnn*.dll, etc.
```

**Large file size:**
```batch
# Exclude unnecessary modules
pyinstaller --exclude-module matplotlib --exclude-module tkinter ...
```

### Runtime Issues

**Models not loading:**
- Models are downloaded to `~/.cache/huggingface/` by default
- Set `HF_HOME` environment variable to change location
- Pre-download models and include in installer for offline install

**GPU not detected:**
- Ensure NVIDIA drivers are installed
- Check CUDA version compatibility with PyTorch
