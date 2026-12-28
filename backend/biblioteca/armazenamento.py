"""Inventário do disco e limpeza manual, só do que o app comprovadamente recria."""
import os, re, stat
from collections import Counter
from pathlib import Path
from flask import request, abort

PARADOS=('Pronto','Erro','Sem cortes','Interrompido')
PASTAS={'fila':'Fila de publicação','lixeira':'Lixeira','direcao':'Diretor (cenas e séries)',
        'importacoes':'Importações em andamento','bin':'Ferramentas do app','runtime':'Python do app',
        'hf':'Modelos de transcrição','motor':'Animação e vozes'}
GRUPOS={'cache':'Cache do projeto','work':'Intermediários dos cortes','audio':'Áudio extraído para transcrição',
        'temp':'Sobras de renderização'}

def is_link(s):
    # 0x400 = reparse point: cobre junction e symlink no Windows.
    return stat.S_ISLNK(s.st_mode) or bool(getattr(s,'st_file_attributes',0)&0x400)

def walk(path,base):
    """Arquivos sob path, sem seguir links nem sair de base."""
    try:
        s=os.lstat(path)
        if is_link(s):return
        if not stat.S_ISDIR(s.st_mode):
            yield Path(path),s
            return
        if not Path(path).resolve().is_relative_to(base):return
        names=os.listdir(path)
    except OSError:return
    for name in names:yield from walk(os.path.join(path,name),base)

def group(parts,has_source):
    """Grupo regenerável de um arquivo do projeto; None = protegido."""
    if len(parts)>1 and parts[0]=='cache':return 'cache'
    if len(parts)>2 and parts[:2]==('saida','work'):return 'work'
    # Sem a fonte, o áudio extraído não pode ser recriado.
    if parts==('saida','audio.wav') and has_source:return 'audio'
    if len(parts)==1 and re.fullmatch(r'render\.avi|fala\.wav|final\.mp4|montagem\.mp4|part\d+\.mp4',parts[0]):return 'temp'

def read(path,default=''):
    try:return path.read_text(encoding='utf8',errors='replace')
    except OSError:return default

def install(app,base,lock,ocupado):
    base=Path(base).resolve()
    jobs=base/'projetos'

    def scan():
        files,projects=[],{}
        try:ids=os.listdir(jobs) if not is_link(os.lstat(jobs)) else []
        except OSError:ids=[]
        for pid in ids:
            p=jobs/pid
            try:
                s=os.lstat(p)
                if is_link(s) or not stat.S_ISDIR(s.st_mode):continue
            except OSError:continue
            parado=read(p/'estado') in PARADOS
            projects[pid]=dict(id=pid,nome=read(p/'nome') or pid,emUso=not parado,bytes=0,recuperavel=0)
            found=list(walk(p,base))
            source=any((f.parent==p and f.stem=='video') or (f.parent==p/'saida' and f.stem=='source') for f,_ in found)
            for path,s in found:
                g=group(path.relative_to(p).parts,source)
                files.append((path,s,'Caches e temporários' if g else 'Projetos',pid,g if parado else None))
        for folder,label in PASTAS.items():
            files+=[(path,s,label,None,None) for path,s in walk(base/folder,base)]
        return files,projects

    @app.get('/api/armazenamento')
    def inventory():
        files,projects=scan()
        identity=lambda path,s:(s.st_dev,s.st_ino) if s.st_ino else path
        links=Counter(identity(f[0],f[1]) for f in files if f[4])
        # Protegidos primeiro: cópia física compartilhada com eles não é recuperável.
        files.sort(key=lambda f:bool(f[4]))
        seen,categories,items=set(),Counter(),{}
        for path,s,category,pid,g in files:
            item=None
            if g:
                item=items.setdefault(f'{pid}:{g}',dict(id=f'{pid}:{g}',projeto=projects[pid]['nome'],nome=GRUPOS[g],bytes=0,arquivos=0))
                item['arquivos']+=1
            key=identity(path,s)
            if key in seen:continue
            seen.add(key)
            categories[category]+=s.st_size
            if pid:projects[pid]['bytes']+=s.st_size
            if item and links[key]>=s.st_nlink:
                item['bytes']+=s.st_size
                projects[pid]['recuperavel']+=s.st_size
        return dict(total=sum(categories.values()),recuperavel=sum(x['bytes'] for x in items.values()),ocupado=bool(ocupado()),
                    categorias=[dict(nome=k,bytes=v) for k,v in categories.most_common()],
                    projetos=sorted(projects.values(),key=lambda x:-x['bytes']),
                    itens=sorted(items.values(),key=lambda x:-x['bytes']))

    @app.post('/api/armazenamento/limpar')
    def clean():
        ids=(request.get_json(silent=True) or {}).get('ids')
        if not isinstance(ids,list) or not ids or not all(isinstance(i,str) for i in ids):abort(400)
        removed,freed,failed=0,0,[]
        with lock:
            if ocupado():return {'error':'Aguarde o processamento terminar antes de limpar.'},409
            # Reclassifica agora: estado e arquivos podem ter mudado desde a prévia.
            for path,_,_,pid,g in scan()[0]:
                if not g or f'{pid}:{g}' not in ids:continue
                try:
                    s=os.lstat(path)
                    if is_link(s) or not path.resolve().is_relative_to(base):continue
                    os.unlink(path)
                except FileNotFoundError:continue
                except OSError:
                    failed.append(path.relative_to(base).as_posix())
                    continue
                removed+=1
                if s.st_nlink==1:freed+=s.st_size
        return dict(removidos=removed,liberado=freed,falhas=failed)
