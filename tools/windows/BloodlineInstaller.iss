; SourceDir, OutputDir, AppVersion and AssetName are supplied by the build wrapper.
[Setup]
AppId={{7F6EE29B-9691-4A9D-B7A5-356C33DB4638}
AppName=Bloodline Launcher
AppVersion={#AppVersion}
AppPublisher=Bloodline Launcher contributors
DefaultDirName={localappdata}\Programs\Bloodline Launcher
DefaultGroupName=Bloodline Launcher
PrivilegesRequired=lowest
OutputDir={#OutputDir}
OutputBaseFilename={#AssetName}
Compression=lzma2
SolidCompression=yes
UninstallDisplayIcon={app}\BloodlineLauncher.exe
DisableProgramGroupPage=yes
CloseApplications=no
RestartApplications=no
WizardStyle=modern

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Bloodline Launcher"; Filename: "{app}\BloodlineLauncher.exe"; Check: not WizardSilent

[Run]
Filename: "{app}\BloodlineLauncher.exe"; Description: "Launch Bloodline Launcher"; Flags: nowait postinstall skipifsilent
