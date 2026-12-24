# Execute em um processo PowerShell separado para manter as variáveis de build locais.
param([switch] $RebuildWeb,[switch] $BuildOnly)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot
Set-Location $root
if ($RebuildWeb) {
    Push-Location frontend
    try {
        npm.cmd run build
        if ($LASTEXITCODE -ne 0) {throw 'Falha no build React.'}
    } finally {Pop-Location}
}
if (!(Test-Path frontend/dist/index.html)) {throw 'Use -RebuildWeb para gerar o frontend.'}
$build="$env:LOCALAPPDATA\ChillStudio\build"
$vc="$build\Contents\VC\Tools\MSVC\14.44.35207"
$sdk="$build\c\Include\10.0.28000.0"
if (Test-Path "$vc\bin\Hostx64\x64\link.exe") {
$env:PATH="$vc\bin\Hostx64\x64;$build\bin\10.0.28000.0\x64;$env:PATH"
$env:LIB="$vc\lib\x64;$vc\lib\onecore\x64;$build\c\um\x64;$build\c\ucrt\x64"
$env:INCLUDE="$vc\include;$sdk\ucrt;$sdk\shared;$sdk\um;$sdk\winrt"
$env:RC="$build\bin\10.0.28000.0\x64\rc.exe"
$env:CC="cl.exe"

}
Push-Location frontend/src-tauri
try {
    cargo build --release --locked -j 3
    if ($LASTEXITCODE -ne 0) {throw 'Falha na compilação do Tauri.'}
    if ($BuildOnly) {return}
    Copy-Item -LiteralPath 'target/release/chill-studio.exe' -Destination "$root\Chill Studio.exe"
} finally {Pop-Location}

