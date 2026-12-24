from pathlib import Path
import shutil,zipfile,sys
from split_runtime import group,app_files
base=Path('Distribuicao/Basico')
assert Path('Distribuicao/modules.json').exists(), 'Execute split_runtime.py primeiro'
base.mkdir(exist_ok=True,parents=True)
shutil.copy('Instalador/Instalar.cmd',base)
s=Path(__file__).with_name('instalar.ps1').read_text(encoding='utf-8-sig')
s=s.replace('foreach($venv in @(".venv","motor\\voz"))','foreach($venv in @(".venv"))')
s=s.replace('$shortcut=','''[IO.File]::WriteAllText("$root\\module-source.txt",[IO.Path]::GetFullPath("$PSScriptRoot\\..\\Modulos"),[Text.UTF8Encoding]::new($false))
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
