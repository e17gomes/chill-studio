"""Capas 9:16 e miniaturas 16:9 compostas localmente com FFmpeg; o título vai por arquivo ASS, nunca na linha de comando."""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path
from flask import abort, request, send_file
from backend.cortes.editor_legendas import RUNNER, clip_path, read

W,H=1080,1920
SAFE=(60,270,950,1540)  # x1,y1,x2,y2: fora disso a interface das redes pode cobrir
LARGA=(1280,720)  # miniatura do YouTube
SAFE_LARGA=(40,40,1240,620)  # a duração do vídeo cobre o canto de baixo
FONTS=('Arial','Impact','Verdana','Georgia')
NICHES=('chill','animacoes','novelas')
STYLE=('fonte','cor','contorno','posicao','tamanho')
def fill(tela):return f'scale={tela[0]}:{tela[1]}:force_original_aspect_ratio=increase,crop={tela[0]}:{tela[1]},setsar=1'

def ffmpeg(args,cwd=None,tool='ffmpeg'):
    return subprocess.run([tool,*args],cwd=cwd,stdin=subprocess.DEVNULL,capture_output=True,check=True,timeout=90,
                          creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))

def duration(video):
    return float(ffmpeg(['-v','error','-show_entries','format=duration','-of','csv=p=0',str(video)],tool='ffprobe').stdout)

def screen(video):
    """Vídeo deitado ganha miniatura 16:9; os outros, capa 9:16."""
    w,h=map(int,ffmpeg(['-v','error','-select_streams','v:0','-show_entries','stream=width,height','-of','csv=p=0:s=x',str(video)],tool='ffprobe').stdout.decode().split()[0].split('x')[:2])
    return LARGA if w>h else (W,H)

def clean(video,time):
    """Imagem da cena sem legenda por cima, quando o Canal dark a guardou."""
    project=video.parents[2]
    m=read(project/'montagem.json') if video.name=='video.mp4' else None
    if not m:return None
    scene=next((i for i,q,n in m['cortes'] if q<=time*30<q+n),None)
    images=m['imagens'][scene] if scene is not None else []
    if not images or not images[0].get('credito') and not images[0].get('gerada'):return None  # gráfico: o desenho só existe no vídeo
    first=next(q for i,q,n in m['cortes'] if i==scene)
    path=project/'cenas'/images[sum(i==scene and first<q<=time*30 for i,q,n in m['cortes'])%len(images)]['arquivo']
    return path if path.is_file() else None

def frame(video,time,out):
    image=clean(video,time)
    if image:return ffmpeg(['-nostdin','-y','-v','error','-i',str(image),'-frames:v','1','-vf',fill(screen(video)),'-q:v','2',str(out)])
    time=max(0,min(time,duration(video)-.1))
    ffmpeg(['-nostdin','-y','-v','error','-ss',f'{time:.3f}','-i',str(video),'-frames:v','1','-vf',fill(screen(video)),'-q:v','2',str(out)])

def validate(value,keys):
    if not isinstance(value,dict):abort(400)
    out={k:value.get(k) for k in keys}
    number=lambda k,lo,hi:type(out[k]) in (int,float) and lo<=out[k]<=hi
    ok=(out['fonte'] in FONTS and all(re.fullmatch('#[0-9a-fA-F]{6}',str(out[k])) for k in ('cor','contorno'))
        and number('posicao',10,90) and number('tamanho',40,180))
    if 'titulo' in keys:
        ok=ok and isinstance(out['titulo'],str) and 0<len(out['titulo'].strip())<=120 and number('tempo',0,36000) and out['nicho'] in NICHES
    if not ok:abort(400)
    return out

# Próprios daqui: capas de criações funcionam sem o módulo de cortes (Clipsmith) instalado.
def _ass_color(rgb):return f'&H00{rgb[5:7]}{rgb[3:5]}{rgb[1:3]}'.upper()

def _clean(text):return text.replace('\\','').replace('{','(').replace('}',')').strip()

