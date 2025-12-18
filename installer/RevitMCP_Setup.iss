; RevitMCP Installer Script (Inno Setup)
;
; This creates a professional Windows installer that:
; 1. Installs RevitMCP files
; 2. Downloads/installs Python if needed
; 3. Sets up the AI render environment
;
; To build: Download Inno Setup from https://jrsoftware.org/isinfo.php
;           Open this file and click Build > Compile

#define MyAppName "RevitMCP"
#define MyAppVersion "1.0"
#define MyAppPublisher "Your Company"
#define MyAppURL "https://yourwebsite.com"

[Setup]
AppId={{A1B2C3D4-E5F6-7890-ABCD-EF1234567890}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
DefaultDirName=C:\RevitMCP
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
OutputDir=output
OutputBaseFilename=RevitMCP_Setup
Compression=lzma
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
; Main application files
Source: "..\bin\RevitMCP.dll"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\bin\RevitAI_Brain.exe"; DestDir: "{app}"; Flags: ignoreversion

; Render server files
Source: "..\server\*"; DestDir: "{app}\server"; Flags: ignoreversion recursesubdirs

; Embedded Python (download from python.org/downloads/windows/ - "embeddable package")
Source: "python-3.11.7-embed-amd64\*"; DestDir: "{app}\python"; Flags: ignoreversion recursesubdirs

; Revit addin manifest
Source: "RevitMCP.addin"; DestDir: "{userappdata}\Autodesk\Revit\Addins\2024"; Flags: ignoreversion

[Run]
; Setup the render environment after installation
Filename: "{app}\server\setup_render_env.bat"; Description: "Setup AI Render Environment"; Flags: postinstall runascurrentuser waituntilterminated

[Code]
// Check if Python is available (either system or embedded)
function IsPythonAvailable(): Boolean;
var
  ResultCode: Integer;
begin
  // Check embedded Python first
  if FileExists(ExpandConstant('{app}\python\python.exe')) then
  begin
    Result := True;
    Exit;
  end;

  // Check system Python
  Result := Exec('python', '--version', '', SW_HIDE, ewWaitUntilTerminated, ResultCode) and (ResultCode = 0);
end;

// Update PATH to include embedded Python
procedure CurStepChanged(CurStep: TSetupStep);
var
  PythonPath: String;
begin
  if CurStep = ssPostInstall then
  begin
    PythonPath := ExpandConstant('{app}\python');
    // Add to user PATH for this session
    SetEnvironmentVariable('PATH', PythonPath + ';' + GetEnv('PATH'));
  end;
end;
