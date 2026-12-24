import sys, json, subprocess, re, math, wave
from pathlib import Path
import numpy as np
from kokoro_onnx import Kokoro
import onnxruntime as ort
from roles import parts

base=Path(__file__).resolve().parent
p=Path(sys.argv[1])
j=json.loads((p/'roteiro.json').read_text(encoding='utf8'))
kids=j['nicho']=='animacoes'
state=p/'estado'
state.write_text('Carregando vozes')
opts=ort.SessionOptions()
opts.intra_op_num_threads=3
opts.inter_op_num_threads=1
session=ort.InferenceSession(str(base/'kokoro-v1.0.int8.onnx'),sess_options=opts,providers=['CPUExecutionProvider'])
model=Kokoro.from_session(session,str(base/'voices-v1.0.bin'))
rhubarb=next(base.glob('Rhubarb*/rhubarb.exe'))
lines=[l.strip() for l in j['script'].splitlines() if l.strip()]
timeline=[]
def write(path,samples):
    with wave.open(str(path),'wb') as w:
        w.setparams((1,2,24000,0,'NONE',''))
        w.writeframes((np.clip(samples,-1,1)*32000).astype('<i2').tobytes())
rate=24000
audio=[np.zeros(8400)]
cursor=8400
for i,(who,line,voice) in enumerate(parts(j)):
    state.write_text(f'Voz {i+1} de {len(lines)}')
    samples,sr=model.create(line,voice=voice,lang='pt-br',speed=float(j.get('speed',1)))
    if sr!=rate or len(samples)<1200:raise ValueError('Fala inválida')
    samples=samples*.86/max(.1,np.max(np.abs(samples)))
    tmp=p/'fala.wav'
    write(tmp,samples)
    state.write_text(f'Sincronizando {i+1} de {len(lines)}')
    cues=[]
    if who!=2:
        subprocess.run([str(rhubarb),'-q','-r','phonetic','-f','json','--threads','2','-o',str(p/'fala.json'),str(tmp)],stdout=subprocess.PIPE,check=True,timeout=180,creationflags=0x08000000)
        cues=json.loads((p/'fala.json').read_bytes())['mouthCues']
    start=cursor/rate
    timeline.append(dict(who=who,line=line,start=start,end=start+len(samples)/rate,cues=cues,
                         mood='question' if '?' in line else 'excited' if '!' in line else 'talk',
                         prop=bool(re.search(r'recibo|bilhete|carta|papel|nota fiscal',line,re.I))))
    rest=14400 if i==len(lines)-1 else 7200
    audio.extend([samples,np.zeros(rest)])
    cursor+=len(samples)+rest
frames=math.ceil(cursor/1000)
audio.append(np.zeros(frames*1000-cursor))
write(p/'vozes.wav',np.concatenate(audio))
(p/'palco.json').write_text(json.dumps(dict(kids=kids,art=j.get('art','voxel' if kids else 'fruit'),frames=frames,lines=timeline),ensure_ascii=False),encoding='utf8')
tmp.unlink(missing_ok=True)

