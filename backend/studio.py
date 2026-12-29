from pathlib import Path
import os, sys, subprocess, json, uuid, shutil, re
from concurrent.futures import ThreadPoolExecutor
from flask import Flask, request, send_file, send_from_directory, abort
from functools import wraps
from waitress import serve
from backend import ROOT as base
from backend.biblioteca import armazenamento, lixeira
from backend.biblioteca.catalog import Catalog
from backend.cortes import capas, editor_legendas, revisao
from backend.cortes.ajustes import options
from backend.cortes.legendas_post import copy_for, shorten
from backend.criacoes import diretor
from backend.dark import rotas as dark
from backend.publicacao import agenda, publicar

store=Catalog(base)
jobs=base/'projetos'
jobs.mkdir(exist_ok=True)
class Pool(ThreadPoolExecutor):
    def __init__(self,*args):
        super().__init__(*args)
        self.pending=set()
    def submit(self,*args,**kwargs):
        job=super().submit(*args,**kwargs)
        self.pending.add(job)
        job.add_done_callback(self.pending.discard)
        return job
pool=Pool(1)
app=Flask(__name__)
app.config['MAX_CONTENT_LENGTH']=3*1024**3
host='localhost:8787'

@app.before_request
def guard():
    if request.environ.get("chill.ipc"):return
    if request.host!=host or (request.method=='POST' and request.headers.get('Origin')!='http://'+host):
        abort(403)

def run(p,src,n,lo,hi,settings):
    state=p/'estado'
    try:
        state.write_text('Processando',encoding='utf8')
        cfg,start,end,manual=settings
        review=cfg.get('chill_review',False)
        if manual:cfg.update(min_seconds=2,max_seconds=180,chill_exact=True)
        if review:cfg['chill_clips']=n
        (p/'clipper.yaml').write_text(json.dumps(cfg,indent=2),encoding='utf8')
        folder=p/'saida'
        exe=[sys.executable,str(base/'clipsmith/scripts/clipper_cli.py')]
        args=[*exe,'prepare' if manual or review else 'run',src,'--out',str(folder),'--language','pt','--model','base']
        if not manual and not review:args+=['--ai','heuristic','--clips',str(n),'--min-seconds',str(lo),'--max-seconds',str(hi)]
        if start:args+=['--start',str(start)]
        if end:args+=['--end',str(end)]
        with (p/'log').open('w') as log:
            def execute(cmd):
                subprocess.run(cmd,stdin=subprocess.DEVNULL,cwd=p,env=dict(os.environ,PYTHONUTF8='1',PYTHONUNBUFFERED='1',HF_HUB_OFFLINE='1'),stdout=log,stderr=subprocess.STDOUT,check=True,creationflags=0x08000000)
            execute(args)
            if review:
                try:execute([*exe,'candidates',str(folder),'--k','10','--min-seconds',str(lo),'--max-seconds',str(hi)])
                except subprocess.CalledProcessError as e:
                    if e.returncode!=2:raise # 2 = sem fala suficiente: a revisão aceita trecho manual
                state.write_text('Aguardando revisão',encoding='utf8')
                return
            if manual:
                window=json.loads((folder/'meta.json').read_text(encoding='utf8'))['window']
                moment={'start':window[0],'end':window[1],'title':'Trecho selecionado','keep_times':True}
                (folder/'moments.json').write_text(json.dumps([moment]),encoding='utf8')
                execute([*exe,'render',str(folder)])
        state.write_text('Pronto' if list((p/'saida/clips').glob('*.mp4')) else 'Sem cortes',encoding='utf8')
    except Exception as e:
        state.write_text('Erro',encoding='utf8')
        (p/'erro').write_text(str(e),encoding='utf8')

dist=base/'frontend/dist'
@app.get('/')
@app.get('/cortes')
@app.get('/agenda')
@app.get('/lixeira')
@app.get('/contas')
@app.get('/criacoes')
@app.get('/dark')
def home():
    # Browsers with the earlier JS bundle still fetch these URLs as JSON.
    if request.path in ('/agenda','/lixeira') and (request.headers.get('Sec-Fetch-Dest')=='empty' or 'application/json' in request.headers.get('Accept','')) and 'text/html' not in request.headers.get('Accept',''):
        return app.view_functions['agenda' if request.path=='/agenda' else 'contents']()
    return send_file(dist/'index.html' if (dist/'index.html').exists() else base/'legado/index.html',max_age=0)

@app.get('/assets/<path:name>')
def asset(name):
    return send_from_directory(dist/'assets',name)

def serialized(fn):
    @wraps(fn)
    def handler(*args,**kwargs):
        with agenda.lock:return fn(*args,**kwargs)
    return handler

@app.get('/painel.js')
def panel(): return send_file(base/'legado/painel.js',mimetype='application/javascript')

