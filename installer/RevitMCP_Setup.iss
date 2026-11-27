; RevitMCP Installer Script (Inno Setup)
;
; This creates a professional Windows installer that:
; 1. Installs RevitMCP Revit plugin
; 2. Installs RevitAI Brain (MCP server)
; 3. Installs RevitMCP Enhancer (AI enhancement server)
;
; To build: Download Inno Setup from https://jrsoftware.org/isinfo.php
;           Open this file and click Build > Compile
;
; NOTE: Total install size is ~10-12GB due to PyTorch and AI models

#define MyAppName "RevitMCP"
#define MyAppVersion "1.0"
#define MyAppPublisher "RevitMCP"
#define MyAppURL ""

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
OutputBaseFilename=RevitMCP_Setup_v{#MyAppVersion}_build
; Fast compression for development (change to lzma2/ultra64 for production)
Compression=lzma2/fast
SolidCompression=no
WizardStyle=modern
PrivilegesRequired=admin
; Show disk space requirements
DiskSpanning=yes
MinVersion=10.0

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Types]
Name: "full"; Description: "Full installation (Brain + Enhancer)"
Name: "compact"; Description: "Compact (Brain only, no AI enhancement)"
Name: "custom"; Description: "Custom installation"; Flags: iscustom

[Components]
Name: "core"; Description: "RevitMCP Core (Revit Plugin)"; Types: full compact custom; Flags: fixed
Name: "brain"; Description: "RevitAI Brain (MCP Server)"; Types: full compact custom; Flags: fixed
Name: "enhancer"; Description: "RevitMCP Enhancer (AI Image Enhancement ~5GB)"; Types: full custom

[Files]
; === Revit Plugin ===
; The main DLL that loads into Revit
Source: "..\bin\RevitMCP_core.dll"; DestDir: "{app}"; DestName: "RevitMCP.dll"; Flags: ignoreversion; Components: core
Source: "..\bin\RevitMCP_core.deps.json"; DestDir: "{app}"; Flags: ignoreversion skipifsourcedoesntexist; Components: core
; Dependencies
Source: "..\bin\Newtonsoft.Json.dll"; DestDir: "{app}"; Flags: ignoreversion skipifsourcedoesntexist; Components: core
Source: "..\bin\Microsoft.Web.WebView2.Core.dll"; DestDir: "{app}"; Flags: ignoreversion skipifsourcedoesntexist; Components: core
Source: "..\bin\Microsoft.Web.WebView2.WinForms.dll"; DestDir: "{app}"; Flags: ignoreversion skipifsourcedoesntexist; Components: core
Source: "..\bin\Microsoft.Web.WebView2.Wpf.dll"; DestDir: "{app}"; Flags: ignoreversion skipifsourcedoesntexist; Components: core

; === UI Files (for ChatPanel) ===
Source: "..\RevitMCP_core\UI\index.html"; DestDir: "{app}\ui"; Flags: ignoreversion; Components: core

; === RevitAI Brain (MCP Server) ===
; Standalone exe with all dependencies
Source: "..\server\dist\RevitAI_Brain\*"; DestDir: "{app}\Brain"; Flags: ignoreversion recursesubdirs; Components: brain

; === RevitMCP Enhancer (AI Server) ===
; Standalone exe with PyTorch, diffusers, etc
Source: "..\server\dist\enhancer\*"; DestDir: "{app}\Enhancer"; Flags: ignoreversion recursesubdirs; Components: enhancer

; === Revit Addin Manifest ===
; This tells Revit to load our plugin
; Supports Revit 2024-2027
Source: "RevitMCP.addin"; DestDir: "{userappdata}\Autodesk\Revit\Addins\2024"; Flags: ignoreversion; Components: core
Source: "RevitMCP.addin"; DestDir: "{userappdata}\Autodesk\Revit\Addins\2025"; Flags: ignoreversion; Components: core
Source: "RevitMCP.addin"; DestDir: "{userappdata}\Autodesk\Revit\Addins\2026"; Flags: ignoreversion; Components: core
Source: "RevitMCP.addin"; DestDir: "{userappdata}\Autodesk\Revit\Addins\2027"; Flags: ignoreversion; Components: core
[Icons]
; Start menu shortcuts
Name: "{group}\RevitMCP Enhancer"; Filename: "{app}\Enhancer\enhancer.exe"; Components: enhancer
Name: "{group}\RevitAI Brain"; Filename: "{app}\Brain\RevitAI_Brain.exe"; Components: brain
Name: "{group}\Uninstall RevitMCP"; Filename: "{uninstallexe}"

; Desktop shortcuts (optional)
Name: "{userdesktop}\RevitMCP Enhancer"; Filename: "{app}\Enhancer\enhancer.exe"; Tasks: desktopicon; Components: enhancer

[Tasks]
Name: "desktopicon"; Description: "Create desktop shortcut for Enhancer"; GroupDescription: "Additional shortcuts:"; Components: enhancer

[Run]
; Option to start the Enhancer after installation
Filename: "{app}\Enhancer\enhancer.exe"; Description: "Launch AI Enhancer now"; Flags: nowait postinstall skipifsilent; Components: enhancer

[UninstallDelete]
; Clean up any generated files
Type: filesandordirs; Name: "{app}\logs"
Type: filesandordirs; Name: "{app}\cache"

[Messages]
WelcomeLabel2=This will install [name/ver] on your computer.%n%nRevitMCP provides AI-powered assistance for Autodesk Revit, including:%n%n- AI Brain: MCP server for Claude/LLM integration%n- AI Enhancer: Image enhancement with Stable Diffusion%n%nTotal disk space required: ~10-12 GB

[Code]
// Check if Revit is installed by looking for registry keys
function IsRevitInstalled(): Boolean;
begin
  // Check if any Revit 2024-2027 registry key exists
  Result := RegKeyExists(HKLM, 'SOFTWARE\Autodesk\Revit\2027')
         or RegKeyExists(HKLM, 'SOFTWARE\Autodesk\Revit\2026')
         or RegKeyExists(HKLM, 'SOFTWARE\Autodesk\Revit\2025')
         or RegKeyExists(HKLM, 'SOFTWARE\Autodesk\Revit\2024');
end;

function InitializeSetup(): Boolean;
begin
  Result := True;
  if not IsRevitInstalled() then
  begin
    if MsgBox('Autodesk Revit was not detected on this system. RevitMCP requires Revit 2024-2027.' + #13#10 + #13#10 + 'Continue installation anyway?', mbConfirmation, MB_YESNO) = IDNO then
    begin
      Result := False;
    end;
  end;
end;

// Show progress during large file extraction
procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssInstall then
  begin
    WizardForm.StatusLabel.Caption := 'Installing RevitMCP (this may take several minutes due to large AI models)...';
  end;
end;
