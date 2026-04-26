; Inno Setup Script for Attendance Marker
; Creates a professional Windows installer with shortcuts and uninstaller
;
; Prerequisites:
;   1. Build the app first using: pyinstaller att_cv.spec
;   2. Install Inno Setup from: https://jrsoftware.org/isinfo.php
;   3. Open this file in Inno Setup and click "Compile"

[Setup]
AppName=Attendance Marker
AppVersion=1.0.0
AppPublisher=Jayesh Ranjan
AppPublisherURL=https://github.com/jayeshhranjan
DefaultDirName={autopf}\AttendanceMarker
DefaultGroupName=Attendance Marker
OutputDir=installer_output
OutputBaseFilename=AttendanceMarker_Setup_v1.0.0
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; Uncomment the next line if you have an icon file:
; SetupIconFile=app_icon.ico

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; Include everything from the PyInstaller output directory
Source: "dist\AttendanceMarker\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; Start Menu shortcut
Name: "{group}\Attendance Marker"; Filename: "{app}\AttendanceMarker.exe"; WorkingDir: "{app}"
Name: "{group}\Uninstall Attendance Marker"; Filename: "{uninstallexe}"
; Desktop shortcut (optional, user can choose during install)
Name: "{autodesktop}\Attendance Marker"; Filename: "{app}\AttendanceMarker.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
; Offer to launch the app after installation
Filename: "{app}\AttendanceMarker.exe"; Description: "Launch Attendance Marker"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Clean up the data directory on uninstall (user-created data)
; Comment these out if you want to preserve data after uninstall
Type: filesandordirs; Name: "{app}\data"
Type: filesandordirs; Name: "{app}\__pycache__"
