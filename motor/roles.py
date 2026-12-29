import re, wave
from array import array

def parts(job):
    lines = [s.strip() for s in job['script'].splitlines() if s.strip()]
    mode = job.get('mode','auto')
    turn = 0
    for line in lines:
        tag = re.match(r'^(a|b|n|narrador)\s*:\s*', line, re.I)
        role = tag[1].lower()[0] if tag else ''
        text = line[tag.end():] if tag else line
        if mode == 'narrator' or (mode == 'auto' and (role == 'n' or (not role and len(lines)==1))):
            yield 2, text, job.get('voiceN','M2')
        else:
            speaker = {'a':0,'b':1}.get(role,turn)
            yield speaker, text, job.get('voiceB','M4') if speaker else job.get('voiceA','F1')
            turn = 1-speaker

def frases(text):
    """Separa o texto em frases. Abreviação, reticência no meio e sinal solto não abrem frase nova."""
    out=[]
    for part in re.split(r'(?<=[.!?…])\s+',text.strip()):
        if out and (not re.search(r'\w',part) or part[0].islower() or not re.search(r'\w',out[-1])
            or re.search(r'\b(?:sra?|dra?|profa?|st[oa]?|d)\.$',out[-1],re.I)):out[-1]+=' '+part
        else:out.append(part)
    return [x for x in out if x]

def no_audio(path,text):
    """[(frase, início, fim)] de uma narração pronta, em WAV mono de 16 bits: corta nas pausas perto de onde cada frase deve acabar."""
    with wave.open(str(path)) as w:
        rate=w.getframerate();x=array('h',w.readframes(w.getnframes()))
    step=max(1,rate//50)
    level=[max(max(c),-min(c)) for c in (x[i:i+step] for i in range(0,len(x),step))]
    heard=[k for k,v in enumerate(level) if v>.03*max(level,default=0)]
    parts=frases(text)
    if not heard or not parts:return []
    loud=set(heard);gaps=[];start=None
    for k in range(heard[0],heard[-1]+1):
        if k in loud:
            if start is not None and k-start>=4:gaps.append((start,k))
            start=None
        elif start is None:start=k
    out=[];at=heard[0];last=heard[-1]+1
    for n,part in enumerate(parts):
        rest=sum(map(len,parts[n:]));goal=at+(last-at)*len(part)/rest
        end=begin=goal
        if n==len(parts)-1:end=begin=last
        else:
            near=[g for g in gaps if g[0]>at and abs((g[0]+g[1])/2-goal)<=max(30,.5*(goal-at))]
            if near:end,begin=min(near,key=lambda g:abs((g[0]+g[1])/2-goal)-(g[1]-g[0]))
        out.append((part,at/50,end/50));at=begin
    return out
