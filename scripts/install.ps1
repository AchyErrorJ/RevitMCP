# RevitMCP Installation Script
# Run as Administrator: powershell -ExecutionPolicy Bypass -File install.ps1

param(
    [switch]$SkipEnhancer,    # Skip AI Enhancer setup (just install core + brain)
    [switch]$CPUOnly,          # Install PyTorch CPU version (no CUDA)
    [switch]$AMD,              # Use DirectML for AMD GPUs
    [switch]$Force             # Skip confirmation prompts
)

$ErrorActionPreference = "Stop"

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "       RevitMCP Installation Script    " -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Configuration
$ProjectDir = Split-Path -Parent $PSScriptRoot
$InstallDir = "C:\RevitMCP"
$ServerDir = "$ProjectDir\server"
$BinDir = "$ProjectDir\bin"

Write-Host "Project directory: $ProjectDir" -ForegroundColor Gray
Write-Host "Install directory: $InstallDir" -ForegroundColor Gray
Write-Host ""

# Check for Python 3.11
Write-Host "Checking Python..." -ForegroundColor Yellow
# Resolve Python 3.10-3.12 (PyTorch compatibility):
# 1. `python` on PATH (covers per-user installs, winget, py launcher)
# 2. Standard per-machine and per-user install directories
$Python = $null
try {
    $cmd = Get-Command python -ErrorAction Stop
    $ver = & $cmd.Source --version 2>&1
    if ("$ver" -match "Python 3\.(10|11|12)\.\d+") {
        $Python = $cmd.Source
    }
} catch {}
if (-not $Python) {
    foreach ($v in 312, 311, 310) {
        $candidates = @(
            "$env:LOCALAPPDATA\Programs\Python\Python$v\python.exe",
            "C:\Python$v\python.exe",
            "C:\Program Files\Python$v\python.exe"
        )
        foreach ($p in $candidates) {
            if (Test-Path $p) { $Python = $p; break }
        }
        if ($Python) { break }
    }
}
if (-not $Python) {
    Write-Host "  [ERROR] Python 3.10-3.12 not found. Required for AI libraries." -ForegroundColor Red
    Write-Host "         Download from: https://www.python.org/downloads/" -ForegroundColor Yellow
    exit 1
}
$pythonVersion = & $Python --version 2>&1
Write-Host "  [OK] Found $pythonVersion at $Python" -ForegroundColor Green

# Check for GPU
Write-Host ""
Write-Host "Checking GPU..." -ForegroundColor Yellow
$hasNvidiaGPU = $false
$hasAMDGPU = $false

# Check NVIDIA
try {
    $gpuInfo = & nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>$null
    if ($gpuInfo) {
        Write-Host "  [OK] NVIDIA GPU: $gpuInfo" -ForegroundColor Green
        $hasNvidiaGPU = $true
    }
} catch { }

# Check AMD (via WMI)
if (-not $hasNvidiaGPU) {
    try {
        $amdGpus = Get-WmiObject Win32_VideoController | Where-Object { $_.Name -match "AMD|Radeon" }
        if ($amdGpus) {
            foreach ($gpu in $amdGpus) {
                Write-Host "  [OK] AMD GPU: $($gpu.Name)" -ForegroundColor Green
                $hasAMDGPU = $true
            }
            if (-not $AMD) {
                Write-Host "  [INFO] AMD GPU detected. Using -AMD flag for DirectML support." -ForegroundColor Cyan
                $AMD = $true
            }
        }
    } catch { }
}

if (-not $hasNvidiaGPU -and -not $hasAMDGPU) {
    Write-Host "  [WARN] No GPU detected" -ForegroundColor Yellow
    Write-Host "         The AI Enhancer will run on CPU (slower)" -ForegroundColor Yellow
    $CPUOnly = $true
}

# Create install directory
Write-Host ""
Write-Host "Creating installation directory..." -ForegroundColor Yellow
if (-not (Test-Path $InstallDir)) {
    New-Item -ItemType Directory -Path $InstallDir -Force | Out-Null
    Write-Host "  [OK] Created $InstallDir" -ForegroundColor Green
} else {
    Write-Host "  [OK] Using existing $InstallDir" -ForegroundColor Green
}

# Copy Revit plugin files
Write-Host ""
Write-Host "Installing Revit plugin..." -ForegroundColor Yellow

