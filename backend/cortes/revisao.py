"""Revisão antes de renderizar: candidatos, escolhas persistidas, prévias e render só do aprovado."""
import os, sys, re, json, math, subprocess, hashlib
from pathlib import Path
from flask import request, send_file, abort

ESPERA='Aguardando revisão'
MODOS=('auto','a','b','dupla','inteiro')
CONTEXTO=8
SEM_FONTE='O vídeo original não foi encontrado. Devolva o arquivo à pasta original ou crie o projeto novamente.'
MOTIVOS={'LAUGH':'risadas','APPLAUSE':'aplausos','FAST':'fala rápida','PITCH':'voz elevada','CUT':'troca de cena',
    'strong words':'palavras fortes','question':'pergunta','hook words':'gancho no começo','numbers':'números',
    'loud opening':'abertura intensa','motion':'movimento','-slow/dead air':'ritmo lento','-AD READ?':'possível anúncio',
    '-topic shift':'mudança de assunto','-music':'música'}

def ler(path,default=None):
    try:return json.loads(path.read_text(encoding='utf8'))
    except (OSError,ValueError):return default

def motivo(fired):
    return ', '.join('volume alto' if x.startswith('LOUD') else MOTIVOS.get(x,x) for x in fired) or 'fala contínua'

def frase_cortada(words,a,b):
    inside=[i for i,w in enumerate(words) if a<=(w['start']+w['end'])/2<=b]
    if not inside:return 'Sem fala reconhecida neste trecho.'
    def fim(k):
        return bool(re.search(r'[.!?…]["\')\]]*$',words[k]['word'])) or words[k+1]['start']-words[k]['end']>0.6
    i,j=inside[0],inside[-1]
    lados=([] if not i or fim(i-1) else ['começo'])+([] if j==len(words)-1 or fim(j) else ['fim'])
    return 'O '+' e o '.join(lados)+(' cortam' if len(lados)>1 else ' corta')+' uma frase no meio.' if lados else ''

def repetidos(a,b):
    # mesma margem de select.spans_overlap: o Clipsmith descartaria um dos dois em silêncio
    return a['start']<b['end']+1 and b['start']<a['end']+1

def validar(itens,antigos,janela):
    """Só aceita números dentro da janela analisada; motivo e pontuação vêm do que já estava salvo."""
    erro=ValueError('Confira os limites dos trechos (2 a 180 segundos, dentro do vídeo).')
    def num(x):
        if isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x):raise erro
        return round(float(x),2)
    if not isinstance(itens,list) or len(itens)>50:raise erro
    base={x['id']:x for x in antigos};out=[];ids=set()
    for x in itens:
        if not isinstance(x,dict) or type(x.get('id')) is not int or x['id'] in ids or not 0<x['id']<1000:raise erro
        ids.add(x['id'])
        a,b=num(x.get('start')),num(x.get('end'))
        if a<janela[0]-0.5 or b>janela[1]+0.5 or not 2<=b-a<=180:raise erro
        framing=x.get('framing') or []
        if not isinstance(framing,list) or len(framing)>100:raise erro
        quadros=[]
        for f in framing:
            if not isinstance(f,dict) or f.get('mode') not in MODOS[1:]:raise erro
            s,e=num(f.get('start')),num(f.get('end'))
            if e<=s:raise erro
            quadros.append({'start':s,'end':e,'mode':f['mode']})
        old=base.get(x['id'],{})
        out.append({'id':x['id'],'start':a,'end':b,'score':old.get('score'),'reason':old.get('reason','Trecho manual'),
                    'selected':x.get('selected') is True,'framing':quadros})
    return out

