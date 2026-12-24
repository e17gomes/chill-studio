import json, subprocess, traceback, re
from pathlib import Path

base=Path(__file__).resolve().parent/'motor'

def stamp(t):
    n=round(t*100)
    return f"0:{n//6000:02}:{n//100%60:02}.{n%100:02}"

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
        chunks=['']
        for word in re.sub(r'[{}\\]','',line['line']).split():
            if chunks[-1] and len(chunks[-1])+len(word)>33: chunks.append('')
            chunks[-1]=(chunks[-1]+' '+word).strip()
        t=line['start']
        total=sum(map(len,chunks)) or 1
        for part in chunks:
            end=t+(line['end']-line['start'])*len(part)/total
            color='FFFFFF' if not line['who'] else '83F7FF'
            ass+=f'Dialogue: 0,{stamp(t)},{stamp(end)},Voz,,0,0,0,,{{\\c&H{color}&}}{part}\n'
            t=end
    return ass

def render(p):
    p=p.resolve()
    def state(s): (p/'estado').write_text(s)
    def run(cmd,log):
        subprocess.run(list(map(str,cmd)),stdin=subprocess.DEVNULL,cwd=p,stdout=log,stderr=subprocess.STDOUT,
                       creationflags=0x08000000,check=True,timeout=1800)
    try:
        with (p/'motor.log').open('wb') as log:
            if not (p/'palco.json').exists():
                run([base/'voz/Scripts/python.exe',base/'dialogo.py',p],log)
            data=json.loads((p/'palco.json').read_text(encoding='utf8'))
            state('Renderizando em 3D')
            run([next(base.glob('Godot*console.exe')),'--path',base/'palco','--write-movie',p/'render.avi',
                 '--quit-after',data['frames'],'--fixed-fps',24,'--disable-vsync','--',p/'palco.json'],log)
            if b'ERROR:' in (p/'motor.log').read_bytes(): raise RuntimeError('Falha no palco 3D. Confira motor.log')
            state('Adicionando legendas')
            (p/'legenda.ass').write_text(captions(data['lines']),encoding='utf8')
            out=p/'saida/clips'
            out.mkdir(parents=True,exist_ok=True)
            run(['ffmpeg','-y','-v','error','-i','render.avi','-i','vozes.wav','-map','0:v:0','-map','1:a:0',
                 '-vf','ass=legenda.ass','-c:v','libx264','-crf',17,'-preset','veryfast','-threads',3,
                 '-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart','final.mp4'],log)
            (p/'final.mp4').replace(out/'episodio.mp4')
        (p/'log').unlink(missing_ok=True)
        state('Pronto')
    except Exception:
        (p/'log').write_text(traceback.format_exc(),encoding='utf8')
        state('Erro')
    finally:
        (p/'render.avi').unlink(missing_ok=True)

