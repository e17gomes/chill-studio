"""Local director. Media IDs are immutable, so editing never changes queued renders."""
import json, os, re, subprocess, threading, uuid, urllib.request
import base64, tempfile, shutil, traceback
from pathlib import Path
from flask import request, abort, send_file
from backend.biblioteca.catalog import Catalog
from backend.criacoes import palco, visual, gabarito, ia, narracao
from backend.criacoes.palco import captions

FREE_MODELS={
    'deepseek-v4.1-flash-free':'DeepSeek V4.1 Flash Free',
    'mimo-v2.6-flash-free':'MiMo V2.6 Flash Free',
    'muse-ember-1.1-free':'Muse Ember 1.1 Free',
    'nemotron-3.5-lightning-free':'Nemotron 3.5 Lightning Free',
}
OPEN_CODE=shutil.which('opencode.exe')
writer=threading.Lock()

def opencode_script(model,prompt):
    if not isinstance(model,str) or model not in FREE_MODELS:abort(400)
    if not OPEN_CODE:return {'error':'OpenCode não encontrado neste PC.'},503
    if not writer.acquire(False):return {'error':'Já existe um roteiro em produção.'},409
    try:
        with tempfile.TemporaryDirectory() as folder:
            config={'permission':'deny','share':'disabled','agent':{'diretor':{
                'mode':'primary','permission':'deny',
                'prompt':'Você escreve roteiros em português brasileiro. Retorne somente o JSON solicitado, sem ferramentas, markdown ou explicações.'}}}
            env=dict(os.environ,OPENCODE_CONFIG_CONTENT=json.dumps(config),
                     OPENCODE_DISABLE_CLAUDE_CODE='1',OPENCODE_DISABLE_DEFAULT_PLUGINS='1',
                     OPENCODE_DISABLE_PROJECT_CONFIG='1',OPENCODE_DISABLE_EXTERNAL_SKILLS='1')
            result=subprocess.run([OPEN_CODE,'run','--standalone','--archived','--model','opencode/'+model,
                '--agent','diretor','--format','json','Roteiro solicitado:\n'+prompt],cwd=folder,env=env,
                stdin=subprocess.DEVNULL,capture_output=True,timeout=150,creationflags=0x08000000)
            chunks=[]
            for raw in result.stdout.splitlines():
                try:event=json.loads(raw)
                except ValueError:continue
                if event.get('type')=='error':
                    error=event.get('error') or {}
                    if error.get('status')==429 or error.get('type')=='provider.free-limit':
                        return {'error':'A IA gratuita do OpenCode recusou o pedido: o limite de uso acabou ou ela pede assinatura. Tente mais tarde ou use o ChatGPT com “Copiar pedido deste episódio”.'},429
                    return {'error':'OpenCode não conseguiu gerar o roteiro. Verifique o modelo escolhido.'},502
                if event.get('type')=='text':chunks.append(event['part']['text'])
            if result.returncode or not chunks:return {'error':'OpenCode não retornou texto. Tente outro modelo gratuito.'},502
            return dict(result=''.join(chunks))
    except subprocess.TimeoutExpired:return {'error':'OpenCode demorou demais. Tente novamente.'},504
    except (OSError,KeyError,TypeError):return {'error':'Falha ao executar o OpenCode.'},502
    finally:writer.release()

def run(args, folder):
    return subprocess.run(args,stdin=subprocess.DEVNULL, cwd=folder, check=True, capture_output=True,
                          timeout=600, creationflags=0x08000000).stdout

def probe(path):
    raw=run(['ffprobe','-v','error','-protocol_whitelist','file','-f','mov',
             '-show_entries','stream=codec_type,width,height:format=duration',
             '-of','json',path.name],path.parent)
    info=json.loads(raw)
    length=float(info['format']['duration'])
    videos=[s for s in info['streams'] if s['codec_type']=='video']
    if not videos or not .2<=length<=120 or videos[0]['width']*videos[0]['height']>10000000:
        raise ValueError()
    return length,any(s['codec_type']=='audio' for s in info['streams'])

