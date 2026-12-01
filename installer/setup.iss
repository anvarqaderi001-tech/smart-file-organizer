; Inno Setup script — builds Setup.exe from dist\SmartFileOrganizer
; Compile:  iscc /DMyAppVersion=1.0.0 installer\setup.iss

#ifndef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif
#define MyAppName "Smart File Organizer"
#define MyAppExe  "SmartFileOrganizer.exe"

[Setup]
AppId={{6E2B7C3A-4F1D-4C8E-9B57-2A9D3F0E8C41}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher=anvarqaderi001-tech
AppPublisherURL=https://github.com/anvarqaderi001-tech/smart-file-organizer
DefaultDirName={autopf}\SmartFileOrganizer
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
; installs for the current user without admin rights; user can choose "all users"
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\Output
OutputBaseFilename=SmartFileOrganizer-Setup-{#MyAppVersion}
SetupIconFile=..\app\assets\icon.ico
UninstallDisplayIcon={app}\{#MyAppExe}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\SmartFileOrganizer\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExe}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent

; Your index and settings in %LOCALAPPDATA%\SmartFileOrganizer are kept on uninstall.
