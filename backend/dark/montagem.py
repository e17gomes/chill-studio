"""Narração, legenda palavra a palavra, movimento e trilha: do roteiro ao MP4 vertical."""
import json, math, random, re, subprocess, textwrap, traceback, wave
from array import array
from concurrent.futures import ThreadPoolExecutor
from backend.criacoes import palco
from backend.criacoes.ia import Recusa as RecusaFal
from backend.dark import gemini, material, trilha
from motor.roles import no_audio

W,H,FPS=1080,1920,30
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

def narrar(p,base,rec,cenas,voz):
    """voz.wav e as palavras com tempo, na ordem do roteiro."""
    falas=[c['fala'] for c in cenas];inteiro=' '.join(falas);fichas=inteiro.split()
    converter=lambda data:rodar(p,['-i','pipe:0','-ac',1,'-ar',RATE,'-c:a','pcm_s16le','bruta.wav'],data)
    if voz=='local':
        # O mesmo motor de vozes dos episódios, sem elenco nem palco.
        pasta=p/'voz';pasta.mkdir(exist_ok=True)
        (pasta/'roteiro.json').write_text(json.dumps(dict(cenas=[dict(who=-1,line=f,voz=VOZES[voz][0],tom=1,seconds=0) for f in falas],elenco=[],lugares=[],subs=True,speed=1.05),ensure_ascii=False),encoding='utf8')
        subprocess.run([str(palco.base/'voz/Scripts/python.exe'),str(palco.base/'dialogo.py'),str(pasta)],stdin=subprocess.DEVNULL,capture_output=True,check=True,timeout=1800,creationflags=0x08000000|0x4000)
        converter((pasta/'vozes.wav').read_bytes())
        marcos=[(f['texto'],f['start'],f['end']) for l in json.loads((pasta/'palco.json').read_text(encoding='utf8'))['lines'] for f in l['frases']]
    elif voz=='gemini':
        converter(gemini.narrar(gemini.chave(base),inteiro,rec['voz'],rec['narracao']))
        marcos=no_audio(p/'bruta.wav',inteiro)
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
    return [(f,novo(a),novo(b)) for f,a,b in palavras(fichas,marcos)],len(som)/RATE

def blocos(ditas):
    """Grupos curtos para ler de relance; pontuação sempre fecha o grupo."""
    out=[[]]
    for f in ditas:
        g=out[-1]
        if g and (len(g)==3 or len(' '.join(x[0] for x in g))+len(f[0])>16 or re.search(r'[.!?…:;,]["”’)]*$',g[-1][0])):out.append(g:=[])
        g.append(f)
    return out

def quebra(s):
    """Letreiro em linhas parecidas, de preferência uma frase por linha."""
    s=re.sub(r'[{}\\\\]','',s).upper();frases=re.split(r'(?<=[.!?…]) ',s)
    if 1<len(frases)<4 and max(map(len,frases))<=18:return '\\N'.join(frases)
    linhas=len(textwrap.wrap(s,18))
    return '\\N'.join(next(x for w in range(6,19) if len(x:=textwrap.wrap(s,w,break_long_words=w==18))<=linhas))

def legenda(ditas,fim,rec,creditos,altura,tarjas=()):
    bgr=lambda c:f'&H{c[4:6]}{c[2:4]}{c[:2]}&'.upper()
    limpa=lambda s:re.sub(r'[{}\\]','',s)
    ass=f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Fala,{rec['fonte']},100,&H00FFFFFF,&H00FFFFFF,&H00101010,&H90000000,-1,0,0,0,100,100,0,0,1,7,3,5,60,60,0,1
