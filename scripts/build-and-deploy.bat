@echo off
echo Building RevitMCP_core...
cd /d "%~dp0..\RevitMCP_core"
dotnet build -c Debug

if %ERRORLEVEL% NEQ 0 (
    echo Build failed!
    pause
    exit /b 1
)

echo.
echo Deploying to C:\RevitMCP...
powershell -ExecutionPolicy Bypass -File "%~dp0deploy.ps1"

echo.
echo Done!
pause
