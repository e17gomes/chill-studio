import sys, json, subprocess, re, math, wave, unicodedata
from pathlib import Path
import numpy as np
from kokoro_onnx import Kokoro
import onnxruntime as ort
from roles import parts

base=Path(__file__).resolve().parent
p=Path(sys.argv[1])
j=json.loads((p/'roteiro.json').read_text(encoding='utf8'))
kids=j['nicho']=='animacoes'
cenas=j.get('cenas')
state=p/'estado'
state.write_text('Carregando vozes')
opts=ort.SessionOptions()
opts.intra_op_num_threads=3
opts.inter_op_num_threads=1
session=ort.InferenceSession(str(base/'kokoro-v1.0.int8.onnx'),sess_options=opts,providers=['CPUExecutionProvider'])
model=Kokoro.from_session(session,str(base/'voices-v1.0.bin'))
rhubarb=next(base.glob('Rhubarb*/rhubarb.exe'))
dialogue=[(c['who'],c['line'],c['voz']) for c in cenas] if cenas else list(parts(j))
lines=[line for _,line,_ in dialogue]
scene_plan=j.get('scenePlan')
if not isinstance(scene_plan,list) or len(scene_plan)!=len(dialogue) or any(s not in ('dia','floresta','noite','praia','cidade') for s in scene_plan): scene_plan=None
timeline=[]
scene=j.get('cenario','auto')
current_scene='dia' if scene=='auto' else scene
def scene_for(text, current):
    text=unicodedata.normalize('NFD',text.lower())
    text=''.join(c for c in text if unicodedata.category(c)!='Mn')
    keys=(('praia',r'\b(praia|mar|oceano|areia|onda|litoral)\b'),('floresta',r'\b(floresta|mata|selva|arvore|bosque|folha)\w*\b'),('noite',r'\b(noite|escuro|lua|madrugada)\w*\b'),('cidade',r'\b(cidade|rua|predio|avenida|bairro|praca)\w*\b'),('dia',r'\b(dia|manha|sol|amanhecer)\b'))
    for name,pattern in keys:
        if re.search(pattern,text): return name
    return current
def write(path,samples):
    with wave.open(str(path),'wb') as w:
        w.setparams((1,2,24000,0,'NONE',''))
        w.writeframes((np.clip(samples,-1,1)*32000).astype('<i2').tobytes())
rate=24000
audio=[np.zeros(8400)]
cursor=8400
for i,(who,line,voice) in enumerate(dialogue):
    cena=cenas[i] if cenas else None
    if cena and not line:
        size=round((cena['seconds'] or 4)*rate)
        timeline.append(dict(cena,start=cursor/rate,end=cursor/rate,inicio=cursor/rate if i else 0,cues=[]))
        audio.append(np.zeros(size));cursor+=size
        continue
    state.write_text(f'Voz {i+1} de {len(lines)}')
    tom=cena['tom'] if cena else 1
    samples,sr=model.create(line,voice=voice,lang='pt-br',speed=float(j.get('speed',1))/tom)
    if tom!=1: samples=np.interp(np.arange(0,len(samples)-1,tom),np.arange(len(samples)),samples) # tom sem mudar a duração
    if sr!=rate or len(samples)<1200:raise ValueError('Fala inválida')
    samples=samples*.86/max(.1,np.max(np.abs(samples)))
    tmp=p/'fala.wav'
    write(tmp,samples)
    state.write_text(f'Sincronizando {i+1} de {len(lines)}')
    cues=[]
    if who>=0 if cenas else who!=2:
        subprocess.run([str(rhubarb),'-q','-r','phonetic','-f','json','--threads','2','-o',str(p/'fala.json'),str(tmp)],stdout=subprocess.PIPE,check=True,timeout=180,creationflags=0x08000000)
        cues=json.loads((p/'fala.json').read_bytes())['mouthCues']
    start=cursor/rate
    if cena:
        rest=max(9600,round(cena['seconds']*rate)-len(samples))
        timeline.append(dict(cena,start=start,end=start+len(samples)/rate,inicio=start if i else 0,cues=cues))
        audio.extend([samples,np.zeros(rest)])
        cursor+=len(samples)+rest
        continue
    if scene=='auto': current_scene=scene_plan[i] if scene_plan else scene_for(line,current_scene)
    timeline.append(dict(who=who,line=line,start=start,end=start+len(samples)/rate,cues=cues,cenario=current_scene,
                         mood='question' if '?' in line else 'excited' if '!' in line else 'talk',
                         prop=bool(re.search(r'recibo|bilhete|carta|papel|nota fiscal',line,re.I))))
    rest=14400 if i==len(lines)-1 else 7200
    audio.extend([samples,np.zeros(rest)])
    cursor+=len(samples)+rest
frames=math.ceil(cursor/1000)
audio.append(np.zeros(frames*1000-cursor))
write(p/'vozes.wav',np.concatenate(audio))
if cenas:
    for a,b in zip(timeline,timeline[1:]): a['fim']=b['inicio']
    timeline[-1]['fim']=frames/24
(p/'palco.json').write_text(json.dumps(dict(elenco=j['elenco'],lugares=j['lugares'],subs=j['subs'],visual=j.get('visual'),frames=frames,lines=timeline),ensure_ascii=False) if cenas else json.dumps(dict(kids=kids,art=j.get('art','voxel' if kids else 'fruit'),cenario='dia' if scene=='auto' else scene,frames=frames,lines=timeline),ensure_ascii=False),encoding='utf8')
(p/'fala.wav').unlink(missing_ok=True)

