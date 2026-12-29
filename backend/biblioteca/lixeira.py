"""Local, reversible deletion. A queue entry and a library clip are independent."""
import filecmp
import json
import re
import shutil
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from flask import abort, request
from backend.biblioteca.catalog import Catalog

def move(path,target):
    # No Windows, um vídeo que o player ainda está lendo só sai do lugar quando a leitura termina.
    for _ in range(10):
        try:return path.rename(target)
        except PermissionError:time.sleep(.2)
    path.rename(target)

def install(app,base,lock):
    trash=base/'lixeira'
    trash.mkdir(exist_ok=True)
    queue=base/'fila'
    jobs=base/'projetos'

    store=Catalog(base)
    read=store.load
    def valid(path):
        if path.resolve()!=path or not path.exists() or ':' in path.name:
            abort(404)
        return path

    def filename(name):
        if not name or Path(name).name!=name or ':' in name or name in ('.','..'):
            abort(400)
        return name

    def folder(key):
        if not re.fullmatch('[a-f0-9]{32}',key):abort(404)
        return valid(trash/key)

    def store(kind,name,paths,shared=False):
        key=uuid.uuid4().hex
        place=trash/key
        place.mkdir()
        info=dict(id=key,tipo=kind,nome=name,data=datetime.now(timezone.utc).isoformat(),
                  paths=[p.relative_to(base).as_posix() for p in paths])
        (place/'item.json').write_text(json.dumps(info,ensure_ascii=False),encoding='utf8')
        moved=[]
        try:
            for i,path in enumerate(paths):
                target=place/str(i)
                if shared and i==1:
                    target.hardlink_to(path)
                else:
                    move(path,target)
                    moved.append((target,path))
        except OSError:
            for tmp,original in reversed(moved):tmp.rename(original)
            shutil.rmtree(place)
            return {'error':'Arquivo em uso. Feche a reprodução e tente de novo.'},409
        return {'id':key}

    @app.get('/api/lixeira')
    def contents():
        with lock:
            items=[read(f) for f in trash.glob('*/item.json') if f.parent.resolve().parent==trash]
            return [{k:v for k,v in x.items() if k!='paths'} for x in sorted(items,key=lambda x:x['data'],reverse=True)]

    @app.post('/excluir/rascunho/<id>')
    def remove_draft(id):
        with lock:
            path=valid(queue/(filename(id)+'.json'))
            j=read(path)
            if j.get('aprovado') or j.get('bufferId') or j.get('status') not in (None,'Rascunho','Falha'):
                return {'error':'Este envio está protegido. Confira o Buffer.'},409
            video=valid(queue/filename(j['arquivo']))
            if video.suffix.lower()!='.mp4':abort(400)
            shared=any(p!=path and read(p)['arquivo'].casefold()==video.name.casefold() for p in queue.glob('*.json'))
            return store('Rascunho',j['titulo']+' · '+j['rede'],[path,video],shared)

    @app.post('/excluir/projeto/<id>')
    @app.post('/excluir/video/<id>/<name>')
    def remove(id,name=None):
        with lock:
            if not re.fullmatch('[a-f0-9]{32}',id):abort(404)
            proj=valid(jobs/id)
            if (proj/'estado').read_text(encoding='utf8') not in ('Pronto','Sem cortes','Erro','Interrompido','Aguardando revisão'):
                return {'error':'O projeto ainda está em processamento.'},409
            if name is None:
                return store('Projeto',(proj/'nome').read_text(encoding='utf8'),[proj])
            clip=valid(proj/'saida/clips'/filename(name))
            if clip.suffix!='.mp4':abort(400)
            paths=[clip]
            if clip.with_suffix('.srt').exists():paths.append(valid(clip.with_suffix('.srt')))
            paths+=[valid(x) for x in (proj/'edicoes'/(clip.stem+'.json'),proj/'capas'/clip.stem) if x.exists()]
            return store('Vídeo',name,paths)

    @app.post('/restaurar/<id>')
    def restore(id):
        with lock:
            place=folder(id)
            items=[]
            for i,rel in enumerate(read(place/'item.json')['paths']):
                dest=base/rel
                if dest.resolve()!=dest or not dest.is_relative_to(base) or dest.relative_to(base).parts[0] not in ('projetos','fila'):abort(400)
                if not dest.parent.is_dir():return {'error':'Restaure o projeto primeiro.'},409
                src=valid(place/str(i))
                if dest.exists():
                    if dest.parent==queue and dest.suffix=='.mp4' and filecmp.cmp(src,dest,shallow=False):continue
                    return {'error':'Já há um item com esse nome. Nenhum arquivo foi substituído.'},409
                items.append((src,dest))
            moved=[]
            try:
                for src,dest in items:
                    move(src,dest)
                    moved.append((src,dest))
            except OSError:
                for src,dest in reversed(moved):dest.rename(src)
                return {'error':'Arquivo ocupado. Tente novamente.'},409
            shutil.rmtree(place)
            return {'ok':True}

    @app.post('/apagar/<id>')
    def purge(id):
        with lock:
            place=folder(id)
            if request.get_json().get('confirmar')!=id or read(place/'item.json')['id']!=id:abort(400)
            shutil.rmtree(place)
            return {'ok':True}

