# RevitMCP Deployment Script
# Copies compiled DLL and dependencies to C:\RevitMCP for Revit to load

$SourceDir = "$PSScriptRoot\..\bin"
$TargetDir = "C:\RevitMCP"

Write-Host "RevitMCP Deploy Script" -ForegroundColor Cyan
Write-Host "======================" -ForegroundColor Cyan
Write-Host "Source: $SourceDir"
Write-Host "Target: $TargetDir"
Write-Host ""

# Ensure target directory exists
if (-not (Test-Path $TargetDir)) {
    New-Item -ItemType Directory -Path $TargetDir -Force | Out-Null
    Write-Host "Created target directory: $TargetDir" -ForegroundColor Yellow
}

# Files to deploy
$FilesToCopy = @(
    "RevitMCP_core.dll",
    "RevitMCP_core.pdb",
    "RevitMCP_core.deps.json",
    "Microsoft.Web.WebView2.Core.dll",
    "Microsoft.Web.WebView2.WinForms.dll",
    "Microsoft.Web.WebView2.Wpf.dll",
    "Newtonsoft.Json.dll"
)

$CopiedCount = 0
$SkippedCount = 0

foreach ($file in $FilesToCopy) {
    $sourcePath = Join-Path $SourceDir $file
    $targetPath = Join-Path $TargetDir $file

    if (Test-Path $sourcePath) {
        Copy-Item -Path $sourcePath -Destination $targetPath -Force
        Write-Host "  [OK] $file" -ForegroundColor Green
        $CopiedCount++
    } else {
        Write-Host "  [SKIP] $file (not found)" -ForegroundColor Yellow
        $SkippedCount++
    }
}

# Copy runtimes folder if it exists
$RuntimesSource = Join-Path $SourceDir "runtimes"
$RuntimesTarget = Join-Path $TargetDir "runtimes"
if (Test-Path $RuntimesSource) {
    Copy-Item -Path $RuntimesSource -Destination $RuntimesTarget -Recurse -Force
    Write-Host "  [OK] runtimes/" -ForegroundColor Green
}

Write-Host ""
Write-Host "Deployment complete: $CopiedCount files copied, $SkippedCount skipped" -ForegroundColor Cyan
