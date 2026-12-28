"""Narração pronta para uma cena: arquivo da pessoa ou a voz Antônio, que é online."""
import re, subprocess, uuid, wave
from flask import abort, request, send_file
from backend.criacoes import palco
from motor.roles import no_audio

VOZ,RITMO='pt-BR-AntonioNeural','+18%'
LIMITE=30*1024**2

def valida(audio):
    """Formato do campo `audio` de uma cena; None = voz do Studio."""
    if audio is None:return True
    number=lambda v:v is None or type(v) in (int,float) and 0<=v<=10
    return isinstance(audio,dict) and isinstance(audio.get('clip'),str) and bool(re.fullmatch('[a-f0-9]{32}[.]wav',audio['clip'])) and number(audio.get('antes')) and number(audio.get('depois'))

def guardar(media,data,kind):
    """Converte para o WAV que a prévia toca e o episódio usa."""
    path=media/(uuid.uuid4().hex+'.wav')
    try:
        subprocess.run(['ffmpeg','-nostdin','-y','-v','error','-protocol_whitelist','pipe','-f',kind,'-i','pipe:0','-map','0:a:0','-t','121','-ac','1','-ar','44100','-c:a','pcm_s16le',
            '-map_metadata','-1',str(path)],input=data,capture_output=True,check=True,timeout=120,creationflags=0x08000000)
        with wave.open(str(path)) as w:length=w.getnframes()/w.getframerate()
        if not .2<=length<=120:raise ValueError()
        return dict(clip=path.name,duration=round(length,2))
    except Exception:
        path.unlink(missing_ok=True)
        raise

def sintetizar(line):
    import edge_tts
    # A chamada sai do PC: o texto da fala vai para a Microsoft.
    return b''.join(c['data'] for c in edge_tts.Communicate(line,VOZ,rate=RITMO).stream_sync() if c['type']=='audio')

def install(app,media):
    def achar(name):
        if not re.fullmatch('[a-f0-9]{32}[.]wav',name) or not (media/name).is_file():abort(404)
        return media/name

    @app.post('/api/diretor/narracao')
    def import_narration():
        if not request.content_length or request.content_length>LIMITE:return {'error':'Use um arquivo de até 30 MB.'},413
        f=request.files.get('file')
        kind=f.filename.lower().rsplit('.',1)[-1] if f else ''
        if kind not in ('wav','mp3'):return {'error':'Use um arquivo WAV ou MP3.'},400
        try:return guardar(media,f.read(),kind)
        except Exception:return {'error':'Não foi possível ler o áudio. Use WAV ou MP3 de até 2 minutos.'},400

    @app.post('/api/diretor/antonio')
    def antonio():
        line=(request.get_json(silent=True) or {}).get('line')
        if not isinstance(line,str) or not re.search(r'\w',line) or len(line)>300:return {'error':'Escreva a fala antes de gerar a voz.'},400
        try:return guardar(media,sintetizar(line),'mp3')
        except ImportError:return {'error':'A voz Antônio não veio nesta instalação. Use a voz do Studio ou importe um áudio.'},503
        except Exception:return {'error':'A voz Antônio não respondeu. Confira a internet ou use a voz do Studio.'},502

    @app.get('/api/diretor/narracao/<name>')
    def play_narration(name):return send_file(achar(name),conditional=True)

    @app.post('/api/diretor/legenda')
    def sync_captions():
        j=request.get_json(silent=True) or {}
        line=j.get('line')
        if not isinstance(line,str) or len(line)>300 or not isinstance(j.get('clip'),str):abort(400)
        parts=[dict(texto=t,start=a,end=b) for t,a,b in no_audio(achar(j['clip']),line)]
        return dict(trechos=[dict(inicio=a,fim=b,texto=t) for a,b,t in palco.trechos(dict(line=line,frases=parts))] if parts else [])
