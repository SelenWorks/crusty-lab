[Setup]
; Independent v2.1 AppId & DefaultDirName so CRUSTY LAB v2.1 can coexist side-by-side with v2.0 without overwriting it!
AppId={{D47A2E91-6C5B-48F3-A912-7E3B5C8D4F21}
AppName=CRUSTY LAB v2.1
AppVersion=2.1
AppPublisher=SelenWorks
AppPublisherURL=https://github.com/SelenWorks/crusty-lab
DefaultDirName={localappdata}\CRUSTY LAB v2.1
DefaultGroupName=CRUSTY LAB v2.1
PrivilegesRequired=lowest
OutputDir=dist
OutputBaseFilename=CRUSTY_LAB_v2.1_Setup
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\CRUSTY LAB.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut (CRUSTY LAB v2.1)"; GroupDescription: "Additional shortcuts:"

[Files]
Source: "dist\CRUSTY LAB\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\CRUSTY LAB v2.1"; Filename: "{app}\CRUSTY LAB.exe"
Name: "{group}\Uninstall CRUSTY LAB v2.1"; Filename: "{uninstallexe}"
Name: "{autodesktop}\CRUSTY LAB v2.1"; Filename: "{app}\CRUSTY LAB.exe"; Tasks: desktopicon

; Note: If a future release switches to in-place upgrade over v2.0, uncomment [InstallDelete] below
; to remove the legacy unversioned shortcut and prevent duplicate shortcuts pointing to the same exe:
; [InstallDelete]
; Type: files; Name: "{autodesktop}\CRUSTY LAB.lnk"

[Run]
Filename: "{app}\CRUSTY LAB.exe"; Description: "Launch CRUSTY LAB v2.1"; Flags: nowait postinstall skipifsilent
