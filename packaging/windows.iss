[Setup]
AppId=CodexLens.ZHOUFUXING123
AppName=Codex Lens
AppVersion={#Version}
AppPublisher=Codex Lens contributors
AppPublisherURL=https://github.com/ZHOUFUXING123/codex-lens
DefaultDirName={localappdata}\Programs\Codex Lens
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
WizardStyle=modern
SetupIconFile=..\build\lens.ico
UninstallDisplayIcon={app}\Codex Lens.exe
OutputDir=..\dist
OutputBaseFilename=Codex-Lens-{#Version}-Windows-x64
Compression=lzma2
SolidCompression=yes
[Files]
Source: "..\build\app\Codex Lens\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
[Icons]
Name: "{userprograms}\Codex Lens"; Filename: "{app}\Codex Lens.exe"
[Run]
Filename: "{app}\Codex Lens.exe"; Description: "Open Codex Lens"; Flags: nowait postinstall skipifsilent
