import sys, json, subprocess, re, math, wave
from pathlib import Path
import numpy as np
from supertonic import TTS
from roles import frases, no_audio

base=Path(__file__).resolve().parent
p=Path(sys.argv[1])
j=json.loads((p/'roteiro.json').read_text(encoding='utf8'))
cenas=j['cenas']
state=p/'estado'
state.write_text('Carregando vozes')
model=TTS(model_dir=base/'supertonic3',auto_download=False,intra_op_num_threads=3,inter_op_num_threads=1)
rate=model.sample_rate
# Trabalhos criados antes da troca de vozes.
ANTIGAS=dict(pf_dora='F1',pm_alex='M4',pm_santa='M2')
rhubarb=next(base.glob('Rhubarb*/rhubarb.exe'))
dialogue=[(c['who'],c['line'],c['voz']) for c in cenas]
lines=[line for _,line,_ in dialogue]
timeline=[]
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
def dizer(line,voice,speed,tom):
    """Uma síntese por frase: a legenda sabe onde cada uma começa e acaba."""
    audio,parts,at=[],[],0
    for text in frases(line):
        if audio:audio.append(np.zeros(ENTRE));at+=ENTRE
        samples=falar(text,voice,speed,tom)
        parts.append((text,at/rate,(at+len(samples))/rate))
        audio.append(samples);at+=len(samples)
    return np.concatenate(audio),parts
def ler(path):
    with wave.open(str(path)) as w:
        own=w.getframerate();samples=np.frombuffer(w.readframes(w.getnframes()),'<i2')/32000
    return samples if own==rate else np.interp(np.arange(0,len(samples)-1,own/rate),np.arange(len(samples)),samples)
def write(path,samples):
    with wave.open(str(path),'wb') as w:
        w.setparams((1,2,rate,0,'NONE',''))
        w.writeframes((np.clip(samples,-1,1)*32000).astype('<i2').tobytes())
PAUSA=round(.18*rate) # entre uma fala e outra
ENTRE=round(.16*rate) # entre as frases da mesma fala
cursor=round(.15*rate)
audio=[np.zeros(cursor)]
for i,(who,line,voice) in enumerate(dialogue):
    cena=cenas[i]
    pronta=cena.get('audio')
    if not line and not pronta:
        size=round((cena['seconds'] or 4)*rate)
        timeline.append(dict(cena,start=cursor/rate,end=cursor/rate,inicio=cursor/rate if i else 0,cues=[]))
        audio.append(np.zeros(size));cursor+=size
        continue
    state.write_text(f'Voz {i+1} de {len(lines)}')
    if pronta:
        samples,parts=ler(p/pronta['arquivo']),no_audio(p/pronta['arquivo'],line)
    else:samples,parts=dizer(line,voice,float(j.get('speed',1)),cena['tom'])
    tmp=p/'fala.wav'
    write(tmp,samples)
    state.write_text(f'Sincronizando {i+1} de {len(lines)}')
    cues=[]
    if who>=0:
        subprocess.run([str(rhubarb),'-q','-r','phonetic','-f','json','--threads','2','-o',str(p/'fala.json'),str(tmp)],stdout=subprocess.PIPE,check=True,timeout=180,creationflags=0x08000000)
        cues=json.loads((p/'fala.json').read_bytes())['mouthCues']
    before,after=(round(float(pronta.get(k) or 0)*rate) if pronta else 0 for k in ('antes','depois'))
    opens=cursor/rate
    start=(cursor+before)/rate
    # A duração escolhida só vale para cena muda: esticar uma fala vira silêncio.
    rest=(round(.5*rate) if i==len(lines)-1 else PAUSA)+after
    timeline.append(dict(cena,start=start,end=start+len(samples)/rate,inicio=opens if i else 0,cues=cues,
        frases=[dict(texto=text,start=start+a,end=start+b) for text,a,b in parts]))
    audio.extend([np.zeros(before),samples,np.zeros(rest)])
    cursor+=before+len(samples)+rest
frames=math.ceil(cursor*24/rate)
audio.append(np.zeros(round(frames*rate/24)-cursor))
write(p/'vozes.wav',np.concatenate(audio))
for a,b in zip(timeline,timeline[1:]): a['fim']=b['inicio']
timeline[-1]['fim']=frames/24
(p/'palco.json').write_text(json.dumps(dict(elenco=j['elenco'],lugares=j['lugares'],subs=j['subs'],visual=j.get('visual'),frames=frames,lines=timeline),ensure_ascii=False),encoding='utf8')
(p/'fala.wav').unlink(missing_ok=True)

