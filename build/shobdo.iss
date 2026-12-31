#define V "1.0.2"
[Setup]
AppId={{6B0B9A52-5C0B-4B7E-9C39-5B0D1E7A51D4}
AppName=Shobdo
AppVersion={#V}
AppVerName=Shobdo {#V}
AppPublisher=Shobdo
AppPublisherURL=https://github.com/rokonmd111/shobdo
AppSupportURL=https://github.com/rokonmd111/shobdo/issues
LicenseFile=setup-license.txt
DefaultDirName={autopf}\Shobdo
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputDir=..\release
OutputBaseFilename=Shobdo-Setup-{#V}
SetupIconFile=shobdo.ico
UninstallDisplayIcon={app}\Shobdo.exe
UninstallDisplayName=Shobdo
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
LZMAUseSeparateProcess=yes
CloseApplications=yes
AppMutex=Local\ShobdoSubtitleApp

[Tasks]
Name: desktopicon; Description: "Put a Shobdo icon on the desktop"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\out\Shobdo\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "..\redist\MicrosoftEdgeWebview2Setup.exe"; Flags: dontcopy

[Icons]
Name: "{autoprograms}\Shobdo"; Filename: "{app}\Shobdo.exe"
Name: "{autodesktop}\Shobdo"; Filename: "{app}\Shobdo.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Shobdo.exe"; Description: "Open Shobdo now"; Flags: nowait postinstall skipifsilent

[Code]
function HasWebView2: Boolean;
var
  V, K: String;
begin
  K := 'Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';
  Result := (RegQueryStringValue(HKLM, 'SOFTWARE\WOW6432Node\' + K, 'pv', V) and (V <> '') and (V <> '0.0.0.0'))
    or (RegQueryStringValue(HKCU, 'Software\' + K, 'pv', V) and (V <> '') and (V <> '0.0.0.0'));
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Code: Integer;
begin
  if (CurStep = ssPostInstall) and not HasWebView2 then
  begin
    WizardForm.StatusLabel.Caption := 'Installing Microsoft Edge WebView2, which Shobdo needs to show its window...';
    ExtractTemporaryFile('MicrosoftEdgeWebview2Setup.exe');
    if not Exec(ExpandConstant('{tmp}\MicrosoftEdgeWebview2Setup.exe'), '/silent /install', '', SW_HIDE, ewWaitUntilTerminated, Code) or not HasWebView2 then
      SuppressibleMsgBox('Microsoft Edge WebView2 could not be installed. Connect to the internet and run this setup again.', mbError, MB_OK, IDOK);
  end;
end;

procedure CurUninstallStepChanged(Step: TUninstallStep);
var
  D: String;
begin
  D := ExpandConstant('{localappdata}\Shobdo');
  if (Step = usPostUninstall) and DirExists(D) then
    if SuppressibleMsgBox('Also delete the speech model, History and settings? Your exported SRT files stay.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES then
      DelTree(D, True, True, True);
end;
