[Setup]
AppName=My Todo
AppVersion=1.0.0
DefaultDirName={autopf}\MyTodo
DefaultGroupName=My Todo
OutputDir=installer
OutputBaseFilename=MyTodo_Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "其他图标:"; Flags: unchecked

[Files]
Source: "dist\MyTodo.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\My Todo"; Filename: "{app}\MyTodo.exe"
Name: "{autodesktop}\My Todo"; Filename: "{app}\MyTodo.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\MyTodo.exe"; Description: "运行程序"; Flags: nowait postinstall skipifsilent