def install(app,base,pool,store,lock):
    scripts=base/'clipsmith/scripts'

    def projeto(i):
        if not re.fullmatch('[a-f0-9]{32}',i):abort(404)
        p=base/'projetos'/i
        if not (p/'saida/meta.json').is_file():abort(404)
        return p

    def estado(p):
        return (p/'estado').read_text(encoding='utf8') if (p/'estado').is_file() else ''

    def dados(p):
        meta=ler(p/'saida/meta.json',{})
        words=[w for s in (ler(p/'saida/transcript.json') or {}).get('segments',[]) for w in s.get('words',[])]
        return meta,words

    def fonte(meta):
        return Path(meta['video']) if meta.get('video') and Path(meta['video']).is_file() else None

    def escolhas(p):
        if (p/'revisao.json').is_file():return store.load(p/'revisao.json')['itens']
        n=(ler(p/'clipper.yaml') or {}).get('chill_clips',3)
        itens=[];marcados=[]
        for c in (ler(p/'saida/candidates.json') or {}).get('candidates',[]):
            item={'id':c['id'],'start':c['start'],'end':c['end'],'score':c['score'],'reason':motivo(c['fired']),'framing':[]}
            item['selected']=len(marcados)<n and not any(repetidos(item,m) for m in marcados)
            if item['selected']:marcados.append(item)
            itens.append(item)
        store.save(p/'revisao.json',{'itens':itens})
        return itens

    def vista(p,itens):
        meta,words=dados(p)
        cfg=ler(p/'clipper.yaml',{})
        for x in itens:
            x['fala']=' '.join(w['word'].strip() for w in words if x['start']<=(w['start']+w['end'])/2<=x['end'])
            x['aviso']=frase_cortada(words,x['start'],x['end'])
            x['repetido']=[o['id'] for o in itens if o['id']!=x['id'] and repetidos(x,o)]
            x['chave']=hashlib.sha1(json.dumps([x['start'],x['end'],x['framing']]).encode()).hexdigest()[:12]
        return {'itens':itens,'janela':meta.get('window',[0,0]),'fonte':bool(fonte(meta)),'erro':'' if fonte(meta) else SEM_FONTE,
                'entrevista':cfg.get('reframe')=='interview','contexto':CONTEXTO}

    def receber(p):
        body=request.get_json(silent=True) or {}
        itens=validar(body.get('itens'),escolhas(p),dados(p)[0]['window'])
        store.save(p/'revisao.json',{'itens':itens})
        return itens

    @app.get('/api/revisao/<i>',endpoint='review_revisao')
    def revisao(i):
        p=projeto(i)
        with lock:return vista(p,escolhas(p))

    @app.post('/api/revisao/<i>/salvar',endpoint='review_salvar_revisao')
    def salvar_revisao(i):
        p=projeto(i)
        with lock:
            if estado(p)!=ESPERA:return {'error':'Este projeto não está aguardando revisão.'},409
            try:return vista(p,receber(p))
            except ValueError as e:return {'error':str(e)},400

    def renderizar(p):
        state=p/'estado'
        try:
            state.write_text('Processando',encoding='utf8')
            with (p/'log').open('a') as log:
                subprocess.run([sys.executable,str(scripts/'clipper_cli.py'),'render',str(p/'saida')],stdin=subprocess.DEVNULL,cwd=p,
                    env=dict(os.environ,PYTHONUTF8='1',PYTHONUNBUFFERED='1',HF_HUB_OFFLINE='1'),stdout=log,stderr=subprocess.STDOUT,
                    check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            state.write_text('Pronto' if list((p/'saida/clips').glob('*.mp4')) else 'Sem cortes',encoding='utf8')
        except Exception as e:
            state.write_text('Erro',encoding='utf8')
            (p/'erro').write_text(str(e),encoding='utf8')

    @app.post('/api/revisao/<i>/aprovar',endpoint='review_aprovar_revisao')
    def aprovar_revisao(i):
        p=projeto(i)
        with lock:
            if estado(p)!=ESPERA:return {'error':'Este projeto não está aguardando revisão.'},409
            try:itens=receber(p)
            except ValueError as e:return {'error':str(e)},400
            meta,words=dados(p)
            if not fonte(meta):return {'error':SEM_FONTE},409
            sel=sorted((x for x in itens if x['selected']),key=lambda x:x['start'])
            if not sel:return {'error':'Marque ao menos um trecho.'},400
            if any(repetidos(a,b) for a,b in zip(sel,sel[1:])):
                return {'error':'Há trechos marcados que se repetem. Desmarque ou afaste os limites em 1 segundo.'},400
            if not words:return {'error':'Não há fala reconhecida neste vídeo. Use o corte por trecho exato.'},400
            moments=[]
            for x in sel:
                fala=[w['word'].strip() for w in words if x['start']<=(w['start']+w['end'])/2<=x['end']]
                moments.append({'start':x['start'],'end':x['end'],'title':' '.join(fala[:7]) or 'Trecho selecionado',
                    'score':x['score'] or 5,'reason':x['reason'],'keep_times':True,'framing':x['framing']})
            cfg=ler(p/'clipper.yaml',{})
            cfg.update(min_seconds=2,max_seconds=180,chill_exact=True)
            (p/'clipper.yaml').write_text(json.dumps(cfg,indent=2),encoding='utf8')
            (p/'saida/moments.json').write_text(json.dumps(moments),encoding='utf8')
            (p/'estado').write_text('Na fila',encoding='utf8')
            pool.submit(renderizar,p)
        return {'ok':True}

    def python_clipsmith():
        if str(scripts) not in sys.path:sys.path.append(str(scripts))
        import clipper_cli, setup_env
        return sys.executable if clipper_cli.in_venv() or not setup_env.venv_python().exists() else str(setup_env.venv_python())

    # shortcut: a prévia é gerada dentro da requisição; mover para a fila se travar a janela em trechos longos
    @app.get('/midia/revisao/<i>/<int:n>/<tipo>/<chave>.mp4',endpoint='review_previa_revisao')
    def previa_revisao(i,n,tipo,chave):
        p=projeto(i)
        with lock:item=next((x for x in escolhas(p) if x['id']==n),None)
        if not item or tipo not in ('contexto','quadro'):abort(404)
        meta=dados(p)[0]
        src=fonte(meta)
        if not src:return {'error':SEM_FONTE},409
        a,b=item['start'],item['end']
        quadros=json.dumps(item['framing'] if tipo=='quadro' else [])
        nome=tipo+'-'+hashlib.sha1(json.dumps([str(src),a,b,quadros]).encode()).hexdigest()[:16]
        out=p/'cache'/(nome+'.mp4')
        if not out.is_file():
            out.parent.mkdir(exist_ok=True)
            tmp=out.with_name(nome+'.parcial.mp4')
            ini=max(0,a-CONTEXTO)
            cmd=['ffmpeg','-nostdin','-y','-v','error','-ss',f'{ini:.3f}','-i',str(src),'-t',f'{b+CONTEXTO-ini:.3f}',
                 '-vf','scale=-2:360','-c:v','libx264','-preset','veryfast','-crf','30','-pix_fmt','yuv420p','-c:a','aac',
                 '-movflags','+faststart',str(tmp)]
            if tipo=='quadro':
                cmd=[python_clipsmith(),'-c','import sys;sys.path.insert(0,sys.argv[1]);from clipper.faces import main;main(sys.argv[2:])',
                     str(scripts),str(p/'saida'),str(a),str(b),quadros,str(tmp)]
            try:
                subprocess.run(cmd,stdin=subprocess.DEVNULL,cwd=p,check=True,capture_output=True,timeout=600,
                    env=dict(os.environ,PYTHONUTF8='1'),creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                tmp.replace(out)
            except (OSError,subprocess.SubprocessError):
                tmp.unlink(missing_ok=True)
                return {'error':'Não foi possível gerar a prévia.'},500
        return send_file(out,mimetype='video/mp4',conditional=True)
