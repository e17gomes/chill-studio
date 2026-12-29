"""Optional, integrity-checked runtime packs for the desktop distribution."""
import os,sys,hashlib,json,tempfile,shutil,urllib.request,zipfile,importlib.util
from pathlib import Path
from backend import ROOT as root
packs=root/'modules.json'
labels={
 'video':('Vídeo · FFmpeg','Conversão, montagem e exportação de vídeos.'),
 'cortes':('Cortes e transcrição','Clipsmith, Whisper e detecção de cenas. Requer Vídeo.'),
 'animacao':('Animação e vozes','Godot, sincronia labial e vozes locais. Requer Vídeo.')}
def ready(k):
    if k=='video':return all(shutil.which(tool) for tool in ('ffmpeg','ffprobe'))
    if k=='animacao' and not (root/'motor/supertonic3/onnx/vocoder.onnx').is_file():return False
    if packs.exists():return (root/('.installed-'+k)).is_file()
    if k=='animacao':return (root/'motor/voz/Scripts/python.exe').is_file() and bool(list(root.glob('motor/Godot*console.exe')))
    return bool(importlib.util.find_spec('faster_whisper')) and (root/'clipsmith/scripts/clipper_cli.py').is_file()

def status():
    manifest=json.loads(packs.read_text()) if packs.exists() else {}
    result=[]
    for k,(name,detail) in labels.items():
        active=ready(k)
        size=manifest.get(k,{}).get('size',0)
        src='Usando o FFmpeg do sistema' if active and k=='video' and not (root/'bin/ffmpeg.exe').exists() else ('Instalado localmente' if active else 'Opcional')
        result.append(dict(id=k,name=name,detail=detail,ready=active,size=round(size/1e6),source=src))
    return result

def install(k,source):
    if k not in labels or not packs.exists():return {'error':'Use a distribuição modular para instalar pacotes.'}
    if ready(k):return {'data':True}
    meta=json.loads(packs.read_text())[k]
    if not source:source=(root/'module-source.txt').read_text(encoding='utf-8-sig').strip()
    try:
        with tempfile.TemporaryDirectory(dir=root) as work:
            work=Path(work)
            package=work/'download.zip'
            if source.startswith('https://'):
                with urllib.request.urlopen(source.rstrip('/')+'/'+k+'.zip',timeout=60) as inp,package.open('wb') as out:
                    if not inp.url.startswith('https://'):raise ValueError()
                    while chunk:=inp.read(1024**2):
                        if out.tell()+len(chunk)>meta['size']+10000000:raise ValueError()
                        out.write(chunk)
            else:package=Path(source)/(k+'.zip')
            with package.open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=meta['sha256']:
                    return {'error':'Pacote incompatível ou incompleto. Use a mesma versão do instalador.'}
                with zipfile.ZipFile(f) as z:z.extractall(work/'stage')
            stage=work/'stage'
            if k=='animacao':
                (stage/'motor/voz/pyvenv.cfg').write_text(f'home = {root}/runtime\ninclude-system-site-packages = false\nversion = 3.12.6\n',encoding='utf8')
            for p in stage.rglob('*'):
                target=root/p.relative_to(stage)
                if p.is_dir():target.mkdir(exist_ok=True,parents=True)
                else:p.replace(target)
            if k=='cortes':os.environ['HF_HOME']=str(root/'hf')
            (root/('.installed-'+k)).touch()
            return {'data':True}
    except (OSError,ValueError,zipfile.BadZipFile):
        return {'error':f'Confira a origem de {k}.zip, a conexão e o espaço em disco.'}

def missing(route):
    required={'/criar':['video','cortes'],'/episodio':['video','animacao'],'/api/diretor/gerar':['video','animacao'],'/api/diretor/previa':['video','animacao'],'/api/diretor/personagem':['video','animacao'],'/api/diretor/montar':['video'],'/api/diretor/clipe':['video'],'/api/diretor/narracao':['video'],'/api/diretor/antonio':['video'],'/api/dark/gerar':['video'],'/api/dark/lote':['video']}
    need=required.get(route,[])
    if route.startswith(('/api/legendas/','/api/revisao/')):need=['video','cortes']
    elif route.startswith(('/api/dark/projeto/','/api/dark/grafico','/midia/dark/','/api/capas/','/midia/capas/','/midia/revisao/')):need=['video']
    return [labels[k][0] for k in need if not ready(k)]
