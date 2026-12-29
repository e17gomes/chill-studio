"""Narração, legenda palavra a palavra, movimento e trilha: do roteiro ao MP4, em pé ou deitado."""
import json, math, random, re, subprocess, sys, textwrap, time, traceback, uuid, wave
from array import array
from concurrent.futures import ThreadPoolExecutor
from backend.criacoes import palco
from backend.criacoes.ia import Recusa as RecusaFal
from backend.cortes.editor_legendas import RUNNER
from backend.dark import custos, gemini, graficos, material, trilha
from motor.roles import no_audio

W,H,FPS=1080,1920,30
TELAS=dict(vertical=(W,H),horizontal=(H,W))
ESPERA='Aguardando revisão'
RATE=44100
# Mesma cor em todas as fotos: arquivos de épocas e câmeras diferentes viram um vídeo só. Vai na foto parada: por quadro custa dez vezes mais.
CORES=dict(frio='eq=contrast=1.1:brightness=-.04:saturation=.5,colorbalance=rs=-.07:gs=.01:bs=.1:rh=.05:bh=-.04',
    quente='eq=contrast=1.06:saturation=.7,colorbalance=rs=.05:bs=-.05:rm=.06:bm=-.07',vivo='eq=contrast=1.08:saturation=1.12',
    sombrio='eq=contrast=1.16:brightness=-.09:saturation=.25,colorbalance=rs=.05:bs=.02',suave='eq=contrast=1.02:brightness=-.02:saturation=.72,colorbalance=bs=.05:rh=.03')
GRAO=dict(frio=6,quente=5,vivo=0,sombrio=10,suave=0)
RESPIRO=.30 # silêncio máximo entre frases: narrador lento perde quem está assistindo
VOZES={'antonio':('pt-BR-AntonioNeural','Antônio · online'),'francisca':('pt-BR-FranciscaNeural','Francisca · online'),'local':('M3','Voz do Studio · neste PC')}

def rodar(p,args,entrada=None,espera=900):
    return subprocess.run(['ffmpeg','-nostdin','-y','-v','error',*map(str,args)] if entrada is None else ['ffmpeg','-y','-v','error',*map(str,args)],cwd=p,
        **(dict(stdin=subprocess.DEVNULL) if entrada is None else dict(input=entrada)),capture_output=True,check=True,timeout=espera,
        creationflags=0x08000000|0x4000) # sem janela e com prioridade abaixo do normal: o PC continua usável

def palavras(fichas,marcos):
    """[(palavra, início, fim)] a partir de trechos com tempo, sejam palavras ou frases inteiras. Conta letras, então aceita divisões diferentes."""
    letras=lambda s:max(1,len(re.sub(r'\W','',s)))
    total=sum(map(letras,fichas));dito=sum(letras(t) for t,_,_ in marcos)
    pontos,n=[],0
    for t,a,b in marcos:
        k=letras(t);pontos.append((n*total/dito,(n+k)*total/dito,a,b));n+=k
    def tempo(x,fim):
        for a,b,ta,tb in pontos:
            if x<b-1e-6 or fim and x<=b+1e-6:return ta+(tb-ta)*max(0,min(1,(x-a)/(b-a)))
        return pontos[-1][3]
    out,n=[],0
    for f in fichas:
        k=letras(f);out.append((f,tempo(n,False),tempo(n+k,True)));n+=k
    return out

def apertar(som,rate):
    """Encurta os silêncios longos. Devolve o som e a função que leva o tempo antigo ao novo."""
    passo=rate//50
    nivel=[max(max(c),-min(c)) for c in (som[i:i+passo] for i in range(0,len(som),passo))]
    piso=.025*max(nivel,default=0)
    fica,cortes,mudo=array('h'),[],0 # cortes: (instante antigo, segundos tirados)
    for i,v in enumerate([*nivel,None]):
        if v is not None and v<=piso:mudo+=1;continue
        inicio=i-mudo;limite=round((.06 if inicio==0 else .5 if v is None else RESPIRO)*50)
        if mudo>limite:
            # Tira do meio: o fim da palavra anterior e o ataque da próxima ficam inteiros.
            a=inicio+(0 if inicio==0 else math.ceil(limite/2));b=a+mudo-limite
            cortes.append((a/50,(b-a)/50))
        mudo=0
    at=0
    for a,d in cortes:
        i=round(a*50)*passo;fica.extend(som[at:i]);at=i+round(d*50)*passo
    fica.extend(som[at:])
    return fica,lambda t:t-sum(min(d,max(0,t-a)) for a,d in cortes)

def ler_wav(path):
    with wave.open(str(path)) as w:return array('h',w.readframes(w.getnframes()))