$filesToCopy = @(
    @{src="RevitMCP_core.dll"; dst="RevitMCP.dll"},
    @{src="RevitMCP_core.deps.json"; dst="RevitMCP.deps.json"},
    @{src="RevitMCP_core.pdb"; dst="RevitMCP.pdb"},
    @{src="Newtonsoft.Json.dll"; dst="Newtonsoft.Json.dll"},
    @{src="Microsoft.Web.WebView2.Core.dll"; dst="Microsoft.Web.WebView2.Core.dll"},
    @{src="Microsoft.Web.WebView2.WinForms.dll"; dst="Microsoft.Web.WebView2.WinForms.dll"},
    @{src="Microsoft.Web.WebView2.Wpf.dll"; dst="Microsoft.Web.WebView2.Wpf.dll"}
)

foreach ($file in $filesToCopy) {
    $srcPath = Join-Path $BinDir $file.src
    $dstPath = Join-Path $InstallDir $file.dst
    if (Test-Path $srcPath) {
        Copy-Item -Path $srcPath -Destination $dstPath -Force
        Write-Host "  [OK] $($file.dst)" -ForegroundColor Green
    } else {
        Write-Host "  [SKIP] $($file.src) not found" -ForegroundColor Yellow
    }
}

# Copy runtimes
$runtimesSrc = Join-Path $BinDir "runtimes"
if (Test-Path $runtimesSrc) {
    Copy-Item -Path $runtimesSrc -Destination "$InstallDir\runtimes" -Recurse -Force
    Write-Host "  [OK] runtimes/" -ForegroundColor Green
}

# Copy UI files
$uiSrc = "$ProjectDir\RevitMCP_core\UI"
if (Test-Path $uiSrc) {
    if (-not (Test-Path "$InstallDir\ui")) {
        New-Item -ItemType Directory -Path "$InstallDir\ui" -Force | Out-Null
    }
    Copy-Item -Path "$uiSrc\*" -Destination "$InstallDir\ui" -Recurse -Force
    Write-Host "  [OK] ui/" -ForegroundColor Green
}

# Install Revit addin manifest
Write-Host ""
Write-Host "Installing Revit addin manifests..." -ForegroundColor Yellow

$addinContent = @"
<?xml version="1.0" encoding="utf-8"?>
<RevitAddIns>
  <AddIn Type="Application">
    <Name>RevitMCP</Name>
    <Assembly>$InstallDir\RevitMCP.dll</Assembly>
    <FullClassName>RevitMCP.App</FullClassName>
    <ClientId>9B0E3540-3C6F-4C43-868F-92F906703022</ClientId>
    <VendorId>RevitMCP</VendorId>
    <VendorDescription>RevitMCP AI Assistant for Autodesk Revit</VendorDescription>
  </AddIn>
</RevitAddIns>
"@

$revitVersions = @("2024", "2025", "2026", "2027")
foreach ($ver in $revitVersions) {
    $addinDir = "$env:APPDATA\Autodesk\Revit\Addins\$ver"
    if (-not (Test-Path $addinDir)) {
        New-Item -ItemType Directory -Path $addinDir -Force | Out-Null
    }
    $addinPath = "$addinDir\RevitMCP.addin"
    $addinContent | Out-File -FilePath $addinPath -Encoding UTF8
    Write-Host "  [OK] $addinPath" -ForegroundColor Green
}

# Copy server files
Write-Host ""
Write-Host "Installing server files..." -ForegroundColor Yellow

$serverDest = "$InstallDir\server"
if (-not (Test-Path $serverDest)) {
    New-Item -ItemType Directory -Path $serverDest -Force | Out-Null
}

# Copy essential server files
$serverFiles = @(
    "server.py",
    "enhancer_server.py",
    "render_server.py",
    "config.py",
    "requirements.txt",
    "requirements-render.txt",
    "ai_enhancer.py",
    "ai_segmentation.py",
    "postprocessor.py",
    "upscaler.py",
    "gpu_memory.py",
    "image_channels.py",
    "render_ui.html",
    "presets.py",
    "progress_state.py"
)

foreach ($file in $serverFiles) {
    $src = Join-Path $ServerDir $file
    if (Test-Path $src) {
        Copy-Item -Path $src -Destination "$serverDest\$file" -Force
    }
}

# Copy server subdirectories
$serverSubdirs = @("tools", "utils", "endpoints", "llm_providers", "render")
foreach ($subdir in $serverSubdirs) {
    $src = Join-Path $ServerDir $subdir
    if (Test-Path $src) {
        Copy-Item -Path $src -Destination "$serverDest\$subdir" -Recurse -Force
    }
}

Write-Host "  [OK] Server files copied" -ForegroundColor Green

# Set up Python virtual environment
Write-Host ""
Write-Host "Setting up Python environment..." -ForegroundColor Yellow

$venvPath = "$InstallDir\.venv"
if (-not (Test-Path $venvPath)) {
    Write-Host "  Creating virtual environment..." -ForegroundColor Gray
    & $Python -m venv $venvPath
    Write-Host "  [OK] Created virtual environment" -ForegroundColor Green
} else {
    Write-Host "  [OK] Using existing virtual environment" -ForegroundColor Green
}

