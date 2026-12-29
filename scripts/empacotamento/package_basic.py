from pathlib import Path
import json,shutil,zipfile
from split_runtime import group,app_files
base=Path('Distribuicao/Basico')
versao=json.loads(Path('frontend/src-tauri/tauri.conf.json').read_text(encoding='utf8'))['version']
assert Path('Distribuicao/modules.json').exists(), 'Execute split_runtime.py primeiro'
base.mkdir(exist_ok=True,parents=True)
shutil.copy('Instalador/Instalar.cmd',base)
s=Path(__file__).with_name('instalar.ps1').read_text(encoding='utf-8-sig')
s=s.replace('foreach($venv in @(".venv","motor\\voz"))','foreach($venv in @(".venv"))')
# Sem a pasta Modulos ao lado, os recursos vêm da release da mesma versão: o SHA-256 precisa bater.
s=s.replace('$shortcut=','''$modules=[IO.Path]::GetFullPath("$PSScriptRoot\\..\\Modulos")
if(!(Test-Path $modules)){$modules="https://github.com/e17gomes/chill-studio/releases/download/v'''+versao+'''"}
[IO.File]::WriteAllText("$root\\module-source.txt",$modules,[Text.UTF8Encoding]::new($false))
$shortcut=''')
(base/'instalar.ps1').write_text(s,encoding='utf-8-sig')
with zipfile.ZipFile('Instalador/Studio.zip') as src,zipfile.ZipFile(base/'Studio.zip','w',zipfile.ZIP_DEFLATED,compresslevel=6) as out:
    for i in src.infolist():
        if group(i.filename)!='base':continue
        if i.filename=='Chill Studio.exe':out.write('frontend/src-tauri/target/release/chill-studio.exe',i.filename)
        # O código vem do repositório, inclusive quando o pacote legado ainda traz os .py na raiz.
        elif i.filename.startswith('backend/') or '/' not in i.filename and i.filename.endswith(('.py','.md')):continue
        else:out.writestr(i.filename,src.read(i))
    for f in app_files():out.write(f)
    out.write('docs/DESKTOP.md','DESKTOP.md')
    if Path('Distribuicao/modules.json').exists():out.write('Distribuicao/modules.json','modules.json')
    else:out.writestr('modules.json','{}')
    print(sum(i.file_size for i in out.infolist()))
print((base/'Studio.zip').stat().st_size)
with zipfile.ZipFile('Distribuicao/ChillStudio-Windows.zip','w') as z:
    for f in ('Instalar.cmd','instalar.ps1','Studio.zip'):z.write(base/f,f)
