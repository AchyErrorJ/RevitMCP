# RevitMCP Uninstall Script
# Run as Administrator: powershell -ExecutionPolicy Bypass -File uninstall.ps1

param(
    [switch]$KeepModels,      # Keep AI model cache
    [switch]$Force,           # Skip confirmation prompts
    [switch]$WhatIf           # Show what would be deleted without deleting
)

$ErrorActionPreference = "Continue"

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "       RevitMCP Uninstall Script       " -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Paths to clean up
$InstallDir = "C:\RevitMCP"
$AddinPaths = @(
    "$env:APPDATA\Autodesk\Revit\Addins\2024\RevitMCP.addin",
    "$env:APPDATA\Autodesk\Revit\Addins\2025\RevitMCP.addin",
    "$env:APPDATA\Autodesk\Revit\Addins\2026\RevitMCP.addin"
)
$StartMenuPath = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\RevitMCP"
$DesktopShortcut = "$env:USERPROFILE\Desktop\RevitMCP Enhancer.lnk"
$HuggingFaceCache = "$env:USERPROFILE\.cache\huggingface"

# Check what exists
Write-Host "Scanning for RevitMCP installation..." -ForegroundColor Yellow
Write-Host ""

$foundItems = @()

if (Test-Path $InstallDir) {
    $size = (Get-ChildItem $InstallDir -Recurse -ErrorAction SilentlyContinue | Measure-Object -Property Length -Sum).Sum
    $sizeGB = [math]::Round($size / 1GB, 2)
    Write-Host "[FOUND] Installation directory: $InstallDir ($sizeGB GB)" -ForegroundColor Green
    $foundItems += $InstallDir
} else {
    Write-Host "[NOT FOUND] Installation directory: $InstallDir" -ForegroundColor DarkGray
}

foreach ($addin in $AddinPaths) {
    if (Test-Path $addin) {
        Write-Host "[FOUND] Addin manifest: $addin" -ForegroundColor Green
        $foundItems += $addin
    }
}

if (Test-Path $StartMenuPath) {
    Write-Host "[FOUND] Start menu folder: $StartMenuPath" -ForegroundColor Green
    $foundItems += $StartMenuPath
}

if (Test-Path $DesktopShortcut) {
    Write-Host "[FOUND] Desktop shortcut: $DesktopShortcut" -ForegroundColor Green
    $foundItems += $DesktopShortcut
}

if (Test-Path $HuggingFaceCache) {
    $cacheSize = (Get-ChildItem $HuggingFaceCache -Recurse -ErrorAction SilentlyContinue | Measure-Object -Property Length -Sum).Sum
    $cacheSizeGB = [math]::Round($cacheSize / 1GB, 2)
    if ($KeepModels) {
        Write-Host "[SKIP] AI model cache: $HuggingFaceCache ($cacheSizeGB GB) - keeping as requested" -ForegroundColor Yellow
    } else {
        Write-Host "[FOUND] AI model cache: $HuggingFaceCache ($cacheSizeGB GB)" -ForegroundColor Green
        $foundItems += $HuggingFaceCache
    }
}

# Check for Inno Setup uninstaller
$innoUninstaller = "C:\RevitMCP\unins000.exe"
if (Test-Path $innoUninstaller) {
    Write-Host ""
    Write-Host "[INFO] Inno Setup uninstaller found at: $innoUninstaller" -ForegroundColor Cyan
    Write-Host "       You can also uninstall via Control Panel > Programs and Features" -ForegroundColor Cyan
}

Write-Host ""

if ($foundItems.Count -eq 0) {
    Write-Host "No RevitMCP installation found. Nothing to uninstall." -ForegroundColor Yellow
    exit 0
}

# Confirmation
if (-not $Force -and -not $WhatIf) {
    Write-Host "This will remove $($foundItems.Count) items." -ForegroundColor Yellow
    $confirm = Read-Host "Continue with uninstall? (y/N)"
    if ($confirm -notmatch "^[Yy]") {
        Write-Host "Uninstall cancelled." -ForegroundColor Yellow
        exit 0
    }
}