$pip = "$venvPath\Scripts\pip.exe"
$pythonVenv = "$venvPath\Scripts\python.exe"

# Upgrade pip (via python -m pip: upgrading the pip.exe wrapper errors on Windows)
Write-Host "  Upgrading pip..." -ForegroundColor Gray
& $Python -m pip install --upgrade pip --quiet

# Install base requirements
# sentence-transformers pulls CUDA torch (~2.6 GB) by default; the base brain only
# needs CPU torch for embeddings — install the small wheel first so pip skips the whale.
Write-Host "  Installing CPU torch (prevents multi-GB CUDA download)..." -ForegroundColor Gray
& $pip install torch --index-url https://download.pytorch.org/whl/cpu --quiet --timeout 300 --retries 10
& $pip install -r "$serverDest\requirements.txt" --quiet --timeout 300 --retries 10
if ($LASTEXITCODE -ne 0) {
    Write-Host "  [ERROR] Base requirements failed (pip exit $LASTEXITCODE). Fix requirements.txt and rerun." -ForegroundColor Red
    exit 1
}
Write-Host "  [OK] Base requirements installed" -ForegroundColor Green

# Install enhancer requirements if not skipped
if (-not $SkipEnhancer) {
    Write-Host ""
    Write-Host "Setting up AI Enhancer..." -ForegroundColor Yellow

    # Install PyTorch
    Write-Host "  Installing PyTorch..." -ForegroundColor Gray
    if ($AMD) {
        Write-Host "    (DirectML version for AMD GPU)" -ForegroundColor Cyan
        & $pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu --quiet
        & $pip install torch-directml --quiet
    } elseif ($CPUOnly) {
        Write-Host "    (CPU version - no GPU acceleration)" -ForegroundColor Yellow
        & $pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu --quiet
    } else {
        Write-Host "    (CUDA 11.8 version for NVIDIA GPU)" -ForegroundColor Gray
        & $pip install torch torchvision --index-url https://download.pytorch.org/whl/cu118 --quiet
    }
    Write-Host "  [OK] PyTorch installed" -ForegroundColor Green

    # Install render requirements
    Write-Host "  Installing AI libraries..." -ForegroundColor Gray
    & $pip install flask flask-cors numpy Pillow scipy opencv-python --quiet
    & $pip install diffusers transformers accelerate safetensors peft --quiet
    & $pip install controlnet-aux trimesh --quiet

    # xformers only works with CUDA (NVIDIA)
    if (-not $CPUOnly -and -not $AMD) {
        Write-Host "  Installing xformers..." -ForegroundColor Gray
        & $pip install xformers --quiet 2>$null
    }

    Write-Host "  [OK] AI libraries installed" -ForegroundColor Green
}

# Create startup scripts
Write-Host ""
Write-Host "Creating startup scripts..." -ForegroundColor Yellow

# Brain startup script
$brainScript = @"
@echo off
cd /d "$InstallDir"
call .venv\Scripts\activate.bat
python server\server.py
pause
"@
$brainScript | Out-File -FilePath "$InstallDir\start_brain.bat" -Encoding ASCII
Write-Host "  [OK] start_brain.bat" -ForegroundColor Green

# Enhancer startup script
$enhancerScript = @"
@echo off
cd /d "$InstallDir"
call .venv\Scripts\activate.bat
python server\enhancer_server.py
pause
"@
$enhancerScript | Out-File -FilePath "$InstallDir\start_enhancer.bat" -Encoding ASCII
Write-Host "  [OK] start_enhancer.bat" -ForegroundColor Green

# Summary
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "       Installation Complete           " -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "RevitMCP installed to: $InstallDir" -ForegroundColor Green
Write-Host ""
Write-Host "To use:" -ForegroundColor Yellow
Write-Host "  1. Start the Brain server: $InstallDir\start_brain.bat" -ForegroundColor White
Write-Host "  2. Start the Enhancer:     $InstallDir\start_enhancer.bat" -ForegroundColor White
Write-Host "  3. Open Revit - RevitMCP should load automatically" -ForegroundColor White
Write-Host ""
if ($AMD) {
    Write-Host "[NOTE] Installed with DirectML for AMD GPU support." -ForegroundColor Cyan
    Write-Host "       DirectML provides GPU acceleration for AMD/Intel GPUs on Windows." -ForegroundColor Cyan
} elseif ($CPUOnly) {
    Write-Host "[NOTE] Installed in CPU-only mode. AI operations will be slow." -ForegroundColor Yellow
    Write-Host "       For better performance, install on a system with GPU." -ForegroundColor Yellow
}
Write-Host ""
