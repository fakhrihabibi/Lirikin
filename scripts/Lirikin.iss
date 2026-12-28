; Inno Setup 6 Script for Lirikin (Per-User Installation, Preserves %LOCALAPPDATA%\Lirikin)
#define MyAppName "Lirikin"
#define MyAppVersion "1.1.0"
#define MyAppPublisher "Lirikin"
#define MyAppExeName "Lirikin.exe"

[Setup]
AppId={{8BB59E98-4B57-4952-9BB9-E1C2EB87F99D}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
PrivilegesRequired=lowest
LicenseFile=..\LICENSE
OutputDir=..\dist\release
OutputBaseFilename=Lirikin-Setup-x64
SetupIconFile=..\assets\lirikin.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\{#MyAppExeName}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "startupicon"; Description: "Run Lirikin automatically at Windows startup"; GroupDescription: "Startup:"; Flags: unchecked

[Files]
Source: "..\dist\release\Lirikin\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Lirikin"; ValueData: """{app}\{#MyAppExeName}"""; Flags: uninsdeletevalue; Tasks: startupicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
