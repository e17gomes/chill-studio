"""Correção de legendas pelos tempos salvos pelo Clipsmith; áudio e pontos de corte não mudam."""
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from importlib import import_module
from pathlib import Path
from flask import abort, request, send_file

def engine(name):
    # Importa só no uso: a instalação básica não traz o Clipsmith.
    scripts=str(Path(__file__).resolve().parents[2]/'clipsmith/scripts')
    if scripts not in sys.path:sys.path.append(scripts)
    return import_module('clipper.'+name)

RUNNER=Path(__file__).with_name('motor_local.py')
NO_TIMES='Este vídeo não tem os tempos das palavras salvos. Gere o corte novamente em Cortes para editar as legendas.'

class Missing(Exception):pass

def clip_path(base,i,name):
    if not re.fullmatch('[a-f0-9]{32}',i) or Path(name).name!=name or ':' in name or not name.endswith('.mp4'):abort(404)
    p=base/'projetos'/i/'saida/clips'/name
    if not p.is_file():abort(404)
    return p

def read(path,default=None):
    try:return json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError,ValueError):return default

def load(project,name):
    """Momento, palavras originais, edições e linha do tempo final de um corte."""
    doc=read(project/'edicoes'/(Path(name).stem+'.json'),{})
    moment=doc.get('momento') or next((c for c in read(project/'saida/clips.json',{}).get('clips',[])
                                       if c.get('file')=='clips/'+name),None)
    transcript=read(project/'saida/transcript.json',{})
    words=[w for s in transcript.get('segments',[]) for w in s.get('words',[])]
    if not moment or not words or not all({'word','start','end'}<=w.keys() for w in words):raise Missing(NO_TIMES)
    cfg=read(project/'clipper.yaml',{})
    cut=engine('tighten')
    fps=int((cfg.get('video') or {}).get('fps',30))
    # Mesmo arredondamento a quadros inteiros de render.snap_keeps (render.py exige numpy).
    groups=[[(a,a+max(1,round((b-a)*fps))/fps) for a,b in g] for g in cut.plan_keeps(words,moment,cfg)]
    keeps=[k for g in groups for k in g]
    edits={int(k):v['t'] for k,v in doc.get('texto',{}).items() if int(k)<len(words) and words[int(k)]['word']==v['o']}
    return dict(moment=moment,words=words,edits=edits,keeps=keeps,cfg=cfg,
                opening=cut.kept_seconds(groups[0]) if moment.get('cold_open') else 0)

def corrected(data):
    return [{**w,'word':data['edits'].get(n,w['word'])} for n,w in enumerate(data['words'])]

def srt(data):
    cut=engine('tighten')
    words=[w for w in cut.remap_words(corrected(data),data['keeps']) if w['word'].strip()]
    dur=cut.kept_seconds(data['keeps'])
    if data['cfg'].get('filtro_pt') in ('mute','mask'):engine('limpar').clean(words,dur)
    if data['opening']:
        first=next((w for w in words if w['start']>=data['opening']-1e-3),None)
        if first:first['line_break']=True
    return engine('captions').build_srt(words,dur)

