@echo off
setlocal enabledelayedexpansion

echo ==========================================
echo      Revit MCP - Builder (PyInstaller)
echo ==========================================
echo.

REM Check if Python is available
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ ERROR: Python not found in PATH
    echo Please install Python or add it to your PATH
    pause
    exit /b 1
)

REM Check if main.py exists
if not exist "main.py" (
    echo ❌ ERROR: main.py not found in current directory
    echo Current directory: %cd%
    pause
    exit /b 1
)

REM Check if tools folder exists
if not exist "tools" (
    echo ❌ ERROR: tools folder not found
    echo PyInstaller needs this folder for --add-data
    pause
    exit /b 1
)

echo ✅ Pre-build checks passed
echo.
echo Installing/Updating PyInstaller...
python -m pip install --upgrade pyinstaller
if %errorlevel% neq 0 (
    echo ❌ Failed to install PyInstaller
    pause
    exit /b 1
)
echo.

echo Building executable...
echo (This may take 1-2 minutes)
echo.

REM Clean previous builds
if exist "build" rmdir /S /Q build
if exist "dist" rmdir /S /Q dist
if exist "RevitMCP_Server.spec" del /Q RevitMCP_Server.spec

REM Build with PyInstaller
python -m PyInstaller --noconfirm --onefile --console --clean ^
--name "RevitMCP_Server" ^
--add-data "tools;tools" ^
--hidden-import "uvicorn" ^
--hidden-import "uvicorn.loops" ^
--hidden-import "uvicorn.loops.auto" ^
--hidden-import "uvicorn.protocols" ^
--hidden-import "uvicorn.protocols.http" ^
--hidden-import "uvicorn.protocols.http.auto" ^
--hidden-import "uvicorn.protocols.websockets" ^
--hidden-import "uvicorn.protocols.websockets.auto" ^
--hidden-import "uvicorn.lifespan" ^
--hidden-import "uvicorn.lifespan.on" ^
--collect-all "anthropic" ^
--collect-all "httpx" ^
--collect-all "fastapi" ^
main.py

if %errorlevel% neq 0 (
    echo.
    echo ❌ BUILD FAILED - PyInstaller returned error code %errorlevel%
    echo.
    echo Common issues:
    echo 1. Missing dependencies - run: pip install -r requirements.txt
    echo 2. Corrupted packages - try: pip install --upgrade --force-reinstall pyinstaller
    echo 3. Antivirus blocking PyInstaller
    echo.
    pause
    exit /b 1
)

echo.
if exist "dist\RevitMCP_Server.exe" (
    echo ✅ BUILD SUCCESSFUL!
    echo.
    echo Moving executable to current folder...
    move /Y "dist\RevitMCP_Server.exe" ".\RevitMCP_Server.exe"
    
    echo Cleaning up build artifacts...
    if exist "build" rmdir /S /Q build
    if exist "dist" rmdir /S /Q dist
    if exist "RevitMCP_Server.spec" del /Q RevitMCP_Server.spec
    
    echo.
    echo ==========================================
    echo   ✅ BUILD COMPLETE!
    echo   Run: RevitMCP_Server.exe
    echo ==========================================
) else (
    echo ❌ BUILD FAILED - Executable not found
    echo The build completed but dist\RevitMCP_Server.exe was not created
    echo.
    echo Check the output above for errors
)

echo.
pause
