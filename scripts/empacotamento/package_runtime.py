from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import sys,shutil
out=Path('Instalador')
out.mkdir(exist_ok=True)
shutil.copy(Path(__file__).with_name('instalar.ps1'),out)
(out/'Instalar.cmd').write_text('@echo off\npowershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0instalar.ps1"\nif errorlevel 1 pause\n')
with ZipFile(out/'Studio.zip','w',ZIP_DEFLATED,compresslevel=1) as z:
 def tree(src,target,skip=()):
    for f in Path(src).rglob('*'):
        rel=f.relative_to(src)
        if set(rel.parts).intersection((*skip,'__pycache__','.git')) or f.suffix=='.pyc':continue
        if f.is_file():z.write(f,Path(target)/rel)
 r=Path(sys.base_prefix)
 for pattern in ('*.dll','python.exe','LICENSE*'):
    for f in r.glob(pattern):z.write(f,'runtime/'+f.name)
 tree(r/'Lib','runtime/Lib',('site-packages','test','idlelib','ensurepip'))
 tree(r/'DLLs','runtime/DLLs')
 for v in ['.venv','motor/voz']:
    z.write(v+'/Scripts/python.exe')
    tree(v+'/Lib/site-packages',v+'/Lib/site-packages',('pip','playwright','pytest'))
 for v in ['clipsmith/scripts','clipsmith/assets','motor/palco','motor/Rhubarb-Lip-Sync-1.14.0-Windows']:tree(v,v)
 for v in ['clipsmith/config.default.yaml','clipsmith/LICENSE','motor/*.py','motor/Godot*.exe','motor/*.onnx','motor/*.bin']:
    for f in Path().glob(v):z.write(f)
 for exe in ['ffmpeg.exe','ffprobe.exe']:z.write(shutil.which(exe),'bin/'+exe)
 tree(Path.home()/'.cache/huggingface/hub/models--Systran--faster-whisper-base','hf/hub/models--Systran--faster-whisper-base')
 z.mkdir('fila/')
