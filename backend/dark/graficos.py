"""Animações explicativas: etapas de um processo e barras de comparação, desenhadas pelo libass no tempo da fala."""
import math, re, textwrap
from backend.criacoes import palco
from backend.dark.roteiro import termos

ESTILO='Style: Graf,Segoe UI,50,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1\n'
AREA={(1080,1920):(80,330,1000,1330),(1920,1080):(160,150,1760,840)} # sobra a faixa da legenda
FUNDO='color=c=0x12161f:s={w}x{h},drawgrid=w=90:h=90:t=2:c=white@0.05'
PAINEL='2F2620' # BGR

def ler(g):
    """Gráfico conferido, ou None quando não dá para desenhar."""
    if not isinstance(g,dict) or g.get('tipo') not in ('etapas','barras'):return None
    texto=lambda v,n:re.sub(r'\s+',' ',v).strip()[:n] if isinstance(v,str) else ''
    itens=[]
    for x in g.get('itens') if isinstance(g.get('itens'),list) else []:
        if not isinstance(x,dict) or not texto(x.get('texto'),40):return None
        v=x.get('valor')
        if g['tipo']=='barras' and (type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<1e15):return None
        itens.append(dict(texto=texto(x['texto'],40),**(dict(valor=v) if g['tipo']=='barras' else {})))
    if not 2<=len(itens)<=5:return None
    return dict(tipo=g['tipo'],titulo=texto(g.get('titulo'),60),unidade=texto(g.get('unidade'),12),itens=itens)

def tempos(g,ditas,a,b):
    """Instante de cada item: quando a fala o cita; sem citação, dividido pela cena."""
    n=len(g['itens']);out=[];de=0
    chaves=[termos(f[0]) for f in ditas]
    for i,x in enumerate(g['itens']):
        quer=termos(x['texto']);t=None
        for k in range(de,len(ditas)):
            if quer&chaves[k]:t=ditas[k][1];de=k+1;break
        if t is None:t=a+.2+max(0,b-a-1.4)*i/n
        # Todos entram em ordem e com tempo de serem lidos.
        out.append(min(max(t,out[-1]+.3 if out else a),max(a,b-.9-.3*(n-1-i))))
    return out

def numero(v,unidade):
    s=f'{v:,.2f}'.rstrip('0').rstrip('.') if v%1 else f'{v:,.0f}'
    s=s.translate(str.maketrans(',.','.,'))
    return unidade+' '+s if unidade.endswith('$') else s+('' if unidade in ('','%') else ' ')+unidade

def desenhar(g,quando,a,b,cor,tela):
    """Eventos ASS do gráfico entre a e b. `cor` é o destaque do canal, em RRGGBB."""
    x1,y1,x2,y2=AREA[tela];largo=tela[0]>tela[1];cor=(cor[4:6]+cor[2:4]+cor[:2]).upper();n=len(g['itens']);out=[]
    limpa=lambda s:re.sub(r'[{}\\]','',s)
    def linha(t,camada,tags,texto):
        if b-t>.01:out.append(f'Dialogue: {camada},{palco.stamp(t)},{palco.stamp(b)},Graf,,0,0,0,,{{{tags}}}{texto}\n')
    def caixa(w,h):return f'{{\\p1}}m 0 0 l {w:.0f} 0 {w:.0f} {h:.0f} 0 {h:.0f}{{\\p0}}'
    def caber(s,w,h,fs):
        """Texto quebrado e a letra que cabe na caixa."""
        while True:
            ls=textwrap.wrap(limpa(s),max(4,int(w/(fs*.56)))) or ['']
            if fs<=26 or len(ls)*fs*1.25<=h and max(map(len,ls))*fs*.56<=w:return '\\N'.join(ls),fs
            fs-=2
    entra='\\fad(150,0)\\fscx80\\fscy80\\t(0,180,\\fscx100\\fscy100)'
    if g['titulo']:
        s,fs=caber(g['titulo'].upper(),x2-x1,140,64)
        linha(a,4,f'\\an8\\pos({(x1+x2)//2},{y1})\\fs{fs}\\c&H{cor}&\\fad(200,0)',s);y1+=170
    if g['tipo']=='barras':
        maior=max(x['valor'] for x in g['itens']) or 1;passo=(y2-y1)/n;h=min(72,passo*.4);rotulo=min(46 if largo else 58,passo*.3)
        valor=max(len(numero(x['valor'],g['unidade'])) for x in g['itens'])*rotulo*.62+30
        for i,(x,t) in enumerate(zip(g['itens'],quando)):
            y=y1+passo*(i+.5);w=max(8,(x2-x1-valor)*x['valor']/maior)
            s,fs=caber(x['texto'],x2-x1,rotulo*1.3,rotulo)
            linha(t,4,f'\\an1\\pos({x1},{y-h*.1:.0f})\\fs{fs:.0f}\\fad(150,0)',s)
            linha(t,3,f'\\an4\\pos({x1},{y+h*.55:.0f})\\c&H{cor if x["valor"]==maior else "B8A898"}&\\fscx0\\t(0,700,.6,\\fscx100)',caixa(w,h))
            linha(min(t+.55,b-.3),4,f'\\an4\\pos({x1+w+18:.0f},{y+h*.55:.0f})\\fs{rotulo:.0f}\\fad(200,0)',limpa(numero(x['valor'],g['unidade'])))
        return ''.join(out)
    vao=56
    w,h=((x2-x1-vao*(n-1))/n,330) if largo else (x2-x1,min(190,(y2-y1-vao*(n-1))/n))
    for i,(x,t) in enumerate(zip(g['itens'],quando)):
        cx,cy=(x1+w/2+i*(w+vao),(y1+y2)/2) if largo else ((x1+x2)/2,y1+h/2+i*(h+vao))
        # A etapa falada fica acesa; quando a próxima entra, ela vira contexto.
        fim=round((quando[i+1]-t)*1000) if i+1<n else None
        apaga=lambda c:f'\\t({fim},{fim+200},\\c&H{c}&)' if fim is not None else ''
        linha(t,3,f'\\an5\\pos({cx:.0f},{cy:.0f})\\c&H{cor}&{entra}{apaga(PAINEL)}',caixa(w,h))
        nx,ny=(cx,cy-h*.32) if largo else (x1+70,cy)
        linha(t,4,f'\\an5\\pos({nx:.0f},{ny:.0f})\\fs{64 if largo else 78}\\c&H101010&{entra}{apaga(cor)}',str(i+1))
        s,fs=caber(x['texto'],w-36 if largo else w-190,h*.6 if largo else h*.85,44 if largo else 56)
        tx,ty=(cx,cy+h*.14) if largo else (x1+140+(w-160)/2,cy)
        linha(t,4,f'\\an5\\pos({tx:.0f},{ty:.0f})\\fs{fs}\\c&H101010&{entra}{apaga("FFFFFF")}',s)
        if i:
            # O traço cresce da etapa anterior até esta.
            if largo:linha(t,2,f'\\an4\\pos({cx-w/2-vao:.0f},{cy:.0f})\\c&H{cor}&\\fscx0\\t(0,200,\\fscx100)',caixa(vao,10))
            else:linha(t,2,f'\\an8\\pos({cx:.0f},{cy-h/2-vao:.0f})\\c&H{cor}&\\fscy0\\t(0,200,\\fscy100)',caixa(10,vao))
    return ''.join(out)