def assemble(p,media,scenes,subs):
    state=p/'estado'
    try:
        files=[]
        for i,s in enumerate(scenes):
            state.write_text(f'Montando cena {i+1} de {len(scenes)}')
            src=media/s['clip']
            duration,audio=probe(src)
            duration=min(s['seconds'],duration)
            cmd=['ffmpeg','-nostdin','-y','-v','error','-threads','2','-protocol_whitelist','file','-f','mov','-i',str(src)]
            if not audio: cmd+=['-f','lavfi','-i','anullsrc=r=48000:cl=stereo']
            vf='scale=720:1280:force_original_aspect_ratio=decrease,pad=720:1280:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24'
            if subs and s['line'].strip():
                (p/'sub.ass').write_text(captions([dict(line=s['line'],start=0,end=duration,who=0)]),encoding='utf8')
                vf+=',ass=sub.ass'
            name=f'part{i}.mp4'
            run(cmd+['-map','0:v:0','-map','0:a:0' if audio else '1:a:0','-t',str(duration),
                     '-vf',vf,'-af','aresample=48000:async=1:first_pts=0,apad','-ac','2','-ar','48000',
                     '-c:a','aac','-c:v','libx264','-pix_fmt','yuv420p','-preset','veryfast',
                     '-crf','18','-threads','3',name],p)
            files.append('file '+name)
        (p/'lista.txt').write_text('\n'.join(files))
        run(['ffmpeg','-nostdin','-v','error','-f','concat','-safe','1','-i','lista.txt',
             '-c','copy','-movflags','+faststart','montagem.mp4'],p)
        out=p/'saida/clips'
        out.mkdir(parents=True)
        (p/'montagem.mp4').replace(out/'episodio.mp4')
        state.write_text('Pronto')
    except Exception:
        (p/'log').write_text('Falha na montagem. Confira os arquivos MP4 das cenas.',encoding='utf8')
        state.write_text('Erro')
    finally:
        for f in p.glob('part*.mp4'): f.unlink(missing_ok=True)

def montar_palco(j):
    """Valida elenco e cenas e devolve tudo resolvido para o palco."""
    actors,scenes=j.get('actors'),j.get('scenes')
    if j.get('visual') not in (None,*visual.VISUAIS):abort(400)
    if not isinstance(actors,list) or not 1<=len(actors)<=20 or not isinstance(scenes,list) or not 1<=len(scenes)<=100:abort(400)
    def text(v,limit):return v is None or isinstance(v,str) and len(v)<=limit
    for a in actors:
        if not isinstance(a,dict) or not text(a.get('look'),2000) or not all(text(a.get(k),500) for k in ('name','voice')):abort(400)
    for s in scenes:
        if not isinstance(s,dict) or s.get('seconds') not in (None,0,4,6,8) or not isinstance(s.get('cast') or [],list):abort(400)
        if not (text(s.get('action'),1000) and text(s.get('line'),300) and text(s.get('place'),500)):abort(400)
        if not all(text(s.get(k),500) for k in ('who','camera','move','mood')) or not narracao.valida(s.get('audio')):abort(400)
    places,resolved=visual.resolver(actors,scenes)
    cast=[]
    for a in actors:cast.append(visual.personagem(a,[c['voz'] for c in cast]))
    for s in resolved:
        owner=max(s['who'],s['narra'])
        voice=cast[owner] if owner>=0 else dict(voz='M2',tom=1)
        s.update(voz=voice['voz'],tom=voice['tom'])
    return cast,places,resolved