def install(app,base,pool,store,lock):
    running=set()

    def project_of(i,name):
        clip_path(base,i,name)
        return base/'projetos'/i

    def state_file(project,name):return project/'edicoes'/(Path(name).stem+'.estado.json')

    def state(i,name):
        project=project_of(i,name)
        value=read(state_file(project,name),{'estado':''})
        if value['estado']=='Renderizando' and (i,name) not in running:
            value={'estado':'Interrompido','msg':'A geração foi interrompida. Você pode repetir.'}
        return value

    def source_ok(project):
        video=read(project/'saida/meta.json',{}).get('video')
        return bool(video) and (project/'saida'/video).is_file()

    @app.errorhandler(Missing)
    def missing(e):return {'error':str(e)},409

    @app.get('/api/legendas/<i>/<name>',endpoint='caption_captions')
    def captions(i,name):
        project=project_of(i,name)
        data=load(project,name)
        words=[{**w,'n':n} for n,w in enumerate(data['words'])]
        return dict(palavras=[dict(i=w['n'],inicio=w['start'],fim=w['end'],original=w['word'].strip(),
                                  texto=data['edits'].get(w['n'],w['word']).strip())
                              for w in engine('tighten').remap_words(words,data['keeps'])],
                    fonte=source_ok(project),**state(i,name))

    @app.post('/api/legendas/<i>/<name>', endpoint='caption_save')
    def save(i,name):
        project=project_of(i,name)
        texts=(request.get_json(silent=True) or {}).get('texto')
        with lock:
            data=load(project,name)
            edits={}
            if not isinstance(texts,dict):abort(400)
            for key,text in texts.items():
                if not re.fullmatch(r'\d{1,7}',key) or int(key)>=len(data['words']) or not isinstance(text,str) or len(text)>80:abort(400)
                original=data['words'][int(key)]['word']
                text=' '.join(text.split())
                if text!=original.strip():edits[key]={'o':original,'t':text}
            (project/'edicoes').mkdir(exist_ok=True)
            store.save(project/'edicoes'/(Path(name).stem+'.json'),{'momento':data['moment'],'texto':edits})
        return {'ok':True}

    @app.get('/midia/legendas/<i>/<name>',endpoint='caption_subtitles')
    def subtitles(i,name):
        project=project_of(i,name)
        text=srt(load(project,name))
        (project/'edicoes').mkdir(exist_ok=True)
        out=project/'edicoes'/(Path(name).stem+'.srt')
        out.write_text(text,encoding='utf8')
        return send_file(out,mimetype='application/x-subrip',as_attachment=True,max_age=0)

    def render(i,name):
        project=base/'projetos'/i
        stem=Path(name).stem
        job=project/'edicoes'/(stem+'.render')
        try:
            data=load(project,name)
            shutil.rmtree(job,ignore_errors=True)
            job.mkdir(parents=True)
            moment={k:v for k,v in data['moment'].items() if k not in ('file','srt')}
            moment['caption_words']=corrected(data)
            (job/'input.json').write_text(json.dumps(moment,ensure_ascii=False),encoding='utf8')
            done=subprocess.run([sys.executable,str(RUNNER),'render',str(job)],cwd=project,stdin=subprocess.DEVNULL,
                                capture_output=True,timeout=3600,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),
                                env=dict(os.environ,PYTHONUTF8='1',PYTHONIOENCODING='utf-8',HF_HUB_OFFLINE='1'))
            (project/'edicoes'/(stem+'.log')).write_bytes(done.stdout+done.stderr)
            video=next((job/'clips').glob('*.mp4'),None)
            if done.returncode or not video:raise RuntimeError('O FFmpeg não gerou o vídeo.')
            with lock:
                # 38+8 caracteres: a fila usa os 48 primeiros do nome, então a versão não colide com o original.
                new=re.sub(r'_leg[0-9a-f]{4}$','',stem)[:38]+'_leg'+uuid.uuid4().hex[:4]
                clips=project/'saida/clips'
                shutil.move(video.with_suffix('.srt'),clips/(new+'.srt'))
                shutil.move(video,clips/(new+'.mp4'))
                doc=read(project/'edicoes'/(stem+'.json'),{})
                store.save(project/'edicoes'/(new+'.json'),{'momento':data['moment'],'texto':doc.get('texto',{})})
                custom=project/'publicacoes.json'
                copies=read(custom,{})
                if name in copies:store.save(custom,{**copies,new+'.mp4':copies[name]})
                store.save(state_file(project,name),{'estado':'Pronto','arquivo':new+'.mp4'})
        except Exception as e:
            app.logger.exception('legendas')
            if project.is_dir() and (project/'edicoes').is_dir():
                store.save(state_file(project,name),{'estado':'Erro','msg':str(e)[:200]})
        finally:
            shutil.rmtree(job,ignore_errors=True)
            running.discard((i,name))

    @app.post('/api/legendas/<i>/<name>/gerar', endpoint='caption_generate')
    def generate(i,name):
        project=project_of(i,name)
        with lock:
            if (i,name) in running:return {'error':'Este vídeo já está sendo gerado.'},409
            load(project,name)
            if not source_ok(project):
                return {'error':'A fonte original não está mais no projeto. Importe o vídeo e gere o corte novamente; o SRT ainda pode ser exportado.'},409
            (project/'edicoes').mkdir(exist_ok=True)
            running.add((i,name))
            store.save(state_file(project,name),{'estado':'Renderizando'})
        pool.submit(render,i,name)
        return {'estado':'Renderizando'}

    @app.get('/api/legendas/<i>/<name>/estado', endpoint='caption_status')
    def status(i,name):return state(i,name)