Style: Tarja,{rec['fonte']},84,&H00101010,&H00101010,{bgr(rec['cor'])[:-1].replace('&H','&H00')},&H00000000,-1,0,0,0,100,100,0,0,3,18,0,5,90,90,0,1
Style: Foto,Segoe UI,27,&H40FFFFFF,&H00FFFFFF,&H80000000,&H80000000,0,0,0,0,100,100,0,0,1,2,0,7,48,48,96,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    grupos=blocos(ditas)
    for n,g in enumerate(grupos):
        some=min(grupos[n+1][0][1] if n+1<len(grupos) else fim,g[-1][2]+.5)
        texto_g=' '.join(x[0] for x in g)
        # Palavra comprida encolhe em vez de sair da tela.
        cabe=min(100,round(100*14/max(14,len(texto_g))))
        for i,(f,a,b) in enumerate(g):
            ate=g[i+1][1] if i+1<len(g) else some
            if ate-a<.01:continue
            linha=' '.join(f"{{\\c{bgr(rec['cor'])}}}{limpa(x[0])}{{\\c&HFFFFFF&}}" if k==i else limpa(x[0]) for k,x in enumerate(g))
            pulo=f'\\fscx{cabe*.86:.0f}\\fscy{cabe*.86:.0f}\\t(0,90,\\fscx{cabe}\\fscy{cabe})' if i==0 else f'\\fscx{cabe}\\fscy{cabe}'
            ass+=f'Dialogue: 1,{palco.stamp(a)},{palco.stamp(ate)},Fala,,0,0,0,,{{\\pos({W//2},{altura}){pulo}}}{linha}\n'
    for a,b,s in tarjas:
        # Entra com um pulo curto: chama o olho de quem está sem som.
        ass+=f"Dialogue: 2,{palco.stamp(a)},{palco.stamp(b)},Tarja,,0,0,0,,{{\\pos({W//2},470)\\fscx70\\fscy70\\t(0,110,\\fscx104\\fscy104)\\t(110,180,\\fscx100\\fscy100)\\fad(0,120)}}{quebra(s)}\n"
    for a,b,c in creditos:
        ass+=f"Dialogue: 0,{palco.stamp(a)},{palco.stamp(b)},Foto,,0,0,0,,Foto: {limpa(c['autor'])} · {c['licenca'].strip()}\n"
    return ass

def planos(cenas,ditas,fim,rec,sorte):
    """[(cena, quadro inicial, quadros)]. Os cortes caem no começo de uma palavra, e nenhum plano fica parado demais."""
    inicio,n=[],0
    for c in cenas:
        inicio.append(ditas[n][1] if n else 0);n+=len(c['fala'].split())
    out=[]
    for i,a in enumerate(inicio):
        b=inicio[i+1] if i+1<len(inicio) else fim
        # Nos primeiros segundos a imagem troca quase duas vezes mais rápido: é onde se decide ficar.
        partes=max(1,round((b-a)/(rec['corte']*sorte.uniform(.85,1.15)*(.55 if a<4 else 1))))
        marcas=[a]
        for k in range(1,partes):
            alvo=a+(b-a)*k/partes
            t=min((x[1] for x in ditas if a+.9<x[1]<b-.9),key=lambda x:abs(x-alvo),default=None)
            if t is not None and t>marcas[-1]+.8:marcas.append(t)
        out+=[(i,round(t*FPS)) for t in marcas]
    total=round(fim*FPS)
    return [(i,q,(out[k+1][1] if k+1<len(out) else total)-q) for k,(i,q) in enumerate(out)]

def movimento(tipo,n):
    """Zoom e deslize do ffmpeg para n quadros. O segundo plano da mesma imagem usa outro recorte."""
    k=f'on/{max(1,n-1)}'
    z,x,y={'entra':(f'1+.16*{k}','.5','.45'),'sai':(f'1.18-.16*{k}','.5','.45'),
        'sobe':('1.16','.5',f'1-{k}'),'desce':('1.16','.5',k),'direita':('1.18',k,'.45'),'esquerda':('1.18',f'1-{k}','.45'),
        'golpe':(f'1.05+.3*(1-exp(-on/4))+.05*{k}','.5','.42'),'detalhe':(f'1.55+.12*{k}','.5','.38'),'detalhe2':(f'1.7-.14*{k}','.62','.45')}[tipo]
    return f"zoompan=z='{z}':x='(iw-iw/zoom)*({x})':y='(ih-ih/zoom)*({y})':d={n}:s={W}x{H}:fps={FPS}"

