"""Imagens de cada vídeo: acervo aberto e geração por IA. Nada fica embutido no programa."""
import json, math, re, subprocess, time, urllib.error, urllib.parse
from backend.criacoes import ia
from backend.dark import custos, gemini
from backend.dark.roteiro import baixar, consulta, termos

FAL='https://queue.fal.run/fal-ai/z-image/turbo'
PRECO_FAL=.012 # teto por imagem: US$ 0,005 por megapixel (dez/2026) em 1080 × 1920
FORA=r'\b(maps?|bathymetry|relief|topograph\w*|mapa|logo|icon|flag|coat of arms|signature|locator|diagram|chart|png|sticker|clipart|vector|mockup|cover|poster)\b'
TIPOS={b'\xff\xd8\xff':'jpeg_pipe',b'\x89PNG':'png_pipe',b'RIFF':'webp_pipe'}

def ff(args,data):
    """FFmpeg lendo da memória, com o formato fixado: arquivo da internet não escolhe o decodificador."""
    fmt=next((f for k,f in TIPOS.items() if data.startswith(k)),None)
    if not fmt:raise ValueError('formato de imagem desconhecido')
    return subprocess.run([args[0],'-v','error','-f',fmt,'-i','pipe:0',*map(str,args[1:])],input=data,capture_output=True,check=True,timeout=90,creationflags=0x08000000|0x4000).stdout

def tamanho(data):
    w,h=map(int,ff(['ffprobe','-select_streams','v:0','-show_entries','stream=width,height','-of','csv=p=0:s=x'],data).decode().split()[0].split('x')[:2])
    if min(w,h)<440 or w*h>60_000_000 or max(w,h)>4*min(w,h):raise ValueError('tamanho de imagem não serve')
    return w,h

def luz(data):
    """(média, máximo) de brilho, de 0 a 255."""
    pontos=ff(['ffmpeg','-vf','scale=32:32,format=gray','-frames:v',1,'-f','rawvideo','-'],data)
    return sum(pontos)/len(pontos),max(pontos)

def livre(nome):
    """Só licenças que aceitam uso comercial e edição sem obrigar o vídeo inteiro à mesma licença (SA)."""
    n=nome.lower().strip()
    return 'dominio' if n.startswith(('public domain','pd')) else 'cc0' if n.startswith('cc0') else 'by' if re.fullmatch(r'cc[ -]by[ -]\d\.\d( \w+)?',n) else None

def fichas(arquivos):
    """{arquivo: foto} com autor e licença, só do que dá para usar. O Commons responde pela Wikipédia, 50 por vez."""
    out={}
    limpa=lambda s:re.sub(r'\s+',' ',re.sub('<[^>]+>',' ',s or '')).strip()
    for n in range(0,len(arquivos),50):
        for p in consulta('en',titles='|'.join('File:'+x for x in arquivos[n:n+50]),prop='imageinfo',iiprop='url|size|mime|extmetadata',iiurlwidth=1920,
            iiextmetadatafilter='LicenseShortName|Artist|ImageDescription').get('pages',{}).values():
            if not p.get('imageinfo'):continue
            i=p['imageinfo'][0];m=i.get('extmetadata') or {};g=lambda k:limpa(str((m.get(k) or {}).get('value','')))
            nome=p['title'].split(':',1)[1];tipo=livre(g('LicenseShortName'))
            if i.get('mime')!='image/jpeg' or not tipo or min(i['width'],i['height'])<440:continue
            out[nome]=dict(id=nome,titulo=nome.rsplit('.',1)[0][:80],fala=nome+' '+g('ImageDescription')[:200],lado=min(i['width'],i['height']),autor=(g('Artist') or 'autor não informado')[:60],
                pagina=i.get('descriptionurl') or '',licenca='domínio público' if tipo=='dominio' else g('LicenseShortName'),exige=tipo=='by',arquivo=i.get('thumburl') or i['url'])
    return out

def paginas(lingua,titulos):
    """{título pedido: (foto principal, arquivos)} dos artigos, numa consulta só."""
    q=consulta(lingua,titles='|'.join(titulos),prop='pageimages|images',piprop='name',pilimit=50,imlimit=500)
    muda={x['from']:x['to'] for k in ('normalized','redirects') for x in q.get(k,[])}
    paginas={p['title']:p for p in q.get('pages',{}).values() if 'missing' not in p}
    out={}
    for t in titulos:
        final=t
        for _ in range(3):final=muda.get(final,final)
        if p:=paginas.get(final):
            nomes=[x['title'].split(':',1)[1] for x in p.get('images',[])]
            out[t]=((p.get('pageimage') or '').replace('_',' '),[n for n in nomes if re.search(r'\.jpe?g$',n,re.I) and not re.search(FORA,n.replace('_',' '),re.I)])
    return out

