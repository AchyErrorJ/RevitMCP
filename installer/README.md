# RevitMCP Installer Build Guide

This folder contains everything needed to build a professional Windows installer.

## Prerequisites

1. **Inno Setup** - Download from https://jrsoftware.org/isinfo.php
2. **Embedded Python** - Download from https://www.python.org/downloads/windows/
   - Scroll down to "Windows embeddable package (64-bit)"
   - Download `python-3.11.x-embed-amd64.zip`

## Setup Steps

### 1. Download Embedded Python

```
1. Go to https://www.python.org/downloads/windows/
2. Download "Windows embeddable package (64-bit)" for Python 3.11.x
3. Extract to: installer/python-3.11.x-embed-amd64/
```

### 2. Enable pip in Embedded Python

Embedded Python doesn't include pip by default. To add it:

```batch
cd installer\python-3.11.x-embed-amd64

# Download get-pip.py
curl -O https://bootstrap.pypa.io/get-pip.py

# Edit python311._pth - uncomment "import site" line
# (Remove the # from the start of the line)

# Install pip
python.exe get-pip.py
```

### 3. Build the Installer

1. Open Inno Setup Compiler
2. File > Open > `RevitMCP_Setup.iss`
3. Build > Compile
4. Output: `installer/output/RevitMCP_Setup.exe`

## Installer Contents

The installer will:
1. Copy RevitMCP.dll and RevitAI_Brain.exe to `C:\RevitMCP\`
2. Copy embedded Python to `C:\RevitMCP\python\`
3. Copy render server files to `C:\RevitMCP\server\`
4. Install Revit addin manifest
5. Run `setup_render_env.bat` to create the AI environment

## File Structure After Install

```
C:\RevitMCP\
├── RevitMCP.dll              # Revit plugin
├── RevitAI_Brain.exe         # Main AI server (compiled)
├── python\                   # Embedded Python
│   ├── python.exe
│   ├── python311.dll
│   └── ...
├── server\                   # Render server
│   ├── render_server.py
│   ├── render_ui.html
│   ├── setup_render_env.bat
│   └── ...
└── .venv-sd\                 # Created by setup (AI packages)
```

## Alternative: Compile Render Server Too

For an even simpler install, you can compile the render server to an exe:

```batch
cd server
pip install pyinstaller
pyinstaller --onedir render_server.py --hidden-import=diffusers --hidden-import=torch
```

This creates a ~15-20GB distribution but requires NO Python or venv setup.

## Testing

After building, test on a clean Windows machine:
1. Run `RevitMCP_Setup.exe`
2. Open Revit
3. Click "AI Enhancer" button
4. Should open browser to `http://localhost:5000`
