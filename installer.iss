#define MyAppName "JARVIS"
#define MyAppVersion "1.2.0"
#define MyAppPublisher "JARVIS"
#define MyAppExeName "JARVIS.exe"

[Setup]
AppId={{8D12A486-35E4-4F25-9F77-2B79AA3F7C10}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\JARVIS
DefaultGroupName=JARVIS
AllowNoIcons=yes
OutputDir=release
OutputBaseFilename=JARVIS-Setup
SetupIconFile=jarvis\assets\icon.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#MyAppExeName}
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &Desktop shortcut"; GroupDescription: "Additional shortcuts:"

[Files]
Source: "dist\JARVIS\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "main.py"; DestDir: "{app}\Source"; Flags: ignoreversion
Source: "requirements.txt"; DestDir: "{app}\Source"; Flags: ignoreversion
Source: "JARVIS.spec"; DestDir: "{app}\Source"; Flags: ignoreversion
Source: "installer.iss"; DestDir: "{app}\Source"; Flags: ignoreversion
Source: "SETUP.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "Install-Prerequisites.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "jarvis\*.py"; DestDir: "{app}\Source\jarvis"; Flags: ignoreversion
Source: "jarvis\assets\*"; DestDir: "{app}\Source\jarvis\assets"; Flags: ignoreversion

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "JARVIS"; ValueData: """{app}\JARVIS.exe"" --startup"; Flags: uninsdeletevalue

[Icons]
Name: "{group}\JARVIS"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\JARVIS Setup Guide"; Filename: "{app}\SETUP.md"
Name: "{autodesktop}\JARVIS"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch JARVIS"; Flags: nowait postinstall skipifsilent
