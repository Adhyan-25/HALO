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
Name: "ollama"; Description: "Download and install Ollama for local models (2.04 GB, internet required)"; Check: NeedsOllama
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
var
  OllamaPage: TDownloadWizardPage;

function NeedsOllama: Boolean;
var
  Location: String;
begin
  Result := not FileExists(ExpandConstant('{localappdata}\Programs\Ollama\ollama.exe')) and
            (FileSearch('ollama.exe', GetEnv('PATH')) = '');
  if Result and RegQueryStringValue(HKCU,
      'Software\Microsoft\Windows\CurrentVersion\Uninstall\{44E83376-CE68-45EB-8FC1-393500EB558C}_is1',
      'InstallLocation', Location) then
    Result := not FileExists(AddBackslash(Location) + 'ollama.exe');
end;

procedure InitializeWizard;
begin
  OllamaPage := CreateDownloadPage('Setting up Ollama',
    'Downloading the official Windows installer. Model files are chosen separately in HALO.', nil);
  OllamaPage.ShowBaseNameInsteadOfUrl := True;
end;

function InstallOllama: String;
var
  Code: Integer;
begin
  Result := '';
  if not WizardIsTaskSelected('ollama') or not NeedsOllama then exit;
  OllamaPage.Clear;
  OllamaPage.Add('https://github.com/ollama/ollama/releases/download/v0.40.22/OllamaSetup.exe',
    'OllamaSetup.exe', '540e14f8a23d49aa0af3fdcd558e920834482b0c8dfcb8d61ae6356a923dd988');
  OllamaPage.Show;
  try
    try
      OllamaPage.Download;
    except
      Log(GetExceptionMessage);
      Result := 'Ollama download or verification failed. Retry or go back and clear the Ollama option.';
      exit;
    end;
    if NeedsOllama then begin
      OllamaPage.SetText('Installing Ollama for this Windows account...', '');
      if not Exec(ExpandConstant('{tmp}\OllamaSetup.exe'), '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART',
                  '', SW_HIDE, ewWaitUntilTerminated, Code) or (Code <> 0) or NeedsOllama then
        Result := 'Ollama setup failed. Check free space and retry, or go back and clear the Ollama option.';
    end;
  finally
    OllamaPage.Hide;
  end;
end;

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
  Result := InstallOllama;
  if (Result <> '') or HasWebView then exit;
  Result := 'HALO needs Microsoft Edge WebView2. Connect to the internet and retry setup.';
  ExtractTemporaryFile('WebView2.exe');
  if Exec(ExpandConstant('{tmp}\WebView2.exe'), '/silent /install', '', SW_HIDE,
          ewWaitUntilTerminated, Code) and HasWebView then Result := '';
end;