if ($WhatIf) {
    Write-Host "[WHATIF MODE] The following would be deleted:" -ForegroundColor Magenta
    foreach ($item in $foundItems) {
        Write-Host "  - $item" -ForegroundColor Magenta
    }
    exit 0
}

# Stop any running processes
Write-Host ""
Write-Host "Stopping RevitMCP processes..." -ForegroundColor Yellow

$processes = @("RevitAI_Brain", "RevitMCP_Enhancer", "enhancer", "brain")
foreach ($proc in $processes) {
    $running = Get-Process -Name $proc -ErrorAction SilentlyContinue
    if ($running) {
        Write-Host "  Stopping $proc..." -ForegroundColor Yellow
        Stop-Process -Name $proc -Force -ErrorAction SilentlyContinue
        Start-Sleep -Milliseconds 500
    }
}

# Remove items
Write-Host ""
Write-Host "Removing files..." -ForegroundColor Yellow

# Remove addin manifests
foreach ($addin in $AddinPaths) {
    if (Test-Path $addin) {
        try {
            Remove-Item $addin -Force
            Write-Host "  [OK] Removed: $addin" -ForegroundColor Green
        } catch {
            Write-Host "  [ERROR] Failed to remove: $addin - $_" -ForegroundColor Red
        }
    }
}

# Remove desktop shortcut
if (Test-Path $DesktopShortcut) {
    try {
        Remove-Item $DesktopShortcut -Force
        Write-Host "  [OK] Removed: $DesktopShortcut" -ForegroundColor Green
    } catch {
        Write-Host "  [ERROR] Failed to remove: $DesktopShortcut - $_" -ForegroundColor Red
    }
}

# Remove start menu folder
if (Test-Path $StartMenuPath) {
    try {
        Remove-Item $StartMenuPath -Recurse -Force
        Write-Host "  [OK] Removed: $StartMenuPath" -ForegroundColor Green
    } catch {
        Write-Host "  [ERROR] Failed to remove: $StartMenuPath - $_" -ForegroundColor Red
    }
}

# Remove installation directory
if (Test-Path $InstallDir) {
    try {
        Remove-Item $InstallDir -Recurse -Force
        Write-Host "  [OK] Removed: $InstallDir" -ForegroundColor Green
    } catch {
        Write-Host "  [ERROR] Failed to remove: $InstallDir - $_" -ForegroundColor Red
        Write-Host "         Some files may be in use. Try closing Revit and running again." -ForegroundColor Yellow
    }
}

# Remove AI model cache (optional)
if (-not $KeepModels -and (Test-Path $HuggingFaceCache)) {
    Write-Host ""
    if (-not $Force) {
        $confirmCache = Read-Host "Remove AI model cache at $HuggingFaceCache? This frees disk space but models will re-download on next install. (y/N)"
        if ($confirmCache -match "^[Yy]") {
            try {
                Remove-Item $HuggingFaceCache -Recurse -Force
                Write-Host "  [OK] Removed AI model cache" -ForegroundColor Green
            } catch {
                Write-Host "  [ERROR] Failed to remove cache: $_" -ForegroundColor Red
            }
        } else {
            Write-Host "  [SKIP] Keeping AI model cache" -ForegroundColor Yellow
        }
    } else {
        try {
            Remove-Item $HuggingFaceCache -Recurse -Force
            Write-Host "  [OK] Removed AI model cache" -ForegroundColor Green
        } catch {
            Write-Host "  [ERROR] Failed to remove cache: $_" -ForegroundColor Red
        }
    }
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "       Uninstall Complete              " -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "RevitMCP has been removed from your system." -ForegroundColor Green
Write-Host "You may need to restart Revit for changes to take effect." -ForegroundColor Yellow
Write-Host ""
