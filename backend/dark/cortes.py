"""Cortes verticais do documentário: trechos com começo e fim, remontados das cenas guardadas para o texto nunca ser cortado."""
import hashlib, json, re
from backend.dark import custos, montagem
from backend.dark.montagem import FPS, TELAS

QUANTOS,MINIMO,MAXIMO=5,65,90

def frases(cenas,ditas,fim):
    """[{inicio, fim, texto, cena, abre, fecha}] de cada frase falada. `abre` e `fecha` marcam as pontas da cena."""
    out,n=[],0
    for i,c in enumerate(cenas):
        k=len(c['fala'].split());de=n
        if c.get('cta'):break
        for j in range(n,n+k):
            if j==n+k-1 or re.search(r'[.!?…]["”’)]*$',ditas[j][0]):
                depois=ditas[j+1][1] if j+1<len(ditas) else fim
                out.append(dict(inicio=round(ditas[de][1],3),fim=round(min(depois,ditas[j][2]+.35),3),texto=' '.join(x[0] for x in ditas[de:j+1]),cena=i,abre=de==n,fecha=j==n+k-1));de=j+1
        n+=k
    return out

def sugerir(cenas,ditas,fim,titulos,quantos=QUANTOS):
    """Até `quantos` trechos de 65 a 90 s, sem repetir conteúdo. Prefere o capítulo inteiro, da abertura à conclusão."""
    fs=frases(cenas,ditas,fim);cap=lambda f:cenas[f['cena']].get('capitulo',0);notas=[]
    pontas={}
    for n,f in enumerate(fs):pontas.setdefault(cap(f),[n,n])[1]=n
    for a,x in enumerate(fs):
        if not x['abre']:continue
        for b in range(a,len(fs)):
            y=fs[b];d=y['fim']-x['inicio']
            if d>MAXIMO:break
            if d<MINIMO or not y['fecha']:continue
            abre,fecha=pontas[cap(x)][0]==a,pontas[cap(y)][1]==b
            # Sem a abertura nem a conclusão de um capítulo, o trecho não conta uma história.
            if not abre and not fecha:continue
            notas.append((2*abre+2*fecha-1.5*(cap(y)-cap(x))+.5*any(cenas[i].get('virada') for i in range(x['cena'],y['cena']+1))-abs(d-78)/50,a,b,abre,fecha))
    out=[]
    for _,a,b,abre,fecha in sorted(notas,key=lambda n:(-n[0],n[1])):
        if len(out)==quantos:break
        if any(a<=o['b'] and b>=o['a'] for o in out):continue
        k=cap(fs[a])
        out.append(dict(a=a,b=b,inicio=fs[a]['inicio'],fim=fs[b]['fim'],titulo=titulos[k] if k<len(titulos) else '',
            motivo='história completa do capítulo' if abre and fecha else 'começa na abertura do capítulo' if abre else 'termina na conclusão do capítulo'))
    out.sort(key=lambda o:o['a'])
    aviso='' if len(out)==quantos else f"{'Nenhum trecho' if not out else 'Só '+str(len(out))+(' trecho' if len(out)==1 else ' trechos')} de {MINIMO} a {MAXIMO} segundos com história completa. Escolha outros à mão ou ajuste os capítulos."
    return [{k:v for k,v in o.items() if k not in 'ab'} for o in out],aviso

def conferir(lista,cenas,ditas,fim):
    """Trechos escolhidos pela pessoa. As pontas só caem em começo e fim de frase, então nada sai truncado."""
    fs=frases(cenas,ditas,fim);comeca={f['inicio'] for f in fs};acaba={f['fim'] for f in fs};out=[]
    if not isinstance(lista,list) or not 1<=len(lista)<=QUANTOS:raise ValueError(f'Escolha de 1 a {QUANTOS} trechos.')
    for x in lista:
        t=x.get('titulo') if isinstance(x,dict) else None
        if not isinstance(t,str) or not t.strip() or len(t)>100:raise ValueError('Dê um título de até 100 letras a cada corte.')
        if x.get('inicio') not in comeca or x.get('fim') not in acaba:raise ValueError('O corte precisa começar e terminar em frases inteiras.')
        if not 15<=x['fim']-x['inicio']<=180:raise ValueError('Cada corte precisa ter de 15 a 180 segundos.')
        out.append(dict(inicio=x['inicio'],fim=x['fim'],titulo=t.strip()))
    ordem=sorted(out,key=lambda x:x['inicio'])
    if any(b['inicio']<a['fim'] for a,b in zip(ordem,ordem[1:])):raise ValueError('Há trechos que repetem conteúdo. Ajuste os limites.')
    return ordem

