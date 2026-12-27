import sys, json, subprocess, re, math, wave, unicodedata
from pathlib import Path
import numpy as np
from supertonic import TTS
from roles import parts

base=Path(__file__).resolve().parent
p=Path(sys.argv[1])
j=json.loads((p/'roteiro.json').read_text(encoding='utf8'))
kids=j['nicho']=='animacoes'
cenas=j.get('cenas')
state=p/'estado'
state.write_text('Carregando vozes')
model=TTS(model_dir=base/'supertonic3',auto_download=False,intra_op_num_threads=3,inter_op_num_threads=1)
rate=model.sample_rate
# Trabalhos criados antes da troca de vozes.
ANTIGAS=dict(pf_dora='F1',pm_alex='M4',pm_santa='M2')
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
def falar(line,voice,speed,tom):
    # <riso> e afins viram comando no modelo; texto da pessoa é só texto.
    samples,_=model.synthesize(re.sub('[<>]',' ',line),voice_style=model.get_voice_style(ANTIGAS.get(voice,voice)),
        lang='pt',total_steps=12,speed=min(2,max(.7,1.05*speed/tom)),silence_duration=.12)
    samples=np.asarray(samples,dtype=float).ravel()
    if tom!=1: samples=np.interp(np.arange(0,len(samples)-1,tom),np.arange(len(samples)),samples) # tom sem mudar a duração
    # O modelo devolve cerca de meio segundo vazio de cada lado: sobra só um respiro.
    heard=np.flatnonzero(np.abs(samples)>.015*np.max(np.abs(samples),initial=1e-9))
    if len(heard)<1200:raise ValueError('Fala inválida')
    samples=samples[max(0,heard[0]-round(.03*rate)):heard[-1]+round(.06*rate)]
    return samples*.86/np.max(np.abs(samples))
def write(path,samples):
    with wave.open(str(path),'wb') as w:
        w.setparams((1,2,rate,0,'NONE',''))
        w.writeframes((np.clip(samples,-1,1)*32000).astype('<i2').tobytes())
PAUSA=round(.18*rate) # entre uma fala e outra
cursor=round(.15*rate)
audio=[np.zeros(cursor)]
for i,(who,line,voice) in enumerate(dialogue):
    cena=cenas[i] if cenas else None
    if cena and not line:
        size=round((cena['seconds'] or 4)*rate)
        timeline.append(dict(cena,start=cursor/rate,end=cursor/rate,inicio=cursor/rate if i else 0,cues=[]))
        audio.append(np.zeros(size));cursor+=size
        continue
    state.write_text(f'Voz {i+1} de {len(lines)}')
    tom=cena['tom'] if cena else 1
    samples=falar(line,voice,float(j.get('speed',1)),tom)
    tmp=p/'fala.wav'
    write(tmp,samples)
    state.write_text(f'Sincronizando {i+1} de {len(lines)}')
    cues=[]
    if who>=0 if cenas else who!=2:
        subprocess.run([str(rhubarb),'-q','-r','phonetic','-f','json','--threads','2','-o',str(p/'fala.json'),str(tmp)],stdout=subprocess.PIPE,check=True,timeout=180,creationflags=0x08000000)
        cues=json.loads((p/'fala.json').read_bytes())['mouthCues']
    start=cursor/rate
    # A duração escolhida só vale para cena muda: esticar uma fala vira silêncio.
    rest=round(.5*rate) if i==len(lines)-1 else PAUSA
    if cena:
        timeline.append(dict(cena,start=start,end=start+len(samples)/rate,inicio=start if i else 0,cues=cues))
        audio.extend([samples,np.zeros(rest)])
        cursor+=len(samples)+rest
        continue
    if scene=='auto': current_scene=scene_plan[i] if scene_plan else scene_for(line,current_scene)
    timeline.append(dict(who=who,line=line,start=start,end=start+len(samples)/rate,cues=cues,cenario=current_scene,
                         mood='question' if '?' in line else 'excited' if '!' in line else 'talk',
                         prop=bool(re.search(r'recibo|bilhete|carta|papel|nota fiscal',line,re.I))))
    audio.extend([samples,np.zeros(rest)])
    cursor+=len(samples)+rest
frames=math.ceil(cursor*24/rate)
audio.append(np.zeros(round(frames*rate/24)-cursor))
write(p/'vozes.wav',np.concatenate(audio))
if cenas:
    for a,b in zip(timeline,timeline[1:]): a['fim']=b['inicio']
    timeline[-1]['fim']=frames/24
(p/'palco.json').write_text(json.dumps(dict(elenco=j['elenco'],lugares=j['lugares'],subs=j['subs'],visual=j.get('visual'),frames=frames,lines=timeline),ensure_ascii=False) if cenas else json.dumps(dict(kids=kids,art=j.get('art','voxel' if kids else 'fruit'),cenario='dia' if scene=='auto' else scene,frames=frames,lines=timeline),ensure_ascii=False),encoding='utf8')
(p/'fala.wav').unlink(missing_ok=True)