def openverse(busca):
    """Reserva: sem cadastro são poucas buscas por dia, então só entra quando a Wikipédia não tem."""
    q=urllib.parse.urlencode(dict(q=busca,license='cc0,pdm,by',page_size=20,mature='false'))
    return [dict(id=x['id'],titulo=(x.get('title') or 'Sem título')[:80],fala=x.get('title') or '',lado=min(x.get('width') or 0,x.get('height') or 0),autor=(x.get('creator') or 'autor não informado')[:60],
        pagina=x.get('foreign_landing_url') or '',licenca=dict(cc0='CC0',pdm='domínio público').get(x['license'],'CC BY '+str(x.get('license_version') or '')),exige=x['license']=='by',arquivo=x['url'])
        for x in json.loads(baixar('https://api.openverse.org/v1/images/?'+q,3_000_000)).get('results',[]) if not re.search(FORA,x.get('title') or '',re.I)]

nomes_de=lambda busca:[x.strip() for x in busca.split('|') if x.strip()][:3]

class Acervo:
    """Fotos reais de um vídeo: a do artigo de cada cena e as dos artigos do tema. Cinco consultas atendem o vídeo inteiro."""
    def __init__(self,fontes,buscas):
        self.usadas=set();self.artigo={};self.tema=[];self.fotos={}
        buscas=list(dict.fromkeys(n for b in buscas for n in nomes_de(b)))[:264];resto=buscas[44:];buscas=buscas[:44]
        temas=[(m[1],t) for t,u in fontes if (m:=re.match(r'https://(pt|en)\.wikipedia\.org/',u))]
        try:
            en=paginas('en',[*buscas,*(t for l,t in temas if l=='en' and t not in buscas)])
            self.artigo={b:en[b] for b in buscas if b in en}
            # A Wikipédia aceita 50 títulos por consulta; o documentário tem mais.
            for n in range(0,len(resto),44):self.artigo.update(paginas('en',resto[n:n+44]))
            grupos=[en[t][1] for l,t in temas if l=='en' and t in en]
            for l,t in temas:
                if l=='pt':grupos+=[x[1] for x in paginas('pt',[t]).values()]
            self.tema=list(dict.fromkeys(n for g in grupos for n in g[:40]))
            self.fotos=fichas(list(dict.fromkeys([*self.tema,*(n for lead,nomes in self.artigo.values() for n in [lead,*nomes[:8]] if n)])))
        except (OSError,ValueError):pass # sem Wikipédia ainda resta a reserva
    def melhores(self,lista,busca,minimo):
        quer=termos(busca)
        nota=lambda x:len(quer&termos(x['fala']))/max(1,len(quer))
        return sorted((x for x in lista if nota(x)>=minimo),key=lambda x:-nota(x)-min(1,x['lado']/1500)*.2)
    def buscar(self,busca):
        existem=lambda nomes:[self.fotos[n] for n in nomes if n in self.fotos]
        artigos=[(n,*self.artigo[n]) for n in nomes_de(busca) if n in self.artigo]
        yield from (x for _,lead,_ in artigos for x in existem([lead]))
        for n,_,nomes in artigos:yield from self.melhores(existem(nomes),n,.5)
        yield from self.melhores(existem(self.tema),busca,.3)
        for n in nomes_de(busca)[:1] if not artigos else ():
            try:yield from self.melhores(openverse(n),n,.5)
            except (OSError,ValueError):pass
        # Sem foto própria, vale uma ainda não vista do tema: as primeiras cenas o apresentam.
        yield from existem([*self.tema,*(f for n in list(self.artigo)[:6] for f in [self.artigo[n][0],*self.artigo[n][1]])])
    def foto(self,busca):
        falhas=0
        for x in self.buscar(busca) if busca else ():
            if x['id'] in self.usadas:continue
            self.usadas.add(x['id'])
            try:
                try:data=baixar(x['arquivo'],25_000_000,40)
                except urllib.error.HTTPError as e:
                    if e.code!=429:raise
                    time.sleep(5);data=baixar(x['arquivo'],25_000_000,40)
                tamanho(data)
                return data,{k:x[k] for k in ('id','titulo','autor','pagina','licenca','exige')}
            except (OSError,ValueError,subprocess.SubprocessError):
                falhas+=1
                if falhas>3:return None

def pedido(rec,cena,visual,largo):
    """Descrição para a IA. Quem aparece na cena leva a mesma ficha em todas, e é isso que mantém a aparência."""
    texto=cena['imagem'] or cena['busca'] or cena['fala'];dito=termos(texto+' '+cena['fala'])
    fichas=[f"{x['nome']}: {x['descricao']}" for x in visual.get('fichas',[]) if termos(x['nome'])&dito]
    igual=f" Keep these exactly as described, identical in every picture: {'; '.join(fichas)}." if fichas else ''
    return f"{texto}.{igual} Style: {visual.get('estilo') or rec['imagem']}. {'Horizontal 16:9' if largo else 'Vertical 9:16'} frame. No text, no letters, no watermark, no logo."

