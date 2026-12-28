"""Trilha composta na hora, uma por vídeo: sem música de terceiros, não há licença nem aviso de direitos."""
import re

RITMOS=dict(escuro=[(0,3,7,14),(8,12,15,19),(5,8,12,19),(7,10,14,17)],tenso=[(0,3,7,10),(1,5,8,12),(0,3,7,12),(-2,2,5,10)],claro=[(0,4,7,14),(9,12,16,19),(5,9,12,16),(7,11,14,19)])
VOLTA=32 # segundos; as notas fecham ciclos inteiros nela, então a repetição não estala

def filtro(clima,duracao,sorte):
    """Grafo do FFmpeg, só com fontes geradas, que termina em [m]."""
    c=clima.lower();tem=lambda p:bool(re.search(p,c))
    escuro=tem('dark|horror|drone|terror|sad|melanch|myster');tenso=tem('tense|suspense|thriller|electronic|action')
    acordes=list(RITMOS['tenso' if tenso else 'escuro' if escuro else 'claro'])
    sorte.shuffle(acordes)
    raiz=sorte.uniform(82,117);hz=lambda n:round(raiz*2**(n/12)*VOLTA)/VOLTA
    passo=VOLTA/len(acordes);lados=[]
    for lado in (-1,1):
        partes=[]
        for k,a in enumerate(acordes):
            notas='+'.join(f'{.5 if i else .8}*sin(2*PI*{hz(n)+lado*(i+1)/VOLTA}*t)+.16*sin(4*PI*{hz(n)}*t+{i})' for i,n in enumerate(a))
            p=f'mod(t-{k*passo}+{VOLTA},{VOLTA})'
            partes.append(f'if(lt({p},{passo+2}),pow(sin(PI*{p}/{passo+2}),2)*({notas}),0)')
        partes.append(f'.7*sin(2*PI*{hz(-12)}*t)*(.7+.3*sin(2*PI*t/{VOLTA/4}))')
        if tem('piano|space|ambient|nature|calm') and not tem('horror'):
            for _ in range(11):
                t0=round(sorte.uniform(0,VOLTA-5)*2)/2;n=sorte.choice(acordes[int(t0/passo)])+12*sorte.choice((1,2))
                partes.append(f'if(between(t,{t0},{t0+4.5}),1.1*exp(-1.7*(t-{t0}))*min(1,(t-{t0})*90)*sin(2*PI*{hz(n)}*(t-{t0})),0)')
        if tenso or tem('cinematic|orchestral'):
            partes.append(f"{1.5 if tenso else .8}*exp(-7*mod(t,{.5 if tenso else 1}))*sin(2*PI*{hz(-12)}*mod(t,{.5 if tenso else 1}))")
        lados.append('.09*('+'+'.join(partes)+')')
    vento=f'anoisesrc=color=brown:r=22050:seed={sorte.randrange(10**6)}:a={.35 if escuro else .1},highpass=120,lowpass=700,tremolo=f=.11:d=.8,aformat=channel_layouts=stereo[v]'
    return (f"aevalsrc=exprs='{lados[0]}|{lados[1]}':s=22050:d={VOLTA},aloop=-1:size={VOLTA*22050},lowpass={1100 if escuro else 2400}[n];{vento};"
        "aevalsrc=exprs='(random(0)-.5)*exp(-2.2*t)|(random(1)-.5)*exp(-2.2*t)':s=22050:d=3[eco];"
        f"[n][v]amix=inputs=2:duration=longest:normalize=0,atrim=0:{duracao+1:.2f},asplit[seco][manda];[manda][eco]afir=dry=0:wet=1:irnorm=2[longe];[seco][longe]amix=inputs=2:weights='.6 1':duration=first:normalize=0,"
        f'aresample=48000,loudnorm=I=-25:TP=-4,aresample=48000,afade=t=in:d=1.2,afade=t=out:st={max(0,duracao-.5):.2f}:d=0.5[m]')

def efeitos(tempos):
    """Sopro que cresce e golpe grave em cada instante; termina em [e]. Sintetizado, como a trilha."""
    n=len(tempos)
    som="aevalsrc=exprs='if(lt(t,.5),(random(0)-.5)*.5*pow(t/.5,3),.75*exp(-4.5*(t-.5))*sin(2*PI*(46*(t-.5)+5*(1-exp(-12*(t-.5)))))+.12*(random(1)-.5)*exp(-22*(t-.5)))':s=48000:d=2,aformat=channel_layouts=stereo"
    return (som+f',asplit={n}'+''.join(f'[g{i}]' for i in range(n))+';'+';'.join(f'[g{i}]adelay={round(max(0,t-.5)*1000)}:all=1[h{i}]' for i,t in enumerate(tempos))+';'
        +''.join(f'[h{i}]' for i in range(n))+f'amix=inputs={n}:duration=longest:normalize=0[e]')