def gravar(path,som):
    with wave.open(str(path),'wb') as w:
        w.setparams((1,2,RATE,0,'NONE',''));w.writeframes(som.tobytes())

def falar(p,base,rec,cenas):
    """bruta.wav e os marcos do Gemini. Um capítulo por vez: narração longa numa chamada só perde o tom e o alinhamento."""
    grupos=[]
    for c in cenas:
        k=c.get('capitulo',grupos[-1][0] if grupos else 0)
        if not grupos or grupos[-1][0]!=k:grupos.append((k,[]))
        grupos[-1][1].append(c['fala'])
    som,marcos=array('h'),[]
    for _,falas in grupos:
        texto=' '.join(falas);segundos=len(texto.split())/2.45
        with custos.pagar(p,gemini.VOZ,'narração',segundos*gemini.voz_por_segundo(),round(segundos),'segundos') as x:
            data=gemini.narrar(gemini.chave(base),texto,rec['voz'],rec['narracao'])
            rodar(p,['-i','pipe:0','-ac',1,'-ar',RATE,'-c:a','pcm_s16le','trecho.wav'],data)
            trecho=ler_wav(p/'trecho.wav');x.custo=len(trecho)/RATE*gemini.voz_por_segundo()
        marcos+=[(t,a+len(som)/RATE,b+len(som)/RATE) for t,a,b in no_audio(p/'trecho.wav',texto)]
        som.extend(trecho)
    (p/'trecho.wav').unlink();gravar(p/'bruta.wav',som)
    return marcos

def narrar(p,base,rec,cenas,voz):
    """voz.wav e as palavras com tempo, na ordem do roteiro."""
    falas=[c['fala'] for c in cenas];inteiro=' '.join(falas);fichas=inteiro.split()
    converter=lambda data:rodar(p,['-i','pipe:0','-ac',1,'-ar',RATE,'-c:a','pcm_s16le','bruta.wav'],data)
    if voz=='local':
        # O mesmo motor de vozes dos episódios, sem elenco nem palco.
        pasta=p/'voz';pasta.mkdir(exist_ok=True)
        (pasta/'roteiro.json').write_text(json.dumps(dict(cenas=[dict(who=-1,line=f,voz=VOZES[voz][0],tom=1,seconds=0) for f in falas],elenco=[],lugares=[],subs=True,speed=1.05),ensure_ascii=False),encoding='utf8')
        subprocess.run([str(palco.base/'voz/Scripts/python.exe'),str(palco.base/'dialogo.py'),str(pasta)],stdin=subprocess.DEVNULL,capture_output=True,check=True,timeout=7200,creationflags=0x08000000|0x4000) # 12 minutos de fala passam de 15 no processador
        converter((pasta/'vozes.wav').read_bytes())
        marcos=[(f['texto'],f['start'],f['end']) for l in json.loads((pasta/'palco.json').read_text(encoding='utf8'))['lines'] for f in l['frases']]
    elif voz=='gemini':marcos=falar(p,base,rec,cenas)
    else:
        import edge_tts
        for tentativa in range(3):
            audio,marcos=b'',[]
            try:
                for c in edge_tts.Communicate(inteiro,VOZES[voz][0],rate='+12%',boundary='WordBoundary').stream_sync():
                    if c['type']=='audio':audio+=c['data']
                    else:marcos.append((c['text'],c['offset']/1e7,(c['offset']+c['duration'])/1e7))
                break
            except Exception as e:
                if tentativa==2:raise gemini.Recusa('A voz online não respondeu. Tente de novo ou use outra voz.') from e
        converter(audio)
    if not marcos:raise gemini.Recusa('A narração veio vazia. Tente outra voz.')
    som,novo=apertar(ler_wav(p/'bruta.wav'),RATE)
    gravar(p/'voz.wav',som)
    if voz!='gemini':
        with custos.pagar(p,VOZES[voz][1],'narração',0,round(len(som)/RATE),'segundos'):pass
    return [(f,novo(a),novo(b)) for f,a,b in palavras(fichas,marcos)],len(som)/RATE

def blocos(ditas,quantas=3,letras=16):
    """Grupos curtos para ler de relance; pontuação sempre fecha o grupo."""
    out=[[]]
    for f in ditas:
        g=out[-1]
        if g and (len(g)==quantas or len(' '.join(x[0] for x in g))+len(f[0])>letras or re.search(r'[.!?…:;,]["”’)]*$',g[-1][0])):out.append(g:=[])
        g.append(f)
    return out

def quebra(s):
    """Letreiro em linhas parecidas, de preferência uma frase por linha."""
    s=re.sub(r'[{}\\\\]','',s).upper();frases=re.split(r'(?<=[.!?…]) ',s)
    if 1<len(frases)<4 and max(map(len,frases))<=18:return '\\N'.join(frases)
    linhas=len(textwrap.wrap(s,18))
    return '\\N'.join(next(x for w in range(6,19) if len(x:=textwrap.wrap(s,w,break_long_words=w==18))<=linhas))