def gerar(base,rec,cena,semente,visual=None,largo=False,p=None):
    """`visual`: estilo e fichas do projeto. `p`: pasta do projeto, com as referências e o livro de gastos."""
    texto=pedido(rec,cena,visual or {},largo)
    fotos=[f.read_bytes() for f in sorted(p.glob('referencia*.jpg'))] if p else []
    key=ia.chave(base);google=gemini.chave(base)
    if fotos and google:
        # Só o Gemini aceita imagem de referência aqui.
        texto='Follow the attached reference pictures for the look of characters, places and style. '+texto;key=''
    with custos.pagar(p,'fal · z-image' if key else gemini.IMAGEM,'imagem',PRECO_FAL if key else gemini.PRECO_IMAGEM) as conta:
        return pintar(key,google,texto,semente,fotos,largo,conta)

def pintar(key,google,texto,semente,fotos,largo,conta):
    if key:
        r=ia.chamar(FAL,key,dict(prompt=texto,image_size=dict(width=1920,height=1080) if largo else dict(width=1080,height=1920),output_format='jpeg',seed=semente))
        conta.aceito=True
        fim=time.monotonic()+120
        while (s:=ia.chamar(r['status_url'],key)).get('status')!='COMPLETED':
            if time.monotonic()>fim:raise ia.Recusa('A IA demorou demais para desenhar. Tente de novo.')
            time.sleep(1)
        if s.get('error'):raise ia.Recusa('A IA recusou a descrição de uma cena. Mude a descrição da imagem.')
        data=baixar(ia.chamar(r['response_url'],key)['images'][0]['url'],30_000_000,60)
    else:data=gemini.desenhar(google,texto,'16:9' if largo else '9:16',fotos)
    tamanho(data)
    # Os filtros de segurança devolvem quadro preto no lugar do erro.
    if luz(data)[1]<30:raise ia.Recusa('A IA recusou a descrição de uma cena. Mude a descrição da imagem.')
    return data

def preco(base,referencias=False):
    """Dólar por imagem gerada, ou None se nenhuma chave permitir."""
    if referencias and gemini.chave(base):return gemini.PRECO_IMAGEM
    return PRECO_FAL if ia.arquivo(base).exists() else gemini.PRECO_IMAGEM if gemini.chave(base) else None

def achar(base,rec,cena,modo,acervo,semente,quantas,**k):
    """[(imagem, crédito, gerada)] da cena, uma por plano quando há foto. `modo`: aberto, misto ou ia."""
    def foto():
        x=acervo.foto(cena['busca'])
        return x and (*x,False)
    out,falha=[],None
    if modo=='ia' or modo=='misto' and cena['tipo']=='gerada':ordem=['arte']
    else:ordem=[]
    if modo!='ia':ordem+=['foto']*(quantas-len(ordem))
    for f in ordem:
        try:
            if x:=foto() if f=='foto' else (gerar(base,rec,cena,semente,**k),None,True):out.append(x)
            elif f=='foto':break
        except Exception as e:falha=e
    if not out and modo=='misto' and 'arte' not in ordem:
        try:out=[(gerar(base,rec,cena,semente,**k),None,True)]
        except Exception as e:falha=e
    if not out and modo=='ia' and falha:raise falha
    return out

def quadro(data,out,w,h,cor):
    """Quadro da cena: imagem no formato da tela a enche; a outra fica quase inteira sobre ela mesma desfocada."""
    a,b=tamanho(data);claro=luz(data)[0]
    # Papel e céu estourados cegam no meio de um vídeo escuro: baixa até a luz das outras cenas.
    baixa=f",eq=gamma={max(.5,math.log(claro/255)/math.log(105/255)):.2f},colorlevels=romax={(k:=.8 if claro>165 else 1)}:gomax={k}:bomax={k}" if 105<claro<254 else ''
    baixa+=','+cor
    cobre=lambda w,h:f'scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}:(iw-ow)/2:(ih-oh)*.4'
    # Aproxima a foto para não virar uma faixa fina, sem cortar mais de metade da largura.
    e=h/b if w>h else max(w/a,min(w/a*1.9,h*.8/b));fw,fh=round(a*e/2)*2,round(b*e/2)*2
    vf=cobre(w,h)+',setsar=1'+baixa if (a>=b*1.3 if w>h else b>=a*1.25) else (f'split[x][y];[x]{cobre(w//8//2*2,h//8//2*2)},gblur=14,colorlevels=romax=.55:gomax=.55:bomax=.55,scale={w}:{h}:flags=bicubic,setsar=1[f];'
        f'[y]scale={fw}:{fh}:flags=lanczos,crop=min(iw\\,{w}):ih,setsar=1[p];[f][p]overlay=(W-w)/2:{0 if w>h else round(h*.42-fh/2)}{baixa}')
    ff(['ffmpeg','-filter_complex',vf,'-frames:v',1,'-q:v',2,'-y',out],data)
