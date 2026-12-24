# Per-user installation, never overwrite an existing workspace.
$ErrorActionPreference="Stop"
$root=Join-Path $env:LOCALAPPDATA "Programs\ChillStudio"
if(Test-Path $root){throw "A pasta $root já existe. Preserve a instalação existente."}
New-Item -ItemType Directory -Path $root | Out-Null
tar.exe -xf "$PSScriptRoot\Studio.zip" -C $root
if($LASTEXITCODE){throw "Falha ao extrair o Studio"}
foreach($venv in @(".venv","motor\voz")){
  [IO.File]::WriteAllText("$root\$venv\pyvenv.cfg","home = $root\runtime`ninclude-system-site-packages = false`nversion = 3.12.6`n",[Text.UTF8Encoding]::new($false))
}
$shortcut=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath("Desktop")+"\Chill Studio.lnk")
$shortcut.TargetPath="$root\Chill Studio.exe"
$shortcut.WorkingDirectory=$root
$shortcut.Save()
Start-Process -FilePath "$root\Chill Studio.exe" -WindowStyle Normal