def legenda(ditas,fim,rec,creditos,altura,tarjas=(),tela=(W,H),extra=''):
    """`altura`: linha da fala, ou função do instante. `extra`: eventos prontos, como os gráficos."""
    largo=tela[0]>tela[1];linha_em=altura if callable(altura) else lambda t:altura
    bgr=lambda c:f'&H{c[4:6]}{c[2:4]}{c[:2]}&'.upper()
    limpa=lambda s:re.sub(r'[{}\\]','',s)
    ass=f"""[Script Info]
ScriptType: v4.00+
PlayResX: {tela[0]}
PlayResY: {tela[1]}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Fala,{rec['fonte']},{62 if largo else 100},&H00FFFFFF,&H00FFFFFF,&H00101010,&H90000000,-1,0,0,0,100,100,0,0,1,{5 if largo else 7},3,5,60,60,0,1
Style: Tarja,{rec['fonte']},84,&H00101010,&H00101010,{bgr(rec['cor'])[:-1].replace('&H','&H00')},&H00000000,-1,0,0,0,100,100,0,0,3,18,0,5,90,90,0,1
Style: Foto,Segoe UI,27,&H40FFFFFF,&H00FFFFFF,&H80000000,&H80000000,0,0,0,0,100,100,0,0,1,2,0,7,48,48,{48 if largo else 96},1
{graficos.ESTILO}
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    grupos=[] if not ditas else blocos(ditas,7,38) if largo else blocos(ditas);cheio=36 if largo else 14
    for n,g in enumerate(grupos):
        some=min(grupos[n+1][0][1] if n+1<len(grupos) else fim,g[-1][2]+.5)
        texto_g=' '.join(x[0] for x in g)
        # Palavra comprida encolhe em vez de sair da tela.
        cabe=min(100,round(100*cheio/max(cheio,len(texto_g))))
        for i,(f,a,b) in enumerate(g):
            ate=g[i+1][1] if i+1<len(g) else some
            if ate-a<.01:continue
            linha=' '.join(f"{{\\c{bgr(rec['cor'])}}}{limpa(x[0])}{{\\c&HFFFFFF&}}" if k==i else limpa(x[0]) for k,x in enumerate(g))
            pulo=f'\\fscx{cabe*.86:.0f}\\fscy{cabe*.86:.0f}\\t(0,90,\\fscx{cabe}\\fscy{cabe})' if i==0 else f'\\fscx{cabe}\\fscy{cabe}'
            ass+=f'Dialogue: 1,{palco.stamp(a)},{palco.stamp(ate)},Fala,,0,0,0,,{{\\pos({tela[0]//2},{linha_em(g[0][1])}){pulo}}}{linha}\n'
    for a,b,s in tarjas:
        # Entra com um pulo curto: chama o olho de quem está sem som.
        ass+=f"Dialogue: 2,{palco.stamp(a)},{palco.stamp(b)},Tarja,,0,0,0,,{{\\pos({tela[0]//2},{190 if largo else 470})\\fscx70\\fscy70\\t(0,110,\\fscx104\\fscy104)\\t(110,180,\\fscx100\\fscy100)\\fad(0,120)}}{quebra(s)}\n"
    for a,b,c in creditos:
        ass+=f"Dialogue: 0,{palco.stamp(a)},{palco.stamp(b)},Foto,,0,0,0,,Foto: {limpa(c['autor'])} · {c['licenca'].strip()}\n"
    return ass+extra

def planos(cenas,ditas,fim,rec,sorte):
    """[(cena, quadro inicial, quadros)]. Os cortes caem no começo de uma palavra, e nenhum plano fica parado demais."""
    inicio,n=[],0
    for c in cenas:
        inicio.append(ditas[n][1] if n else 0);n+=len(c['fala'].split())
    out=[]
    for i,a in enumerate(inicio):
        b=inicio[i+1] if i+1<len(inicio) else fim
        # Nos primeiros segundos a imagem troca quase duas vezes mais rápido: é onde se decide ficar.
        partes=max(1,round((b-a)/(rec['corte']*sorte.uniform(.85,1.15)*(.55 if a<4 else 1)))) if not cenas[i].get('grafico') else 1
        marcas=[a]
        for k in range(1,partes):
            alvo=a+(b-a)*k/partes
            t=min((x[1] for x in ditas if a+.9<x[1]<b-.9),key=lambda x:abs(x-alvo),default=None)
            if t is not None and t>marcas[-1]+.8:marcas.append(t)
        out+=[(i,round(t*FPS)) for t in marcas]
    total=round(fim*FPS)
    return [(i,q,(out[k+1][1] if k+1<len(out) else total)-q) for k,(i,q) in enumerate(out)]

def movimento(tipo,n,tela=(W,H)):
    """Zoom e deslize do ffmpeg para n quadros. O segundo plano da mesma imagem usa outro recorte."""
    k=f'on/{max(1,n-1)}'
    z,x,y={'entra':(f'1+.16*{k}','.5','.45'),'sai':(f'1.18-.16*{k}','.5','.45'),
        'sobe':('1.16','.5',f'1-{k}'),'desce':('1.16','.5',k),'direita':('1.18',k,'.45'),'esquerda':('1.18',f'1-{k}','.45'),
        'golpe':(f'1.05+.3*(1-exp(-on/4))+.05*{k}','.5','.42'),'detalhe':(f'1.55+.12*{k}','.5','.38'),'detalhe2':(f'1.7-.14*{k}','.62','.45')}[tipo]
    return f"zoompan=z='{z}':x='(iw-iw/zoom)*({x})':y='(ih-ih/zoom)*({y})':d={n}:s={tela[0]}x{tela[1]}:fps={FPS}"

def tarjas(ped,ditas,inicio,fim):
    """[(início, fim, texto)] dos letreiros: a chamada do gancho e o fechamento. A continuação só aparece no fim: antes, ela avisa que a história não acaba ali."""
    rot=ped['roteiro'];n=len(rot['cenas']);parte,total=ped.get('parte') or 1,ped.get('total') or 1
    ate=min(max(2.6,min(4,inicio.get(1,3))),fim);out=[]
    if rot.get('chamada'):out.append((0,ate,rot['chamada']))
    if rot.get('cta') and (texto:=f'Parte {parte+1} no perfil' if parte<total else 'Qual a sua opinião?' if '?' in rot['cta'] else 'Siga o canal' if re.search(r'\bsig\w+',rot['cta'],re.I) else ''):out.append((inicio[n],fim,texto))
    return out

def descricao(rot,creditos,fontes,ficcao):
    """Texto da publicação: créditos sempre completos, porque a licença exige."""
    partes=[rot['descricao'] or rot['titulo']]
    if ficcao and 'conto' not in partes[0].lower() and 'ficção' not in partes[0].lower():partes[0]+=' (Conto de ficção.)'
    if rot['hashtags']:partes.append(' '.join(rot['hashtags']))
    if fontes:partes.append('Fontes: '+' '.join(u for _,u in fontes))
    fotos=list(dict.fromkeys(f"{c['titulo']}, {c['autor']} ({c['licenca'].strip()})" for c in creditos if c['exige']))
    if fotos:partes.append('Fotos: '+'; '.join(fotos))
    return '\n\n'.join(partes)

def carregar(p):
    ped=json.loads((p/'dark.json').read_text(encoding='utf8'));f=p/'montagem.json'
    return ped,json.loads(f.read_text(encoding='utf8')) if f.exists() else None

def salvar(p,nome,x):
    tmp=p/(nome+'.novo');tmp.write_text(json.dumps(x,ensure_ascii=False,indent=1),encoding='utf8');tmp.replace(p/nome)

def falas(rot):return [*rot['cenas'],*([dict(fala=rot['cta'],cta=True)] if rot.get('cta') else [])]

def inicios(cenas,ditas):
    out,n={},0
    for i,c in enumerate(cenas):out[i]=ditas[n][1];n+=len(c['fala'].split())
    return out

def trechos_capitulos(rot,inicio,fim):
    """[{titulo, inicio, fim}] com os tempos reais da narração. O fechamento fica no último."""
    out=[]
    for i,c in enumerate(rot['cenas']):
        if rot.get('capitulos') and c['capitulo']==len(out):out.append(dict(titulo=rot['capitulos'][c['capitulo']],inicio=inicio[i] if i else 0,fim=fim))
        if len(out)>1 and out[-2]['fim']==fim:out[-2]['fim']=out[-1]['inicio']
    return out

def relogio(t):return f'{int(t)//60}:{int(t)%60:02}'

def rostos(p,nomes):
    """{arquivo: caixas}, ou vazio quando não há detector neste PC."""
    try:
        done=subprocess.run([sys.executable,str(RUNNER),'rostos',*(str(p/'cenas'/n) for n in nomes)],stdin=subprocess.DEVNULL,capture_output=True,check=True,timeout=900,creationflags=0x08000000|0x4000)
        x=[json.loads(l) for l in done.stdout.decode().strip().splitlines()[-len(nomes):]]
        return dict(zip(nomes,x)) if len(x)==len(nomes) else {}
    except (OSError,subprocess.SubprocessError,ValueError):return {}

def enquadrar(data,w,h,caixas):
    """Onde cortar o quadro deitado para a tela em pé: {modo, foco}. Foco vai de 0, à esquerda, a 1. Assunto espalhado fica inteiro."""
    janela=h*9/16
    if caixas:
        a,b=min(x[0] for x in caixas),max(x[0]+x[2] for x in caixas)
        return dict(modo='recorte' if b-a<=janela*.95 else 'inteiro',foco=round(max(0,min(1,((a+b)/2-janela/2)/(w-janela))),3))
    n,m=96,54;px=material.ff(['ffmpeg','-vf',f'scale={n}:{m},format=gray','-frames:v',1,'-f','rawvideo','-'],data)
    # Detalhe por coluna: o assunto tem contorno, o fundo desfocado não.
    col=[sum(abs(px[y*n+x]-px[y*n+x-1])+(abs(px[y*n+x]-px[(y-1)*n+x]) if y else 0) for y in range(m)) for x in range(1,n)]
    k=round(n*janela/w);somas=[sum(col[x:x+k]) for x in range(len(col)-k+1)];melhor=max(somas);x=y=somas.index(melhor)
    # Várias posições pegam o assunto inteiro: a do meio o deixa centralizado.
    while y+1<len(somas) and somas[y+1]>=.97*melhor:y+=1
    x=(x+y)//2
    return dict(modo='recorte' if melhor>.42*(sum(col) or 1) else 'inteiro',foco=round(x/(len(somas)-1),3))

def guardar_imagem(p,rec,tela,nome,data):
    """Quadro da cena e a miniatura da tela de cenas."""
    material.quadro(data,p/'cenas'/nome,tela[0]*3//2//2*2,tela[1]*3//2//2*2,CORES[rec['tratamento']])
    rodar(p,['-i','cenas/'+nome,'-vf','scale=480:-2' if tela[0]>tela[1] else 'scale=270:-2','-q:v',4,'cenas/mini_'+nome])

def guardar_grafico(p,rec,tela,nome,g):
    """Fundo da animação e a miniatura com o desenho completo."""
    rodar(p,['-f','lavfi','-i',graficos.FUNDO.format(w=tela[0]*3//2,h=tela[1]*3//2),'-frames:v',1,'-q:v',2,'cenas/'+nome])
    foto_grafico(p,rec,tela,g,'cenas/mini_'+nome)

def foto_grafico(p,rec,tela,g,out):
    """O gráfico pronto, como no fim da cena."""
    nome=f'g{uuid.uuid4().hex[:8]}.ass'
    try:
        (p/nome).write_text(legenda([],9,rec,[],0,(),tela,graficos.desenhar(g,[.1*i for i in range(len(g['itens']))],0,9,rec['cor'],tela)),encoding='utf8')
        rodar(p,['-f','lavfi','-i',graficos.FUNDO.format(w=tela[0],h=tela[1])+',setpts=PTS+8/TB','-vf',f'ass={nome},scale=480:-2' if tela[0]>tela[1] else f'ass={nome},scale=270:-2','-frames:v',1,'-q:v',3,out])
    finally:(p/nome).unlink(missing_ok=True)

def pagina(credito):return credito and credito.get('id')

def preparar(p,base,ped,state):
    """Narração e imagens, guardadas em montagem.json e cenas/: refazer uma cena não toca nas outras."""
    rec,rot,tela=ped['receita'],ped['roteiro'],TELAS[ped.get('tela','vertical')];cenas=falas(rot);sorte=random.Random(p.name);avisos=[]
    state('Gravando narração')
    ditas,fim=narrar(p,base,rec,cenas,ped['voz'])
    # Documentário respira mais entre as trocas de imagem.
    cortes=planos(cenas,ditas,fim,dict(rec,corte=rec['corte']*1.6) if rot.get('capitulos') else rec,sorte)
    acervo=material.Acervo(ped.get('fontes') or [],[c['busca'] for c in rot['cenas'] if not c.get('grafico')] if ped['imagens']!='ia' else []);imagens=[]
    (p/'cenas').mkdir(exist_ok=True)
    for i,c in enumerate(cenas):
        state(f'Buscando imagens {i+1} de {len(cenas)}');imagens.append([])
        if c.get('cta'):continue # fecha sobre as imagens do final, sem gastar outra
        if c.get('grafico'):
            guardar_grafico(p,rec,tela,f'c{i}_0.jpg',c['grafico']);imagens[i]=[dict(arquivo=f'c{i}_0.jpg',credito=None,gerada=False,enquadro=dict(modo='recorte',foco=.5))]
            continue
        for k,x in enumerate(material.achar(base,rec,c,ped['imagens'],acervo,sorte.randrange(2**31),max(1,sum(j==i for j,_,_ in cortes)),visual=ped.get('visual'),largo=tela[0]>tela[1],p=p)):
            try:guardar_imagem(p,rec,tela,f'c{i}_{k}.jpg',x[0])
            except subprocess.CalledProcessError:continue # arquivo defeituoso não derruba o vídeo
            imagens[i].append(dict(arquivo=f'c{i}_{k}.jpg',credito=x[1],gerada=x[2]))
    faltou=[i for i,x in enumerate(imagens) if not x and not cenas[i].get('cta')]
    if len(cenas)-len(faltou)<max(2,len(cenas)/3) or not any(x and not cenas[i].get('grafico') for i,x in enumerate(imagens)):raise gemini.Recusa('Faltou imagem para a maioria das cenas. Mude o que buscar em cada cena, aumente o limite de gasto ou use outra fonte de imagens.')
    if faltou:avisos.append('Sem imagem própria, repetindo a de outra: cena '+', '.join(str(i+1) for i in faltou)+'.')
    m=dict(ditas=ditas,fim=fim,cortes=cortes,imagens=imagens,avisos=avisos)
    if tela[0]>tela[1]:
        state('Buscando imagens · enquadramento dos cortes');medir(p,m,tela)
    salvar(p,'montagem.json',m)
    return m

def medir(p,m,tela):
    """Enquadramento 9:16 das imagens que ainda não têm um."""
    falta=[x for lista in m['imagens'] for x in lista if not x.get('enquadro')]
    if not falta:return
    achados=rostos(p,[x['arquivo'] for x in falta])
    for x in falta:x['enquadro']=enquadrar((p/'cenas'/x['arquivo']).read_bytes(),tela[0]*3//2,tela[1]*3//2,achados.get(x['arquivo']))

def filmar(p,m,cenas,rec):
    """[(imagem, movimento, quadro inicial, quadros)] de cada plano, sempre igual para o mesmo projeto."""
    sorte=random.Random(p.name+'filme')
    # Cena sem imagem usa a mais próxima, que costuma ser do mesmo assunto. Gráfico não serve de reserva.
    cheias=[(i,x) for i,x in enumerate(m['imagens']) if x and not cenas[i].get('grafico')]
    imagens=[x or min(cheias,key=lambda y:abs(y[0]-i))[1][::-1] for i,x in enumerate(m['imagens'])]
    virada=set(viradas(cenas));vistas,ultimo,plano,out={},'',{},[]
    for i,q,n in m['cortes']:
        plano[i]=plano.get(i,-1)+1
        x=imagens[i][plano[i]%len(imagens[i])];vez=vistas.get(x['arquivo'],0);vistas[x['arquivo']]=vez+1
        opcoes=['entra','sai','sobe','desce','direita','esquerda'] if vez==0 else ['detalhe','detalhe2']
        ultimo='entra' if cenas[i].get('grafico') else 'golpe' if i in virada and plano[i]==0 else sorte.choice([o for o in opcoes if o!=ultimo])
        out.append((x,ultimo,q,n))
    return out

def viradas(cenas):
    """Cenas com impacto: até quatro num vídeo curto e uma por capítulo no documentário."""
    v=[i for i,c in enumerate(cenas) if i and c.get('virada')]
    if not any('capitulo' in c for c in cenas):return v[:4]
    return [i for k,i in enumerate(v) if not k or cenas[i].get('capitulo')!=cenas[v[k-1]].get('capitulo')]

def eventos_graficos(cenas,ditas,inicio,fim,rec,tela,a=0,b=None):
    """Desenhos entre a e b, com o tempo contado a partir de a, e os intervalos em que aparecem."""
    b=fim if b is None else b;out,faixas='',[];n=0
    for i,c in enumerate(cenas):
        k=len(c['fala'].split());de,ate=inicio[i] if i else 0,inicio.get(i+1,fim)
        if c.get('grafico') and ate>a and de<b:
            x,y=max(0,de-a),min(b,ate)-a
            out+=graficos.desenhar(c['grafico'],[max(x,t-a) for t in graficos.tempos(c['grafico'],ditas[n:n+k],de,ate)],x,y,rec['cor'],tela);faixas.append((x,y))
        n+=k
    return out,faixas

def altura(tela,faixas,normal):
    """Linha da fala: desce enquanto há gráfico, para não cobrir o desenho."""
    if tela[0]>tela[1]:return 960
    return lambda t:1470 if any(a-.01<=t<b for a,b in faixas) else normal

def renderizar(p,filmes,rec,tela,ass,entradas,som,dur,out,state):
    """Planos [(imagem, movimento, quadros)] mais legenda e som viram `out`."""
    # Vídeo curto precisa caber nos 100 MB do envio.
    teto=min(9000,int(736000/dur)-160) if dur<=180 else 9000
    try:
        cmd=[['-i',nome,'-vf',f"{movimento(tipo,n,tela)},noise=alls={GRAO[rec['tratamento']]}:allf=t,vignette=PI/5{',fade=t=in:s=0:n=5:color=white' if tipo=='golpe' else ''},format=yuv420p",'-frames:v',n,'-an','-c:v','libx264','-preset','ultrafast','-crf',15,'-threads',1,f'part{k}.mp4'] for k,(nome,tipo,n) in enumerate(filmes)]
        with ThreadPoolExecutor(3) as grupo: # o zoom do FFmpeg usa um núcleo só
            for k,_ in enumerate(grupo.map(lambda f:rodar(p,f),cmd)):state(k+1,len(cmd))
        (p/'lista.txt').write_text('\n'.join(f'file part{k}.mp4' for k in range(len(cmd))))
        (p/'legenda.ass').write_text(ass,encoding='utf8')
        state(None,None)
        rodar(p,['-f','concat','-safe',1,'-i','lista.txt',*entradas,'-filter_complex','[0:v]ass=legenda.ass[f];'+som,'-map','[f]','-map','[a]','-t',f'{dur:.3f}','-c:v','libx264','-preset','veryfast','-crf',20,'-maxrate',f'{teto}k','-bufsize',f'{2*teto}k','-threads',3,
            '-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-ac',2,'-movflags','+faststart','final.mp4'],espera=7200)
        out.parent.mkdir(parents=True,exist_ok=True)
        for vez in range(25):
            try:(p/'final.mp4').replace(out);break
            except PermissionError:
                # No Windows, o player aberto segura o arquivo antigo.
                if vez==24:raise ValueError('O vídeo anterior está aberto. Feche a reprodução e monte de novo.')
                time.sleep(.2)
    finally:
        for f in (*p.glob('part*.mp4'),p/'final.mp4'):f.unlink(missing_ok=True)

def montar(p,base,anotar,state):
    """Do que está guardado ao video.mp4. Não chama serviço pago."""
    ped,m=carregar(p);rec,rot,tela=ped['receita'],ped['roteiro'],TELAS[ped.get('tela','vertical')]
    cenas,ditas,fim=falas(rot),m['ditas'],m['fim'];sorte=random.Random(p.name+'som');inicio=inicios(cenas,ditas)
    filme=filmar(p,m,cenas,rec);golpes=[inicio[i] for i in viradas(cenas)];caps=trechos_capitulos(rot,inicio,fim)
    notas=[(q/FPS,(q+n)/FPS,x['credito']) for x,_,q,n in filme if x['credito'] and x['credito']['exige']]
    creditos=list({x['arquivo']:x['credito'] for x,_,_,_ in filme if x['credito']}.values());geradas=sum(x['gerada'] for lista in m['imagens'] for x in lista)
    desenho,faixas=eventos_graficos(cenas,ditas,inicio,fim,rec,tela)
    letreiros=[*tarjas(ped,ditas,inicio,fim),*((c['inicio'],min(c['inicio']+2.6,c['fim']),c['titulo']) for c in caps[1:] if not any(a<c['inicio']+2.6 and b>c['inicio'] for a,b in faixas))]
    ass=legenda(ditas,fim,rec,notas,altura(tela,faixas,sorte.choice((1180,1240,1300))),letreiros,tela,desenho)
    mixa=lambda n:f'amix=inputs={n}:duration=first:normalize=0,loudnorm=I=-15:TP=-1.5,aresample=48000[a]'
    efeito=trilha.efeitos(golpes)+';' if golpes else ''
    som=efeito+('[1:a]aresample=48000,aformat=channel_layouts=stereo[z];[z][e]'+mixa(2) if golpes else '[1:a]loudnorm=I=-15:TP=-1.5,aresample=48000[a]')
    if ped['trilha']:
        # A trilha abaixa sozinha quando o narrador fala.
        som=(efeito+trilha.filtro(rec['trilha'],fim,sorte)+';[1:a]aresample=48000,asplit[z][s];'
             '[m][s]sidechaincompress=threshold=.03:ratio=3:attack=80:release=500[b];[z][b]'+('[e]'+mixa(3) if golpes else mixa(2)))
    renderizar(p,[('cenas/'+x['arquivo'],tipo,n) for x,tipo,_,n in filme],rec,tela,ass,['-i','voz.wav'],som,fim,p/'saida/clips/video.mp4',
        lambda k,n:state(f'Montando plano {k} de {n}' if k else 'Adicionando legendas'))
    texto=descricao(rot,creditos,ped.get('fontes') or [],not rec['fatos'])
    if len(caps)>2:texto+='\n\nCapítulos:\n'+'\n'.join(f"{relogio(c['inicio'])} {c['titulo']}" for c in caps)
    publicar_texto(p,'video.mp4',rot['titulo'],texto)
    salvar(p,'capitulos.json',caps)
    salvar(p,'creditos.json',dict(imagens=creditos,geradas=geradas))
    if not m.get('anotado'):anotar(ped)
    m.update(anotado=True,sujo=False);salvar(p,'montagem.json',m)
    avisos=[*m['avisos'],*(['Confira antes de publicar: '+' '.join(rot['conferir'])] if rot['conferir'] else [])]
    (p/'log').write_text(re.sub(r'\s+',' ',' '.join(avisos))[:1900] or f"{len(filme)} planos, {geradas} imagens geradas e {len(creditos)} do acervo aberto.",encoding='utf8')

def publicar_texto(p,nome,titulo,texto):
    f=p/'publicacoes.json';x=json.loads(f.read_text(encoding='utf8')) if f.exists() else {}
    salvar(p,'publicacoes.json',{**x,nome:dict(titulo=titulo,texto=texto)})

def falhar(p,e):
    """Guarda o motivo técnico em motor.log e o que a pessoa entende em log."""
    simples=isinstance(e,(gemini.Recusa,RecusaFal,ValueError))
    (p/'motor.log').write_text(traceback.format_exc()+('' if simples else (getattr(e,'stderr',b'') or b'').decode('utf8','replace')[-3000:]),encoding='utf8')
    (p/'log').write_text(str(e)[:400] if simples else 'Falha na montagem do vídeo. Tente gerar de novo.',encoding='utf8')

def produzir(p,base,escrever,anotar):
    """Trabalho da fila. `escrever` cria o roteiro que faltar, na produção em lote; `anotar` guarda no histórico do canal."""
    p=p.resolve()
    def state(s):(p/'estado').write_text(s,encoding='utf8')
    try:
        ped,_=carregar(p)
        if not ped.get('roteiro'):
            state('Escrevendo roteiro');ped.update(escrever(ped,p));salvar(p,'dark.json',ped)
        (p/'nome').write_text(ped['roteiro']['titulo'],encoding='utf8')
        preparar(p,base,ped,state)
        if ped.get('revisar'):
            (p/'log').write_text('Confira as cenas antes de montar.',encoding='utf8');state(ESPERA)
            return
        montar(p,base,anotar,state);(p/'motor.log').unlink(missing_ok=True);state('Pronto')
    except Exception as e:falhar(p,e);state('Erro')
    finally:(p/'bruta.wav').unlink(missing_ok=True)

def tarefa(p,volta,fazer):
    """Trabalho num projeto que já existe: se falhar, ele volta ao estado `volta` com o motivo escrito."""
    p=p.resolve()
    def state(s):(p/'estado').write_text(s,encoding='utf8')
    try:(p/'log').write_text('',encoding='utf8');fim=fazer(p,state) or volta
    except Exception as e:falhar(p,e);fim=volta
    state(fim)

def refazer(p,base,i,modo,state):
    """Imagem nova para uma cena só. A antiga só sai depois que a nova está guardada."""
    state(f'Refazendo cena {i+1}')
    ped,m=carregar(p);rec,tela=ped['receita'],TELAS[ped.get('tela','vertical')];c=ped['roteiro']['cenas'][i];antigas=m['imagens'][i];sorte=random.Random()
    if c.get('grafico'):novas=[('grafico',None,False)]
    elif modo=='ia':novas=[(material.gerar(base,rec,c,sorte.randrange(2**31),ped.get('visual'),tela[0]>tela[1],p),None,True)]
    else:
        acervo=material.Acervo([],[c['busca']]);acervo.usadas={pagina(x['credito']) for lista in m['imagens'] for x in lista if x['credito']}
        novas=material.achar(base,rec,c,'aberto',acervo,0,max(1,sum(j==i for j,_,_ in m['cortes'])))
        if not novas:raise ValueError('Não achei outra foto livre para esta cena. Mude os artigos da busca ou gere com IA.')
    out=[]
    for k,(data,credito,gerada) in enumerate(novas):
        nome=f'c{i}_{uuid.uuid4().hex[:6]}.jpg'
        if data=='grafico':guardar_grafico(p,rec,tela,nome,c['grafico'])
        else:guardar_imagem(p,rec,tela,nome,data)
        out.append(dict(arquivo=nome,credito=credito,gerada=gerada,**(dict(enquadro=dict(modo='recorte',foco=.5)) if data=='grafico' else {})))
    m['imagens'][i]=out;m['sujo']=True
    if tela[0]>tela[1]:medir(p,m,tela)
    salvar(p,'montagem.json',m)
    for x in antigas:
        for nome in (x['arquivo'],'mini_'+x['arquivo']):(p/'cenas'/nome).unlink(missing_ok=True)