def em_pe(p,x,out):
    """Imagem deitada na tela em pé: recorte no assunto ou inteira sobre ela mesma desfocada. Nunca estica."""
    w,h=TELAS['vertical'];w,h=w*3//2,h*3//2;e=x['enquadro']
    vf=(f"crop=floor(ih*9/16/2)*2:ih:(iw-ow)*{e['foco']}:0,scale={w}:{h}:flags=lanczos,setsar=1" if e['modo']=='recorte' else
        f"split[a][b];[a]scale=-2:{h//8},crop={w//8//2*2}:{h//8},gblur=14,colorlevels=romax=.55:gomax=.55:bomax=.55,scale={w}:{h}:flags=bicubic,setsar=1[f];[b]scale={w}:-2:flags=lanczos,setsar=1[i];[f][i]overlay=0:H*.42-h/2")
    montagem.rodar(p,['-i','cenas/'+x['arquivo'],'-filter_complex',vf,'-frames:v',1,'-q:v',2,out])

def cortar(p,lista,state):
    """Renderiza cada trecho em 1080 × 1920 com legenda própria e o som do documentário."""
    ped,m=montagem.carregar(p);rec,rot,tela=ped['receita'],ped['roteiro'],TELAS['vertical'];cenas=montagem.falas(rot);ditas=[tuple(d) for d in m['ditas']]
    inicio=montagem.inicios(cenas,ditas);filme=montagem.filmar(p,m,cenas,rec);f=p/'cortes.json';feitos=json.loads(f.read_text(encoding='utf8')) if f.exists() else {}
    for n,c in enumerate(lista,1):
        a,b=c['inicio'],c['fim'];dur=b-a;q0,q1=round(a*FPS),round(b*FPS)
        planos=[(x,tipo,max(q,q0),min(q+k,q1)) for x,tipo,q,k in filme if q<q1 and q+k>q0]
        nome='corte_'+hashlib.sha1(json.dumps([c,[(x['arquivo'],x['enquadro'],t) for x,t,_,_ in planos]],sort_keys=True).encode()).hexdigest()[:8]+'.mp4'
        out=p/'saida/clips'/nome
        if out.exists():continue # mesmo trecho, mesmas imagens e mesmo enquadramento
        try:
            fotos={x['arquivo']:x for x,_,_,_ in planos}
            for arquivo,x in fotos.items():em_pe(p,x,'pe_'+arquivo)
            texto=[(w,x-a,y-a) for w,x,y in ditas if x>=a-.001 and x<b-.05]
            desenho,faixas=montagem.eventos_graficos(cenas,ditas,inicio,m['fim'],rec,tela,a,b)
            notas=[((s-q0)/FPS,(e-q0)/FPS,x['credito']) for x,_,s,e in planos if x['credito'] and x['credito']['exige']]
            letreiro=[] if faixas and faixas[0][0]<2.8 else [(0,min(2.8,dur),c['titulo'])]
            ass=montagem.legenda(texto,dur,rec,notas,montagem.altura(tela,faixas,1240),letreiro,tela,desenho)
            with custos.pagar(p,'Studio · neste PC','corte',0,round(dur),'segundos'):
                montagem.renderizar(p,[('pe_'+x['arquivo'],tipo,e-s) for x,tipo,s,e in planos],rec,tela,ass,['-ss',f'{a:.3f}','-t',f'{dur:.3f}','-i','saida/clips/video.mp4'],
                    f'[1:a]afade=t=in:d=0.15,afade=t=out:st={max(0,dur-.35):.2f}:d=0.35[a]',dur,out,lambda k,t:state(f'Montando corte {n} de {len(lista)}'+(f' · plano {k} de {t}' if k else ' · legendas')))
        finally:
            for x in p.glob('pe_*.jpg'):x.unlink(missing_ok=True)
        creditos=[x['credito'] for x in fotos.values() if x['credito']]
        montagem.publicar_texto(p,nome,c['titulo'],montagem.descricao(dict(rot,titulo=c['titulo'],descricao=''),creditos,ped.get('fontes') or [],not rec['fatos']))
        feitos[nome]=dict(c,pai='video.mp4');montagem.salvar(p,'cortes.json',feitos)