def tarjas(ped,ditas,inicio,fim):
    """[(início, fim, texto)] dos letreiros: a chamada do gancho, a parte da série e o fechamento."""
    rot=ped['roteiro'];n=len(rot['cenas']);parte,total=ped.get('parte') or 1,ped.get('total') or 1
    ate=min(max(2.6,min(4,inicio.get(1,3))),fim);out=[]
    if rot.get('chamada'):out.append((0,ate,rot['chamada']))
    if total>1:out.append((ate+.1 if rot.get('chamada') else 0,ate+2.6,f'Parte {parte} de {total}'))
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

def produzir(p,base,escrever,anotar):
    """Trabalho da fila. `escrever` cria o roteiro que faltar, na produção em lote; `anotar` guarda no histórico do canal."""
    p=p.resolve()
    def state(s):(p/'estado').write_text(s,encoding='utf8')
    ped=json.loads((p/'dark.json').read_text(encoding='utf8'));rec=ped['receita'];avisos=[]
    try:
        if not ped.get('roteiro'):
            state('Escrevendo roteiro');ped.update(escrever(ped))
            (p/'dark.json').write_text(json.dumps(ped,ensure_ascii=False,indent=1),encoding='utf8')
        rot=ped['roteiro'];cenas=[*rot['cenas'],*([dict(fala=rot['cta'],cta=True)] if rot.get('cta') else [])];sorte=random.Random(p.name)
        (p/'nome').write_text(rot['titulo'],encoding='utf8')
        state('Gravando narração')
        ditas,fim=narrar(p,base,rec,cenas,ped['voz'])
        inicio,n={},0
        for i,c in enumerate(cenas):inicio[i]=ditas[n][1];n+=len(c['fala'].split())
        viradas=[i for i,c in enumerate(cenas) if i and c.get('virada')][:4]
        cortes=planos(cenas,ditas,fim,rec,sorte)
        acervo=material.Acervo(ped.get('fontes') or [],[c['busca'] for c in rot['cenas']] if ped['imagens']!='ia' else []);imagens,geradas=[],0
        for i,c in enumerate(cenas):
            state(f'Buscando imagens {i+1} de {len(cenas)}');imagens.append([])
            if c.get('cta'):continue # fecha sobre as imagens do final, sem gastar outra
            for k,x in enumerate(material.achar(base,rec,c,ped['imagens'],acervo,sorte.randrange(2**31),max(1,sum(j==i for j,_,_ in cortes)))):
                try:material.quadro(x[0],p/f'cena{i}_{k}.jpg',W*3//2,H*3//2,CORES[rec['tratamento']])
                except subprocess.CalledProcessError:continue # arquivo defeituoso não derruba o vídeo
                geradas+=x[2];imagens[i].append((f'cena{i}_{k}.jpg',x[1]))
        faltou=[i for i,x in enumerate(imagens) if not x and not cenas[i].get('cta')]
        if len(cenas)-len(faltou)<max(2,len(cenas)/3):raise gemini.Recusa('Faltou imagem para a maioria das cenas. Mude o que buscar em cada cena ou use imagens geradas por IA.')
        if faltou:avisos.append('Sem imagem própria, repetindo a de outra: cena '+', '.join(str(i+1) for i in faltou)+'.')
        # Cena sem imagem usa a mais próxima, que costuma ser do mesmo assunto.
        cheias=[(i,x) for i,x in enumerate(imagens) if x]
        imagens=[x or min(cheias,key=lambda y:abs(y[0]-i))[1][::-1] for i,x in enumerate(imagens)]
        vistas,notas,ultimo,filmes,plano={},[],'',[],{}
        for k,(i,q,n) in enumerate(cortes):
            plano[i]=plano.get(i,-1)+1
            nome,credito=imagens[i][plano[i]%len(imagens[i])];vez=vistas.get(nome,0);vistas[nome]=vez+1
            opcoes=['entra','sai','sobe','desce','direita','esquerda'] if vez==0 else ['detalhe','detalhe2']
            ultimo='golpe' if i in viradas and plano[i]==0 else sorte.choice([o for o in opcoes if o!=ultimo])
            filmes.append(['-i',nome,'-vf',f"{movimento(ultimo,n)},noise=alls={GRAO[rec['tratamento']]}:allf=t,vignette=PI/5{',fade=t=in:s=0:n=5:color=white' if ultimo=='golpe' else ''},format=yuv420p",'-frames:v',n,'-an','-c:v','libx264','-preset','ultrafast','-crf',15,'-threads',1,f'part{k}.mp4'])
            if credito and credito['exige']:notas.append((q/FPS,(q+n)/FPS,credito))
        with ThreadPoolExecutor(3) as grupo: # o zoom do FFmpeg usa um núcleo só
            for k,_ in enumerate(grupo.map(lambda f:rodar(p,f),filmes)):state(f'Montando plano {k+1} de {len(cortes)}')
        creditos=[c for c in {n:c for lista in imagens for n,c in lista}.values() if c]
        (p/'lista.txt').write_text('\n'.join(f'file part{k}.mp4' for k in range(len(cortes))))
        state('Adicionando legendas')
        (p/'legenda.ass').write_text(legenda(ditas,fim,rec,notas,sorte.choice((1180,1240,1300)),tarjas(ped,ditas,inicio,fim)),encoding='utf8')
        golpes=[inicio[i] for i in viradas]
        entra=['-f','concat','-safe',1,'-i','lista.txt','-i','voz.wav'];mixa=lambda n:f'amix=inputs={n}:duration=first:normalize=0,loudnorm=I=-15:TP=-1.5,aresample=48000[a]'
        efeito=trilha.efeitos(golpes)+';' if golpes else ''
        som=efeito+('[1:a]aresample=48000,aformat=channel_layouts=stereo[z];[z][e]'+mixa(2) if golpes else '[1:a]loudnorm=I=-15:TP=-1.5,aresample=48000[a]')
        if ped['trilha']:
            # A trilha abaixa sozinha quando o narrador fala.
            som=(efeito+trilha.filtro(rec['trilha'],fim,sorte)+';[1:a]aresample=48000,asplit[z][s];'
                 '[m][s]sidechaincompress=threshold=.03:ratio=3:attack=80:release=500[b];[z][b]'+('[e]'+mixa(3) if golpes else mixa(2)))
        rodar(p,[*entra,'-filter_complex','[0:v]ass=legenda.ass[f];'+som,'-map','[f]','-map','[a]','-t',f'{fim:.3f}','-c:v','libx264','-preset','veryfast','-crf',20,'-maxrate','9M','-bufsize','18M','-threads',3,
            '-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-ac',2,'-movflags','+faststart','final.mp4'],espera=3600)
        out=p/'saida/clips';out.mkdir(parents=True,exist_ok=True)
        (p/'publicacoes.json').write_text(json.dumps({'video.mp4':dict(titulo=rot['titulo'],texto=descricao(rot,creditos,ped.get('fontes') or [],not rec['fatos']))},ensure_ascii=False),encoding='utf8')
        (p/'creditos.json').write_text(json.dumps(dict(imagens=creditos,geradas=geradas),ensure_ascii=False,indent=1),encoding='utf8')
        (p/'final.mp4').replace(out/'video.mp4')
        anotar(ped)
        if rot['conferir']:avisos.append('Confira antes de publicar: '+' '.join(rot['conferir']))
        (p/'log').write_text(re.sub(r'\s+',' ',' '.join(avisos))[:1900] or f'{len(cortes)} planos, {geradas} imagens geradas e {len(creditos)} do acervo aberto.',encoding='utf8')
        state('Pronto')
    except (gemini.Recusa,RecusaFal,ValueError) as e:
        (p/'motor.log').write_text(traceback.format_exc(),encoding='utf8');(p/'log').write_text(str(e)[:400],encoding='utf8');state('Erro')
    except Exception as e:
        (p/'motor.log').write_text(traceback.format_exc()+(getattr(e,'stderr',b'') or b'').decode('utf8','replace')[-3000:],encoding='utf8')
        (p/'log').write_text('Falha na montagem do vídeo. Tente gerar de novo.',encoding='utf8');state('Erro')
    finally:
        for f in (*p.glob('part*.mp4'),*p.glob('cena*.jpg'),p/'bruta.wav',p/'final.mp4'):f.unlink(missing_ok=True)
