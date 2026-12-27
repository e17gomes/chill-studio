"""python -m tests.test_vozes — gera falas de verdade e mede o silêncio entre elas."""
import json, subprocess, tempfile, wave
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]

def silencios(path):
    with wave.open(str(path)) as w:
        rate=w.getframerate();x=np.abs(np.frombuffer(w.readframes(w.getnframes()),'<i2')/32768)
    step=rate//50;loud=[x[i:i+step].max()>.01 for i in range(0,len(x),step)]
    runs=[];n=0
    for v in [*loud,True]:
        if v:runs.append(n/50);n=0
        else:n+=1
    return max(runs),len(x)/rate

def gerar(p,job):
    (p/'roteiro.json').write_text(json.dumps(job),encoding='utf8')
    subprocess.run([ROOT/'motor/voz/Scripts/python.exe',ROOT/'motor/dialogo.py',p],check=True,timeout=300)
    return json.loads((p/'palco.json').read_text(encoding='utf8'))

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)
        def cena(line,seconds=0,voz='F1',tom=1):return dict(who=0,line=line,seconds=seconds,voz=voz,tom=tom)
        base=dict(nicho='animacoes',elenco=[],lugares=[],subs=True)
        s=gerar(p,dict(base,cenas=[cena('Nico, a lua sumiu!',8),cena('Então alguém roubou a noite.',8,'pm_santa'),cena('Quem é você?',6,'F2',1.1)]))
        gap,total=silencios(p/'vozes.wav')
        assert gap<.7 and total<9,(gap,total)
        assert abs(s['frames']/24-total)<.01 and all(l['cues'] for l in s['lines'])
        assert all(a['fim']==b['inicio'] for a,b in zip(s['lines'],s['lines'][1:]))
        # Cena muda continua com a duração escolhida
        s=gerar(p,dict(base,cenas=[cena('Olha!'),cena('',6)]))
        assert abs(s['lines'][1]['fim']-s['lines'][1]['inicio']-6)<.1
        # Animação local, com o job de antes da troca de vozes
        gerar(p,dict(nicho='novelas',script='A: O dinheiro sumiu!\nB: Olha o recibo.',voiceA='pf_dora',voiceB='pm_alex',speed='1.1'))
        gap,total=silencios(p/'vozes.wav')
        assert gap<.7 and total<6,(gap,total)
    print('OK')
