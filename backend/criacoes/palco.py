import json, subprocess, tempfile, traceback, re
from pathlib import Path
from backend import ROOT
from backend.criacoes import ia
from motor.roles import frases

base=ROOT/'motor'

def stamp(t):
    n=round(t*100)
    return f"0:{n//6000:02}:{n//100%60:02}.{n%100:02}"

def trechos(line):
    """(início, fim, texto) de cada legenda. Nenhuma atravessa o fim de uma frase."""
    parts=line.get('frases')
    if not parts:
        # Trabalhos antigos e clipes prontos: só se sabe o tempo da fala inteira.
        parts,t=[],line['start'];texts=frases(line['line']);total=sum(map(len,texts)) or 1
        for text in texts:
            end=t+(line['end']-line['start'])*len(text)/total
            parts.append(dict(texto=text,start=t,end=end));t=end
    for f in parts:
        chunks=['']
        for word in re.sub(r'[{}\\]','',f['texto']).split():
            if chunks[-1] and len(chunks[-1])+len(word)>33: chunks.append('')
            chunks[-1]=(chunks[-1]+' '+word).strip()
        t=f['start'];total=sum(map(len,chunks)) or 1
        for part in chunks:
            end=t+(f['end']-f['start'])*len(part)/total
            yield t,end,part
            t=end

def captions(lines):
    ass="""[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Voz,Arial Black,55,&H00FFFFFF,&H00FFFFFF,&H00211420,&H80000000,-1,0,0,0,100,100,0,0,1,5,3,2,65,65,255,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    for line in lines:
        if not line['line'].strip(): continue
        for t,end,part in trechos(line):
            color='FFFFFF' if not line['who'] else '83F7FF'
            ass+=f'Dialogue: 0,{stamp(t)},{stamp(end)},Voz,,0,0,0,,{{\\c&H{color}&}}{part}\n'
    return ass

def godot(data,movie,frames):
    return [next(base.glob('Godot*console.exe')),'--path',base/'palco','--write-movie',movie,
            '--quit-after',frames,'--fixed-fps',24,'--disable-vsync','--',data]

def quadro(data):
    """JPEG de um instante do palco, com o mesmo render do episódio."""
    with tempfile.TemporaryDirectory(prefix='chill-') as d:
        d=Path(d)
        (d/'palco.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
        log=subprocess.run(list(map(str,godot(d/'palco.json',d/'q.png',2))),stdin=subprocess.DEVNULL,cwd=d,capture_output=True,
                           creationflags=0x08000000,check=True,timeout=60)
        if b'ERROR:' in log.stdout+log.stderr: raise RuntimeError((log.stdout+log.stderr).decode('utf8','replace')[-2000:])
        subprocess.run(['ffmpeg','-v','error','-i',str(sorted(d.glob('q*.png'))[-1]),'-vf','scale=432:-2','-q:v','3','q.jpg'],
                       stdin=subprocess.DEVNULL,cwd=d,creationflags=0x08000000,check=True,timeout=30)
        return (d/'q.jpg').read_bytes()

def render(p):
    p=p.resolve()
    def state(s): (p/'estado').write_text(s,encoding='utf8')
    def run(cmd,log):
        subprocess.run(list(map(str,cmd)),stdin=subprocess.DEVNULL,cwd=p,stdout=log,stderr=subprocess.STDOUT,
                       creationflags=0x08000000,check=True,timeout=14400) # 100 falas numa CPU ocupada passam de meia hora
    try:
        with (p/'motor.log').open('wb') as log:
            if not (p/'palco.json').exists():
                run([base/'voz/Scripts/python.exe',base/'dialogo.py',p],log)
            data=json.loads((p/'palco.json').read_text(encoding='utf8'))
            state('Renderizando em 3D')
            run(godot(p/'palco.json',p/'render.avi',data['frames']),log)
            if b'ERROR:' in (p/'motor.log').read_bytes(): raise RuntimeError('Falha no palco 3D. Confira motor.log')
            cenas,recado=[],''
            cfg=json.loads((p/'roteiro.json').read_text(encoding='utf8')).get('ia') if data.get('elenco') else None
            if cfg:cenas,recado=ia.animar(p,data,cfg,ia.chave(p.parents[1]),state)
            state('Adicionando legendas')
            (p/'legenda.ass').write_text(captions(data['lines'] if data.get('subs',True) else []),encoding='utf8')
            out=p/'saida/clips'
            out.mkdir(parents=True,exist_ok=True)
            extras=[x for f,_,_ in cenas for x in ('-threads',1,'-i',f)]
            run(['ffmpeg','-y','-v','error','-i','render.avi','-i','vozes.wav',*extras,'-filter_complex',ia.filtro(cenas),'-map','[v]','-map','1:a:0',
                 '-c:v','libx264','-crf',17,'-preset','veryfast','-threads',3,
                 '-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart','final.mp4'],log)
            (p/'final.mp4').replace(out/'episodio.mp4')
        if recado:(p/'log').write_text(recado,encoding='utf8')
        else:(p/'log').unlink(missing_ok=True)
        state('Pronto')
    except Exception:
        (p/'log').write_text(traceback.format_exc(),encoding='utf8')
        state('Erro')
    finally:
        (p/'render.avi').unlink(missing_ok=True)