def ass(doc,color,outline,tela=(W,H)):
    width=max(6,int((1100 if tela[0]>tela[1] else 800)/(doc['tamanho']*.55)))  # centrado, cabe na área segura
    lines=[x for part in doc['titulo'].splitlines() for x in textwrap.wrap(part,width,break_long_words=False)]
    text=r'\N'.join(_clean(x) for x in lines)
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {tela[0]}
PlayResY: {tela[1]}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: T,{doc['fonte']},{round(doc['tamanho'])},{_ass_color(color)},{_ass_color(color)},{_ass_color(outline)},{_ass_color(outline)},-1,0,0,0,100,100,0,0,1,8,0,5,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:10.00,T,,0,0,0,,{{\\pos({tela[0]//2},{round(tela[1]*doc['posicao']/100)})}}{text}
"""

def compose(video,doc,out):
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)/'quadro.jpg'
        frame(video,doc['tempo'],base)
        (base.parent/'t.ass').write_text(ass(doc,doc['cor'],doc['contorno'],screen(video)),encoding='utf8')
        ffmpeg(['-nostdin','-y','-v','error','-i','quadro.jpg','-vf','subtitles=t.ass','-frames:v','1','-q:v','2',str(out.resolve())],cwd=tmp)

def text_box(doc,tela=(W,H)):
    """Caixa real do título (x1,y1,x2,y2), medida pelo próprio libass sobre fundo preto."""
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp)/'t.ass').write_text(ass(doc,'#FFFFFF','#FFFFFF',tela),encoding='utf8')
        log=ffmpeg(['-nostdin','-v','info','-f','lavfi','-i',f'color=black:s={tela[0]}x{tela[1]}','-vf','subtitles=t.ass,bbox','-frames:v','1','-f','null','-'],cwd=tmp).stderr.decode(errors='replace')
    found=re.search(r'x1:(\d+) x2:(\d+) y1:(\d+) y2:(\d+)',log)
    if not found:return None
    x1,x2,y1,y2=map(int,found.groups())
    return x1,y1,x2,y2

def find_faces(video,time):
    """Rostos no quadro, ou None quando não há detector local."""
    try:
        with tempfile.TemporaryDirectory() as tmp:
            image=Path(tmp)/'quadro.jpg'
            frame(video,time,image)
            done=subprocess.run([sys.executable,str(RUNNER),'rostos',str(image)],stdin=subprocess.DEVNULL,capture_output=True,
                                check=True,timeout=60,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        return json.loads(done.stdout.decode().strip().splitlines()[-1])
    except (OSError,subprocess.SubprocessError,ValueError,IndexError):return None

def alerts(box,faces,tela=(W,H)):
    if not box:return ['O título não apareceu na capa. Revise o texto, a fonte e a cor.']
    x1,y1,x2,y2=box
    out=[];safe=SAFE_LARGA if tela[0]>tela[1] else SAFE
    if x1<=1 or y1<=1 or x2>=tela[0]-2 or y2>=tela[1]-2:out.append('Título cortado pela borda. Diminua o tamanho ou quebre a linha.')
    elif x1<safe[0] or y1<safe[1] or x2>safe[2] or y2>safe[3]:out.append('Título fora da área de segurança: a interface das redes pode cobri-lo.')
    if any(x<x2 and x+w>x1 and y<y2 and y+h>y1 for x,y,w,h in faces or []):out.append('Título sobre um rosto.')
    return out

def install(app,base,pool,store,lock):
    presets=base/'identidade.json'

    def paths(i,name):
        video=clip_path(base,i,name)
        project,stem=base/'projetos'/i,video.stem
        return video,project,project/'capas'/stem,project/'cache/capas'/stem

    def saved(folder):
        file=folder/'capa.json'
        return store.load(file) if file.exists() else None

    def preview_file(video,cache,doc):
        cache.mkdir(parents=True,exist_ok=True)
        out=cache/('previa-'+hashlib.sha256(json.dumps(doc,sort_keys=True).encode()).hexdigest()[:12]+'.jpg')
        if not out.exists():compose(video,doc,out)
        return out

    def failure():
        app.logger.exception('capas')
        return {'error':'O FFmpeg não conseguiu ler o vídeo ou montar a capa. Confira o módulo de vídeo.'},500

    @app.get('/api/capas/<i>/<name>',endpoint='cover_cover')
    def cover(i,name):
        video,project,folder,_=paths(i,name)
        script=read(project/'roteiro.json',{})
        try:dur,tela=duration(video),screen(video)
        except (OSError,subprocess.SubprocessError,ValueError):return failure()
        return dict(capa=saved(folder),nicho=script.get('nicho','chill'),duracao=dur,larga=tela==LARGA,
                    sugestoes=[round(dur*x,2) for x in (.15,.5,.85)],
                    predefinicoes=store.load(presets) if presets.exists() else {})

    @app.post('/api/capas/predefinicoes/<niche>',endpoint='cover_preset')
    def preset(niche):
        if niche not in NICHES:abort(404)
        value=validate(request.get_json(silent=True),STYLE)
        with lock:
            current=store.load(presets) if presets.exists() else {}
            store.save(presets,{**current,niche:value})
        return {'ok':True}

    @app.post('/api/capas/<i>/<name>',endpoint='cover_save')
    def save(i,name):
        video,_,folder,cache=paths(i,name)
        doc=validate(request.get_json(silent=True),('titulo','nicho','tempo',*STYLE))
        with lock:
            folder.mkdir(parents=True,exist_ok=True)
            store.save(folder/'capa.json',doc)
        try:
            out=preview_file(video,cache,doc)
            tela=screen(video)
            box=text_box(doc,tela)
        except (OSError,subprocess.SubprocessError,ValueError):return failure()
        faces=find_faces(video,doc['tempo'])
        return dict(versao=out.stem,alertas=alerts(box,faces,tela),rosto=faces is not None)

    @app.post('/api/capas/<i>/<name>/exportar',endpoint='cover_export')
    def export(i,name):
        video,_,folder,_=paths(i,name)
        kind=(request.get_json(silent=True) or {}).get('formato')
        doc=saved(folder)
        if kind not in ('png','jpg') or not doc:abort(400)
        try:
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                out=Path(tmp)/('capa.'+kind)
                compose(video,doc,out)
                out.replace(folder/(video.stem+'-capa.'+kind))
        except (OSError,subprocess.SubprocessError,ValueError):return failure()
        return {'ok':True}

    @app.get('/midia/capas/<i>/<name>/previa',endpoint='cover_preview')
    def preview(i,name):
        video,_,folder,cache=paths(i,name)
        doc=saved(folder)
        if not doc:abort(404)
        return send_file(preview_file(video,cache,doc),max_age=0)

    @app.get('/midia/capas/<i>/<name>/quadro/<int:n>',endpoint='cover_suggestion')
    def suggestion(i,name,n):
        video,_,_,cache=paths(i,name)
        if n>2:abort(404)
        out=cache/f'quadro-{n}.jpg'
        if not out.exists():
            cache.mkdir(parents=True,exist_ok=True)
            frame(video,duration(video)*(.15,.5,.85)[n],out)
        return send_file(out,max_age=0)

    @app.get('/midia/capas/<i>/<name>/<any(png,jpg):kind>',endpoint='cover_download')
    def download(i,name,kind):
        video,_,folder,_=paths(i,name)
        out=folder/(video.stem+'-capa.'+kind)
        if not out.is_file():abort(404)
        return send_file(out,as_attachment=True,max_age=0)
