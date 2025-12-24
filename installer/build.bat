@echo off
REM RevitMCP Build Script
REM Builds the installer using Inno Setup
REM
REM Prerequisites:
REM   1. Inno Setup installed (https://jrsoftware.org/isinfo.php)
REM   2. PyInstaller builds completed for Brain and Enhancer
REM   3. Revit plugin compiled

echo ========================================
echo RevitMCP Installer Build Script
echo ========================================

REM Check for Inno Setup
set ISCC="C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
if not exist %ISCC% (
    echo ERROR: Inno Setup not found at %ISCC%
    echo Please install from https://jrsoftware.org/isinfo.php
    exit /b 1
)

REM Check for built components
if not exist "..\bin\RevitMCP_core.dll" (
    echo WARNING: Revit plugin DLL not found at ..\bin\RevitMCP_core.dll
    echo Building with available components...
)

if not exist "..\server\dist\RevitAI_Brain" (
    echo WARNING: RevitAI Brain not built
    echo Run: cd ..\server ^&^& pyinstaller brain.spec
)

if not exist "..\server\dist\enhancer" (
    echo WARNING: Enhancer not built
    echo Run: cd ..\server ^&^& pyinstaller enhancer.spec
)

echo.
echo Building installer...
%ISCC% RevitMCP_Setup.iss

if %ERRORLEVEL% EQU 0 (
    echo.
    echo ========================================
    echo BUILD SUCCESSFUL
    echo Installer created in: output\
    echo ========================================
) else (
    echo.
    echo BUILD FAILED with error code %ERRORLEVEL%
    exit /b %ERRORLEVEL%
)
