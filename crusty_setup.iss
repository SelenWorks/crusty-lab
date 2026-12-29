[Setup]
; Independent v2.3 AppId & DefaultDirName so CRUSTY LAB v2.3 can coexist side-by-side with earlier releases without overwriting them!
AppId={{E58B3F02-7D6C-49A4-BA23-8F4C6D9E5A32}
AppName=CRUSTY LAB v2.3
AppVersion=2.3.0
AppPublisher=SelenWorks
AppPublisherURL=https://github.com/SelenWorks/crusty-lab
DefaultDirName={localappdata}\CRUSTY LAB v2.3
DefaultGroupName=CRUSTY LAB v2.3
PrivilegesRequired=lowest
OutputDir=dist
OutputBaseFilename=CRUSTY_LAB_v2.3_Setup
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\CRUSTY LAB.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut (CRUSTY LAB v2.3)"; GroupDescription: "Additional shortcuts:"

[Files]
Source: "dist\CRUSTY LAB\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\CRUSTY LAB v2.3"; Filename: "{app}\CRUSTY LAB.exe"
Name: "{group}\Uninstall CRUSTY LAB v2.3"; Filename: "{uninstallexe}"
Name: "{autodesktop}\CRUSTY LAB v2.3"; Filename: "{app}\CRUSTY LAB.exe"; Tasks: desktopicon

; Note: If a future release switches to in-place upgrade over v2.0, uncomment [InstallDelete] below
; to remove the legacy unversioned shortcut and prevent duplicate shortcuts pointing to the same exe:
; [InstallDelete]
; Type: files; Name: "{autodesktop}\CRUSTY LAB.lnk"

[Run]
Filename: "{app}\CRUSTY LAB.exe"; Description: "Launch CRUSTY LAB v2.3"; Flags: nowait postinstall skipifsilent
