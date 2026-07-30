#ifndef AppVersion
#define AppVersion "0.3.2"
#endif

#ifndef SourceDir
#define SourceDir "..\dist\HefePDF"
#endif

#ifndef OutputDir
#define OutputDir "..\dist\installer"
#endif

#define AppName "HEFE PDF"
#define AppPublisher "HEFE"
#define AppExeName "HefePDF.exe"

[Setup]
AppId={{CB7824D8-3483-4731-91F4-FB4A3E90BB6F}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\HEFE PDF
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputDir={#OutputDir}
OutputBaseFilename=HefePDF-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin
UninstallDisplayIcon={app}\{#AppExeName}
CloseApplications=yes
CloseApplicationsFilter={#AppExeName}
SetupLogging=yes

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "virtualprinter"; Description: "Instalar ou atualizar a impressora virtual HEFE PDF"; GroupDescription: "Componentes"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
Type: files; Name: "{app}\HefePdf.PrintSupport.msix"
Type: files; Name: "{app}\hefe-pdf-print-support.cer"

[Icons]
Name: "{group}\HEFE PDF"; Filename: "{app}\{#AppExeName}"
Name: "{group}\Desinstalar HEFE PDF"; Filename: "{uninstallexe}"
Name: "{autodesktop}\HEFE PDF"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\install_virtual_printer.ps1"" -ApplicationPath ""{app}\{#AppExeName}"""; StatusMsg: "Instalando a impressora virtual HEFE PDF..."; Flags: runasoriginaluser runhidden waituntilterminated; Check: ShouldInstallVirtualPrinter
Filename: "{app}\{#AppExeName}"; Description: "Abrir HEFE PDF"; Flags: nowait postinstall skipifsilent unchecked

[UninstallRun]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\uninstall_virtual_printer.ps1"""; Flags: runhidden waituntilterminated

[Code]
const
  MinimumApplicationBuild = 22000;

function GetWindowsBuild(): Integer;
var
  BuildText: String;
begin
  Result := 0;
  if RegQueryStringValue(
    HKLM,
    'SOFTWARE\Microsoft\Windows NT\CurrentVersion',
    'CurrentBuildNumber',
    BuildText
  ) then
  begin
    Result := StrToIntDef(BuildText, 0);
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if GetWindowsBuild() < MinimumApplicationBuild then
  begin
    Result := 'O HEFE PDF requer Windows 11 21H2 ou superior.';
    Exit;
  end;
end;

function HasExistingVirtualPrinter(): Boolean;
begin
  Result :=
    FileExists(
      ExpandConstant('{localappdata}\HefePDF\virtual-printer.json')
    ) or
    DirExists(
      ExpandConstant(
        '{localappdata}\Packages\HefePdf.PrintSupport_va9mr4tk3ysqy'
      )
    );
end;

function ShouldInstallVirtualPrinter(): Boolean;
begin
  Result :=
    WizardIsTaskSelected('virtualprinter') or
    HasExistingVirtualPrinter();
end;
