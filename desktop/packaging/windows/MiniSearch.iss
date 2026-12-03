; Build the portable app first with: python desktop/build.py --target windows
; Then open this file in Inno Setup 6 and compile.
;
; This is a per-user install: no administrator prompt and no Program Files
; write access. WebView2 is available on current Windows 10/11; if you need a
; fully offline Windows 10 installer, bundle Microsoft's fixed WebView2
; runtime as described in desktop/README.md.

#define MyAppName "MiniSearch"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "MiniSearch contributors"
#define MyAppExeName "MiniSearch.exe"

[Setup]
AppId={{5B8B56E8-2DA6-4C9F-93D4-8A2C4A76D5B1}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=..\..\dist
OutputBaseFilename=MiniSearch-{#MyAppVersion}-windows-x64-setup
Compression=lzma
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#MyAppExeName}

[Files]
Source: "..\..\dist\MiniSearch\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent
