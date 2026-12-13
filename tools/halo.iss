#define HaloVersion GetEnv("HALO_DESKTOP_VERSION")
[Setup]
AppId=Adhyan25.HALO
AppName=HALO
AppVersion={#HaloVersion}
AppPublisher=HALO
AppPublisherURL=https://github.com/Adhyan-25/HALO
DefaultDirName={localappdata}\Programs\HALO
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
MinVersion=10.0
DisableProgramGroupPage=yes
DisableDirPage=yes
WizardStyle=modern
SetupIconFile=..\build\desktop\halo.ico
UninstallDisplayIcon={app}\HALO.exe
OutputDir=..\dist
OutputBaseFilename=HALO-Setup
AppMutex=Local\Relay.Desktop
CloseApplications=no
Compression=lzma2/fast
SolidCompression=yes

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Dirs]
Name: "{app}\engine\runtime"

[Files]
Source: "..\dist\HALO.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\Third-Party-Notices.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\engine\*"; DestDir: "{app}\engine"; Flags: ignoreversion recursesubdirs
Source: "..\build\WebView2.exe"; Flags: dontcopy

[Icons]
Name: "{userprograms}\HALO"; Filename: "{app}\HALO.exe"
Name: "{userdesktop}\HALO"; Filename: "{app}\HALO.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\HALO.exe"; Description: "Open HALO"; Flags: postinstall nowait skipifsilent

[Code]
function HasWebView: Boolean;
var
  Version: String;
  Key: String;
begin
  Key := 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';
  Result := (RegQueryStringValue(HKLM32, Key, 'pv', Version) or
             RegQueryStringValue(HKCU, Key, 'pv', Version)) and
             (Version <> '') and (Version <> '0.0.0.0');
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  Result := '';
  if HasWebView then exit;
  Result := 'HALO needs Microsoft Edge WebView2. Connect to the internet and retry setup.';
  ExtractTemporaryFile('WebView2.exe');
  if Exec(ExpandConstant('{tmp}\WebView2.exe'), '/silent /install', '', SW_HIDE,
          ewWaitUntilTerminated, Code) and HasWebView then Result := '';
end;