def install(app,base,pool):
    root=base/'direcao'
    media=root/'midia'
    media.mkdir(parents=True,exist_ok=True)
    db=root/'series.json'
    lock=threading.Lock()
    store=Catalog(base)
    def read():return store.load(db) if db.exists() else dict(version=0,series=[])
    def valid(name):
        return isinstance(name,str) and re.fullmatch('[a-f0-9]{32}[.]mp4',name) and (media/name).is_file()

    @app.route('/api/diretor',methods=['GET','POST'])
    def director():
        with lock:
            data=read()
            if request.method=='GET':return dict(**data,gemini=bool(os.getenv('GEMINI_API_KEY')),opencode=FREE_MODELS if OPEN_CODE else {},
                vocabulario=dict(lugares=list(visual.LUGARES),especies=list(visual.ESPECIES)))
            if len(request.get_data())>4000000:abort(413)
            j=request.get_json()
            if j.get('version')!=data['version']:return {'error':'Outra aba alterou o estúdio. Recarregue antes de editar.'},409
            if not isinstance(j.get('series'),list):abort(400)
            data=dict(version=data['version']+1,series=j['series'])
            store.save(db,data)
            return dict(version=data['version'])

    ia.install(app,base)
    narracao.install(app,media)

    @app.get('/api/diretor/gabarito')
    def template():return dict(texto=gabarito.texto())

    @app.post('/api/diretor/ia')
    def generate():
        j=request.get_json()
        prompt=j.get('prompt')
        if not isinstance(prompt,str) or not 0<len(prompt)<=16000:abort(400)
        if j.get('provider')=='opencode':return opencode_script(j.get('model'),prompt)
        if j.get('provider','gemini')!='gemini':abort(400)
        key=os.getenv('GEMINI_API_KEY')
        if not key:return {'error':'Configure GEMINI_API_KEY e reinicie o Studio.'},400
        payload=dict(contents=[dict(parts=[dict(text=prompt)])],generationConfig=dict(responseMimeType='application/json'))
        req=urllib.request.Request('https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent',
            data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','x-goog-api-key':key})
        try:
            with urllib.request.urlopen(req,timeout=90) as r:
                return dict(result=json.load(r)['candidates'][0]['content']['parts'][0]['text'])
        except Exception:return {'error':'Gemini indisponível. Confira a chave e a cota ou importe o roteiro.'},502

    @app.post('/api/diretor/cenarios')
    def classify_scenes():
        j=request.get_json(silent=True) or {}
        lines=j.get('lines')
        allowed=('dia','floresta','noite','praia','cidade')
        if not isinstance(lines,list) or not 1<=len(lines)<=100 or any(not isinstance(x,str) or len(x)>500 for x in lines):abort(400)
        prompt=('Leia as falas de um vídeo curto em português e escolha o cenário visual de cada fala. '
                'Responda somente JSON no formato {"scenes":[...]}, com exatamente '+str(len(lines))+' itens. '
                'Cada item deve ser dia, floresta, noite, praia ou cidade. Inferir mudanças pelo sentido e contexto, '
                'sem inventar lugares quando a fala não dá pista; nesses casos mantenha o cenário anterior. '
                'Comece em dia. Falas: '+json.dumps(lines,ensure_ascii=False))
        provider=j.get('provider','opencode')
        if provider=='gemini' and os.getenv('GEMINI_API_KEY'):
            payload=dict(contents=[dict(parts=[dict(text=prompt)])],generationConfig=dict(responseMimeType='application/json'))
            req=urllib.request.Request('https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent',
                data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','x-goog-api-key':os.environ['GEMINI_API_KEY']})
            try:
                with urllib.request.urlopen(req,timeout=45) as r: raw=json.load(r)['candidates'][0]['content']['parts'][0]['text']
            except Exception:return {'error':'Gemini indisponível para analisar os cenários.'},502
        else:
            result=opencode_script(j.get('model') or next(iter(FREE_MODELS)),prompt)
            if isinstance(result,tuple):return result
            raw=result['result']
        try:
            answer=json.loads(raw)
            scenes=answer.get('scenes')
            if not isinstance(scenes,list) or len(scenes)!=len(lines) or any(x not in allowed for x in scenes):raise ValueError()
            return dict(scenes=scenes,provider=provider)
        except (ValueError,TypeError,AttributeError):return {'error':'A IA retornou cenários fora do formato esperado.'},502

    def imagem(cast,places,line,visual):
        try:raw=palco.quadro(dict(visual=visual,elenco=cast,lugares=places,quadro=line['quadro'],lines=[line]))
        except Exception:
            traceback.print_exc()
            return None
        return 'data:image/jpeg;base64,'+base64.b64encode(raw).decode()

    @app.post('/api/diretor/previa')
    def preview_scene():
        j=request.get_json()
        cast,places,scenes=montar_palco(j)
        n=j.get('index')
        if type(n) is not int or not 0<=n<len(scenes):abort(400)
        s=scenes[n]
        # Um instante no meio da cena, com a boca aberta de quem fala.
        s.update(inicio=0,fim=4,start=0,end=4 if s['line'] or s['audio'] else 0,quadro=2.1,cues=[dict(start=0,end=4,value='D')] if s['line'] or s['audio'] else [])
        image=imagem(cast,places,s,j.get('visual'))
        if not image:return {'error':'O palco 3D não respondeu. Confira o módulo Animação.'},502
        raw=j['scenes'][n];names=[a.get('name') for a in j['actors']]
        return dict(image=image,lido=visual.resumo_cena(places,s,j['actors']),ignorado=visual.ignorado(raw.get('place'))+visual.ignorado(raw.get('action'),names,True))

    @app.post('/api/diretor/avisos')
    def warnings():
        j=request.get_json()
        montar_palco(j)
        return dict(ignorado=visual.avisos(j['actors'],j['scenes']))

    @app.post('/api/diretor/personagem')
    def preview_actor():
        j=request.get_json()
        cast,_,_=montar_palco(dict(actors=[j],scenes=[{}],visual=j.get('visual')))
        line=dict(lugar=0,who=-1,line='',cast=[0],camera='close',moves={'0':'acena'},moods={'0':'feliz'},inicio=0,fim=4,start=0,end=0,quadro=1.2,cues=[])
        place=dict(nome='estudio',interior=True,ceu='8fa8d8',chao='6f86b8',luz='dia',clima=[],itens=[])
        image=imagem(cast,[place],line,j.get('visual'))
        if not image:return {'error':'O palco 3D não respondeu. Confira o módulo Animação.'},502
        return dict(image=image,lido=visual.resumo_personagem(cast[0]),ignorado=visual.ignorado(j.get('look'),[j.get('name')]))

    @app.post('/api/diretor/gerar')
    def animate():
        j=request.get_json()
        title=j.get('titulo')
        if j.get('nicho') not in ('animacoes','novelas') or not isinstance(title,str) or not 0<len(title.strip())<=80:abort(400)
        cast,places,scenes=montar_palco(j)
        if any(s['line'] and not re.search(r'\w',s['line']) for s in scenes):return {'error':'Há uma fala só com sinais. Escreva palavras ou deixe em branco.'},400
        try:plano=ia.ler(j,base,len(scenes))
        except ia.Recusa as e:return {'error':str(e)},400
        for i,s in enumerate(scenes):
            if s['audio'] and not (media/s['audio']['clip']).is_file():return {'error':f'A narração da cena {i+1} não está mais neste PC. Importe de novo ou use a voz do Studio.'},400
        p=base/'projetos'/uuid.uuid4().hex
        p.mkdir()
        # O projeto leva a própria cópia: mexer na cena depois não muda o que já está na fila.
        for i,s in enumerate(scenes):
            if s['audio']:
                s['audio']=dict(s['audio'],arquivo=f'narracao{i}.wav')
                shutil.copy2(media/s['audio']['clip'],p/f'narracao{i}.wav')
        script='\n'.join(s['line'] for s in scenes if s['line']) or title
        store.save(p/'roteiro.json',dict(titulo=title,nicho=j['nicho'],script=script,subs=bool(j.get('subs')),visual=j.get('visual'),elenco=cast,lugares=places,cenas=scenes,ia=plano))
        (p/'nome').write_text(title,encoding='utf8')
        (p/'estado').write_text('Na fila')
        pool.submit(palco.render,p)
        return dict(id=p.name)

    @app.post('/api/diretor/clipe')
    def upload():
        if not request.content_length or request.content_length>150*1024**2:abort(413)
        f=request.files.get('file')
        if not f or not f.filename.lower().endswith('.mp4'):abort(400)
        path=media/(uuid.uuid4().hex+'.mp4')
        try:
            f.save(path)
            duration,audio=probe(path)
            return dict(clip=path.name,duration=duration,audio=audio)
        except Exception:
            path.unlink(missing_ok=True)
            return {'error':'Use um MP4 válido de até 120 segundos e 150 MB.'},400

    @app.get('/api/diretor/clipe/<name>')
    def preview_clip(name):
        if not valid(name):abort(404)
        return send_file(media/name,conditional=True)

    @app.post('/api/diretor/montar')
    def build():
        j=request.get_json()
        scenes=j.get('scenes')
        if not isinstance(scenes,list) or not 1<=len(scenes)<=16:abort(400)
        if j.get('nicho') not in ('animacoes','novelas') or not 0<len(j['titulo'].strip())<=80:abort(400)
        for s in scenes:
            if not valid(s.get('clip')) or s.get('approved') is not True or s.get('seconds') not in (4,6,8) or not isinstance(s.get('line'),str) or len(s['line'])>300:abort(400)
        p=base/'projetos'/uuid.uuid4().hex
        p.mkdir()
        j['script']='\n'.join(s['line'] for s in scenes if s['line'].strip()) or j['titulo']
        store.save(p/'roteiro.json',j)
        (p/'nome').write_text(j['titulo'],encoding='utf8')
        (p/'estado').write_text('Na fila')
        pool.submit(assemble,p,media,scenes,bool(j.get('subs')))
        return dict(id=p.name)