@app.post('/criar')
def create():
    f=request.files.get('file')
    url=request.form.get('url','').strip()
    n,lo,hi=[request.form.get(k,0,type=int) for k in ('n','lo','hi')]
    if not (1<=n<=10 and 5<=lo<=hi<=180): abort(400)
    try:settings=options(request.form)
    except ValueError as e:return {'error':str(e)},400
    if f:
        ext=Path(f.filename).suffix.lower()
        if ext not in ['.mp4','.mov','.webm','.mkv']: abort(400)
    elif not re.fullmatch(r'https://(?:(?:www|m)\.)?(?:youtube\.com/(?:watch\?v=|shorts/)|youtu\.be/)([\w-]{11})(?:[?&].*)?',url): abort(400)
    p=jobs/uuid.uuid4().hex
    p.mkdir()
    if f:
        src=p/('video'+ext)
        f.save(src)
    else:
        src='https://youtu.be/'+re.split('[?&]',url.replace('watch?v=',''))[0].split('/')[-1]
    (p/'nome').write_text(f.filename if f else src,encoding='utf8')
    (p/'estado').write_text('Na fila',encoding='utf8')
    pool.submit(run,p,str(src),n,lo,hi,settings)
    return {'id':p.name}

def last_line(path):
    if not path.exists():return ''
    with path.open('rb') as f:
        f.seek(max(0,path.stat().st_size-8192))
        lines=f.read().decode('utf8','replace').strip().splitlines()
    return lines[-1][-200:] if lines else ''

@app.get('/lista')
@serialized
def listing():
    out=[]
    for p in sorted(jobs.iterdir(),key=lambda d:d.stat().st_ctime,reverse=True):
        if not (p/'estado').exists(): continue
        out.append(dict(id=p.name,nome=(p/'nome').read_text(encoding='utf8'),estado=(p/'estado').read_text(encoding='utf8'),msg=last_line(p/'log'),clips=[x.name for x in sorted((p/'saida/clips').glob('*.mp4'),key=lambda x:(x.name!='video.mp4',x.name))]))
        item=out[-1]
        item['bytes']=sum((p/'saida/clips'/name).stat().st_size for name in item['clips'])
        item['tipo']='criacao' if (p/'roteiro.json').is_file() else 'corte'
        item['dark']=(p/'dark.json').is_file()
        if item['estado']=='Pronto':
            item['sugestoes']={name:copy_for(p/'saida/clips'/name) for name in item['clips']}
    return store.projects(out)

def clip(i,name):
    if not re.fullmatch('[a-f0-9]{32}',i) or Path(name).name!=name or not name.endswith('.mp4'): abort(404)
    p=jobs/i/'saida/clips'/name
    if not p.is_file(): abort(404)
    return p

@app.get('/video/<i>/<name>')
def video(i,name): return send_file(clip(i,name),conditional=True)

def longo(p):
    """Vídeo que o YouTube não trata como Short: passa de 3 minutos ou é documentário deitado."""
    try:return capas.duration(p)>180 or (p.parents[2]/'dark.json').is_file() and capas.screen(p)==capas.LARGA
    except (OSError,subprocess.SubprocessError,ValueError,IndexError):return False

@app.post('/fila/<i>/<name>')
@serialized
def queue(i,name):
    p=clip(i,name)
    key=i+'-'+p.stem[:48]
    dest=base/'fila'/(key+'.mp4')
    if not dest.exists(): shutil.copyfile(p,dest)
    script=jobs/i/'roteiro.json'
    meta=store.load(script) if script.exists() else {}
    n=meta.get('nicho','chill')
    config=base/'canais.json'
    linked=store.load(config)['map'] if config.exists() else {}
    cortes=jobs/i/'cortes.json'
    pai=(store.load(cortes) if cortes.is_file() else {}).get(name)
    inteiro=longo(p)
    for net,limit in publicar.redes.items():
        if inteiro and net!='youtube':continue # as outras redes recebem os cortes
        # As demais redes só geram rascunho quando há um canal escolhido para o nicho.
        if net not in ('youtube','tiktok') and not linked.get(n+'-'+net):continue
        path=dest.with_name(key+'-'+net+'.json')
        if not path.exists():
            copy=copy_for(p)
            if limit<=300:copy=dict(copy,texto=shorten(copy['texto'],100)) # sobra para título e hashtags
            store.save(path,dict(nicho=n,rede=net,arquivo=dest.name,**copy,quando='',ia=bool(meta),infantil=n=='animacoes',aprovado=False,**(dict(formato='longo') if inteiro else {}),**(dict(pai=i,vinculo='Pendente') if pai and net=='youtube' else {})))
    return {'ok':True}

agenda.install(app,base,pool,clip)
diretor.install(app,base,pool)
dark.install(app,base,pool)
lixeira.install(app,base,agenda.lock)
armazenamento.install(app,base,agenda.lock,lambda:bool(pool.pending))
for module in (editor_legendas,capas,revisao):module.install(app,base,pool,store,agenda.lock)

def recover():
    """Projetos sem motor vivo: volta à revisão se há escolhas salvas; senão, Interrompido."""
    for state in jobs.glob('*/estado'):
        if state.read_text(encoding='utf8',errors='replace') in (*armazenamento.PARADOS,revisao.ESPERA):continue
        p=state.parent
        # Canal dark com as cenas guardadas volta para onde dá para continuar, sem gastar de novo.
        volta=('Pronto' if (p/'saida/clips/video.mp4').is_file() else revisao.ESPERA) if (p/'montagem.json').is_file() else revisao.ESPERA if (p/'revisao.json').is_file() else 'Interrompido'
        state.write_text(volta,encoding='utf8')

if __name__=='__main__':
    recover()
    serve(app,host='127.0.0.1',port=8787,max_request_body_size=3*1024**3)
