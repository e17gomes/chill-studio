"""Rotas do Canal dark."""
import base64, json, math, random, re, shutil, threading, time, uuid
from flask import abort, request, send_file
from backend.biblioteca.catalog import Catalog
from backend.criacoes import ia, palco
from backend.dark import cortes, custos, gemini, graficos, material, montagem, receitas, roteiro
from backend.publicacao.agenda import lock as biblioteca

def install(app,base,pool):
    db=base/'dark.json'
    pasta=base/'dark' # roteiros salvos, livros de gasto sem projeto e prévias de gráfico
    store=Catalog(base)
    lock=threading.Lock()
    def ler():return store.load(db) if db.exists() else dict(receitas=[],historico={})
    def todas():return [*receitas.PRONTAS,*ler()['receitas']]
    def receita(id):return next((x for x in todas() if x['id']==id),None) or abort(404)
    def historico(id):return ler()['historico'].get(id,[])
    def feitos(id):return [f"{x['titulo']} ({x['tema']})" for x in historico(id)]
    def corpo():
        j=request.get_json(silent=True)
        return j if isinstance(j,dict) else abort(400)
    def frase(j,k,n,vazio=False):
        v=j.get(k)
        if vazio and v is None:return ''
        if not isinstance(v,str) or len(v)>n or not vazio and not re.search(r'\w',v):abort(400)
        return v.strip()
    def erro(e):return {'error':str(e)},400

    def formato(j):
        """Fechamento e número de partes, que mudam o pedido do roteiro."""
        cta,partes=j.get('cta','auto'),j.get('partes',1)
        if cta not in roteiro.CTAS or type(partes) is not int or not 1<=partes<=3:abort(400)
        if j.get('segundos') in roteiro.LONGOS:partes=1 # documentário se divide em capítulos
        return dict(cta=cta,partes=partes)

    def preparar(rec,tema,pesquisa,segundos,cta='auto',partes=1):
        """Pedido completo do roteiro, com fatos e uma estrutura que os últimos vídeos do canal não usaram."""
        usadas=list(dict.fromkeys(x.get('estrutura') for x in reversed(historico(rec['id']))))[:(len(rec['estruturas'])-1)]
        estrutura=random.choice([e for e in rec['estruturas'] if e not in usadas] or rec['estruturas'])
        fontes=roteiro.fatos(pesquisa or tema) if rec['fatos'] else []
        if rec['fatos'] and not fontes:raise ValueError('Não achei fatos sobre este tema na Wikipédia. Preencha o assunto da pesquisa com o nome do artigo, em português | em inglês.')
        texto=roteiro.pedido_documentario(rec,tema,segundos,estrutura,fontes,feitos(rec['id']),cta) if segundos in roteiro.LONGOS else roteiro.pedido_roteiro(rec,tema,segundos,estrutura,fontes,feitos(rec['id']),cta,partes)
        return dict(pedido=texto,estrutura=estrutura,fontes=[[t,u] for t,u,_ in fontes])

    def conta(j):
        """Livro de gasto do roteiro, que existe antes do projeto. A tela guarda o número e o devolve ao gerar."""
        v=j.get('conta')
        if v is None:return None
        if not isinstance(v,str) or not re.fullmatch('[a-f0-9]{32}',v):abort(400)
        return pasta/'contas'/v

    def limite(j):
        v=j.get('limite')
        if v is None:return None
        if type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=1000:raise ValueError('O limite de gasto vai de 0 a 1.000 dólares.')
        return v

    def escrever(ped,livro=None):
        assunto=ped.get('pesquisa')
        if not assunto and ped['receita']['fatos']:
            # Tema digitado raramente é o nome do artigo.
            assunto=str(roteiro.json_de(gemini.escrever(gemini.chave(base),'Qual artigo da Wikipédia trata deste assunto? '+ped['tema']+'\nResponda só JSON: {"artigo":"título em português | título em inglês"}',livro,'pesquisa')).get('artigo') or '')[:200]
        x=preparar(ped['receita'],ped['tema'],assunto,ped['segundos'],ped.get('cta','auto'),ped.get('partes',1))
        return dict(partes=roteiro.ler_partes(roteiro.json_de(gemini.escrever(gemini.chave(base),x['pedido'],livro))),estrutura=x['estrutura'],fontes=x['fontes'])

    def seriar(partes):
        """Numera o título da parte 2 em diante. O da primeira não avisa que há continuação."""
        n=len(partes);out=[]
        for k,r in enumerate(partes,1):
            if k>1 and f'parte {k}' not in r['titulo'].lower():r=dict(r,titulo=f"{r['titulo'][:88]} | Parte {k}")
            out.append(dict(roteiro=r,parte=k,total=n))
        return out

    def em_lote(ped,livro=None):
        """Escreve já na fila: a primeira parte segue neste trabalho e as outras entram atrás."""
        x=escrever(ped,livro);primeira,*outras=seriar(x.pop('partes'))
        for r in outras:enfileirar(dict(ped,**{**x,**r}))
        return dict(x,**primeira)

    def anotar(ped):
        with lock:
            d=ler();lista=d['historico'].setdefault(ped['receita']['id'],[])
            lista.append(dict(tema=ped['tema'],titulo=ped['roteiro']['titulo'],estrutura=ped.get('estrutura') or ''))
            del lista[:-200]
            store.save(db,d)

    def opcoes(j,id):
        voz,imagens,segundos=j.get('voz'),j.get('imagens'),j.get('segundos')
        if voz not in ('gemini',*montagem.VOZES) or imagens not in ('aberto','misto','ia') or segundos not in (*roteiro.CURTOS,*roteiro.LONGOS) or type(j.get('trilha')) is not bool or j.get('tela','vertical') not in montagem.TELAS or type(j.get('revisar',False)) is not bool:abort(400)
        if voz=='gemini' and not gemini.chave(base):raise ValueError('Informe a chave do Gemini ou escolha outra voz.')
        if voz=='local' and not (palco.base/'voz/Scripts/python.exe').is_file():raise ValueError('Instale Animação e vozes em Ajustes ou escolha outra voz.')
        if imagens!='aberto' and material.preco(base) is None:raise ValueError('Informe a chave do Gemini ou da fal para gerar imagens, ou use só o acervo aberto.')
        return dict(voz=voz,imagens=imagens,segundos=segundos,trilha=j['trilha'],tela=j.get('tela','vertical'),revisar=j.get('revisar',False),visual=roteiro.ler_visual(j.get('visual')),limite=limite(j))

    def referencias(j):
        """JPEGs que a tela já reduziu."""
        lista=j.get('referencias') or []
        if not isinstance(lista,list) or len(lista)>3:abort(400)
        try:out=[base64.b64decode(x,validate=True) for x in lista]
        except (TypeError,ValueError):abort(400)
        if any(not x.startswith(b'\xff\xd8\xff') or len(x)>2_000_000 for x in out):raise ValueError('Use imagens de referência em JPG, PNG ou WebP.')
        return out

    def estimar(ped,fotos=()):
        """Gasto máximo em dólares. Sem roteiro ainda, supõe o número de cenas pela duração."""
        rot=ped.get('roteiro');longo=ped['segundos'] in roteiro.LONGOS
        cenas=sum(not c.get('grafico') for c in rot['cenas']) if rot else round(ped['segundos']/(6 if longo else 4))
        segundos=sum(len(c['fala'].split()) for c in montagem.falas(rot))/roteiro.PALAVRAS if rot else ped['segundos']
        return round((0 if ped['imagens']=='aberto' else cenas*(material.preco(base,bool(fotos)) or 0))+(segundos*gemini.voz_por_segundo() if ped['voz']=='gemini' else 0)+(0 if rot else gemini.RESERVA_TEXTO),4)

    def cabe(ped,fotos=(),gasto=0):
        total=estimar(ped,fotos)+gasto
        if ped['limite'] is not None and total>ped['limite']+1e-9:raise ValueError(f"O gasto estimado, US$ {total:.2f}, passa do limite de US$ {ped['limite']:.2f}. Aumente o limite ou use mais fotos livres.")

    def enfileirar(ped,fotos=(),itens=()):
        p=base/'projetos'/uuid.uuid4().hex
        p.mkdir()
        for n,x in enumerate(fotos):(p/f'referencia{n}.jpg').write_bytes(x)
        custos.mudar(p,limite=ped.get('limite'),estimativa=round(estimar(ped,fotos)+sum(x['custo'] for x in itens),4),itens=list(itens))
        (p/'dark.json').write_text(json.dumps(ped,ensure_ascii=False,indent=1),encoding='utf8')
        titulo=ped['roteiro']['titulo'] if ped.get('roteiro') else ped['tema']
        # Mesmo formato dos episódios: biblioteca, capa e publicação já sabem ler.
        store.save(p/'roteiro.json',dict(titulo=titulo,nicho='chill',script=titulo,mode='narrator',dark=True))
        (p/'nome').write_text(titulo,encoding='utf8')
        (p/'estado').write_text('Na fila',encoding='utf8')
        pool.submit(montagem.produzir,p,base,em_lote,anotar)
        return p.name

    @app.get('/api/dark')
    def dark():
        d=ler();preco=material.preco(base)
        return dict(receitas=[dict(x,propria=x in d['receitas'],feitos=len(d['historico'].get(x['id'],[]))) for x in todas()],gemini=bool(gemini.chave(base)),
            fal=ia.arquivo(base).exists(),preco=preco,precoReferencia=material.preco(base,True),precoVoz=gemini.voz_por_segundo(),rascunhos=rascunhos(),vozes=[dict(value=k,label=v[1]) for k,v in montagem.VOZES.items() if k!='local' or (palco.base/'voz/Scripts/python.exe').is_file()])

    @app.post('/api/dark/chave')
    def salvar_chave():
        key=frase(corpo(),'key',500,True)
        if key:
            if not re.fullmatch(r'[\x21-\x7e]+',key):return {'error':'Essa chave tem caracteres inválidos. Copie de novo.'},400
            # Só consulta o modelo: confirma a chave sem gastar cota.
            try:gemini.chamar(key,gemini.TEXTO[0],None,20)
            except gemini.Recusa as e:return erro(e)
        gemini.guardar(base,key)
        return dark()

    @app.post('/api/dark/temas')
    def temas():
        j=corpo();rec=receita(j.get('receita'))
        try:x=roteiro.json_de(gemini.escrever(gemini.chave(base),roteiro.pedido_temas(rec,10,frase(j,'foco',300,True),feitos(rec['id'])),conta(j),'temas')).get('temas')
        except (gemini.Recusa,ValueError) as e:return erro(e)
        lista=[{k:str(t.get(k) or '')[:200] for k in ('tema','gancho','pesquisa')} for t in x if isinstance(t,dict) and t.get('tema')] if isinstance(x,list) else []
        return dict(temas=lista[:12]) if lista else ({'error':'A IA não trouxe temas. Tente de novo.'},502)

    @app.post('/api/dark/roteiro')
    def escrever_roteiro():
        """`modo`: ia escreve; pedido devolve o texto para usar em outra IA; colar lê a resposta dela."""
        j=corpo();rec=receita(j.get('receita'))
        try:
            if j.get('modo')=='colar':return dict(partes=roteiro.ler_partes(roteiro.json_de(frase(j,'resposta',250000))))
            if j.get('segundos') not in (*roteiro.CURTOS,*roteiro.LONGOS):abort(400)
            livro=conta(j)
            if livro:custos.mudar(livro,limite=limite(j))
            ped=dict(receita=rec,tema=frase(j,'tema',200),pesquisa=frase(j,'pesquisa',200,True),segundos=j['segundos'],**formato(j))
            return preparar(rec,ped['tema'],ped['pesquisa'],ped['segundos'],ped['cta'],ped['partes']) if j.get('modo')=='pedido' else escrever(ped,livro)
        except (gemini.Recusa,ValueError) as e:return erro(e)

    @app.post('/api/dark/gerar')
    def gerar():
        j=corpo();rec=receita(j.get('receita'))
        fontes=j.get('fontes') or []
        if not isinstance(fontes,list) or any(not isinstance(f,list) or len(f)!=2 or not all(isinstance(v,str) and len(v)<500 for v in f) for f in fontes[:6]):abort(400)
        try:
            ped=dict(opcoes(j,rec['id']),receita=rec,tema=frase(j,'tema',200),estrutura=frase(j,'estrutura',600,True),fontes=fontes[:6])
            partes=seriar(roteiro.ler_partes(dict(partes=j.get('partes')),True));fotos=referencias(j);livro=conta(j)
            itens=custos.ler(livro)['itens'] if livro else []
            # O roteiro foi um só: o custo dele entra no primeiro vídeo.
            for n,r in enumerate(partes):cabe(dict(ped,**r),fotos,0 if n else sum(x['custo'] for x in itens))
        except ValueError as e:return erro(e)
        ids=[enfileirar(dict(ped,**r),fotos,() if n else itens) for n,r in enumerate(partes)]
        if livro:shutil.rmtree(livro,ignore_errors=True)
        return dict(ids=ids)

    @app.post('/api/dark/lote')
    def lote():
        j=corpo();rec=receita(j.get('receita'));lista=j.get('temas')
        if not isinstance(lista,list) or not 1<=len(lista)<=12 or any(not isinstance(t,dict) for t in lista):abort(400)
        if not gemini.chave(base):return {'error':'A produção em lote precisa da chave do Gemini para escrever os roteiros.'},400
        try:op=dict(opcoes(j,rec['id']),**formato(j));fotos=referencias(j);cabe(op,fotos)
        except ValueError as e:return erro(e)
        return dict(ids=[enfileirar(x,fotos) for x in [dict(op,receita=rec,tema=frase(t,'tema',200),pesquisa=frase(t,'pesquisa',200,True)) for t in lista]])

    @app.post('/api/dark/skill')
    def guardar_skill():
        """Recebe a skill pronta em JSON ou, com `ideia`, pede à IA que crie uma."""
        j=corpo()
        try:nova=receitas.validar(roteiro.json_de(gemini.escrever(gemini.chave(base),roteiro.pedido_receita(frase(j,'ideia',1000)))) if j.get('ideia') else roteiro.json_de(frase(j,'skill',30000)))
        except (gemini.Recusa,ValueError) as e:return erro(e)
        with lock:
            d=ler()
            if len(d['receitas'])>=100:return {'error':'Limite de 100 skills próprias. Apague alguma.'},400
            nova['id']=uuid.uuid4().hex
            d['receitas'].append(nova);store.save(db,d)
        return dict(id=nova['id'])

    @app.post('/api/dark/skill/<id>/apagar')
    def apagar_skill(id):
        with lock:
            d=ler()
            if not any(x['id']==id for x in d['receitas']):return {'error':'As skills que vêm com o Studio não podem ser apagadas.'},400
            d['receitas']=[x for x in d['receitas'] if x['id']!=id];d['historico'].pop(id,None)
            store.save(db,d)
        return {'ok':True}

    def rascunhos():
        out=[]
        for f in (pasta/'rascunhos').glob('*.json'):
            try:x=json.loads(f.read_text(encoding='utf8'))
            except (OSError,ValueError):continue # um arquivo ruim não esconde os outros
            out.append(dict(id=f.stem,titulo=x['titulo'],data=x['data']))
        return sorted(out,key=lambda x:x['data'],reverse=True)

    def rascunho(id):
        f=pasta/'rascunhos'/(id+'.json')
        if not re.fullmatch('[a-f0-9]{32}',id) or not f.is_file():abort(404)
        return f

    @app.post('/api/dark/rascunho')
    def salvar_rascunho():
        """Guarda o que está na tela. O roteiro passa pela mesma leitura; capítulo incompleto pode ser salvo."""
        j=corpo();dados=j.get('dados')
        if not isinstance(dados,dict):abort(400)
        try:partes=roteiro.ler_partes(dict(partes=dados.get('partes')))
        except ValueError as e:return erro(e)
        id=j.get('id') or uuid.uuid4().hex
        if j.get('id'):rascunho(id)
        (pasta/'rascunhos').mkdir(parents=True,exist_ok=True)
        montagem.salvar(pasta/'rascunhos',id+'.json',dict(titulo=partes[0]['titulo'],data=time.time(),dados=dict(dados,partes=partes)))
        return dict(id=id)

    @app.get('/api/dark/rascunho/<id>')
    def abrir_rascunho(id):return json.loads(rascunho(id).read_text(encoding='utf8'))['dados']

    @app.post('/api/dark/rascunho/<id>/apagar')
    def apagar_rascunho(id):
        rascunho(id).unlink()
        return {'ok':True}

    @app.post('/api/dark/grafico')
    def previa_grafico():
        """Desenha o gráfico nas duas telas, para conferir se dá para ler antes de gerar."""
        j=corpo();rec=receita(j.get('receita'));g=graficos.ler(j.get('grafico'))
        if not g:return {'error':'Complete o gráfico: de 2 a 5 itens com texto e, nas barras, um valor em cada.'},400
        d=pasta/'previas';d.mkdir(parents=True,exist_ok=True)
        for f in sorted(d.glob('*.jpg'),key=lambda f:f.stat().st_mtime)[:-40]:f.unlink(missing_ok=True)
        v=uuid.uuid4().hex
        for nome,tela in montagem.TELAS.items():montagem.foto_grafico(d,rec,tela,g,f'{v}-{nome}.jpg')
        return dict(versao=v)

    @app.get('/midia/dark/grafico/<uuid>/<any(vertical,horizontal):tela>')
    def ver_grafico(uuid,tela):
        f=pasta/'previas'/f'{uuid}-{tela}.jpg'
        if not re.fullmatch('[a-f0-9]{32}',uuid) or not f.is_file():abort(404)
        return send_file(f,max_age=0)

    def projeto(id):
        p=base/'projetos'/id
        if not re.fullmatch('[a-f0-9]{32}',id) or not (p/'dark.json').is_file():abort(404)
        return p

    def parado(p):
        """Estado de um projeto que pode receber trabalho, com as cenas guardadas."""
        s=(p/'estado').read_text(encoding='utf8')
        if s not in ('Pronto','Erro','Interrompido',montagem.ESPERA):raise ValueError('Este vídeo ainda está em processamento.')
        ped,m=montagem.carregar(p)
        if not m:raise ValueError('Este vídeo não tem as cenas guardadas. Gere de novo.')
        return s,ped,m

    def mandar(p,nome,volta,fazer):
        (p/'estado').write_text(nome,encoding='utf8')
        pool.submit(montagem.tarefa,p,volta,fazer)
        return {'ok':True}

    @app.get('/api/dark/projeto/<id>')
    def ver_projeto(id):
        p=projeto(id);ped,m=montagem.carregar(p);livro=custos.ler(p);out=dict(tela=ped.get('tela','vertical'),custos=livro,ia=material.preco(base,any(p.glob('referencia*.jpg'))),capitulos=[],cenas=[],frases=[],sugestoes=[],aviso='',cortes={},sujo=False,pronto=(p/'saida/clips/video.mp4').is_file())
        if not m:return out
        rot=ped['roteiro'];cenas=montagem.falas(rot);inicio=montagem.inicios(cenas,m['ditas'])
        out.update(sujo=bool(m.get('sujo')),capitulos=montagem.trechos_capitulos(rot,inicio,m['fim']),
            cenas=[dict({k:c.get(k) for k in ('fala','capitulo','busca','imagem','grafico')},i=i,inicio=inicio[i],imagens=[{k:x.get(k) for k in ('arquivo','gerada','enquadro')} for x in m['imagens'][i]]) for i,c in enumerate(cenas) if not c.get('cta')])
        if out['tela']=='horizontal' and m['fim']>cortes.MAXIMO:
            out['sugestoes'],out['aviso']=cortes.sugerir(cenas,m['ditas'],m['fim'],rot.get('capitulos') or [])
            out['frases']=[{k:f[k] for k in ('inicio','fim','texto','cena')} for f in cortes.frases(cenas,m['ditas'],m['fim'])]
        if (p/'cortes.json').exists():out['cortes']=json.loads((p/'cortes.json').read_text(encoding='utf8'))
        return out

    @app.get('/midia/dark/<id>/<arquivo>')
    def ver_cena(id,arquivo):
        f=projeto(id)/'cenas'/('mini_'+arquivo)
        if not re.fullmatch(r'c\d+_\w+\.jpg',arquivo) or not f.is_file():abort(404)
        return send_file(f,max_age=0)

    @app.post('/api/dark/projeto/<id>/limite')
    def mudar_limite(id):
        p=projeto(id)
        try:custos.mudar(p,limite=limite(corpo()))
        except ValueError as e:return erro(e)
        return {'ok':True}

    @app.post('/api/dark/projeto/<id>/cena')
    def refazer_cena(id):
        p=projeto(id);j=corpo()
        with biblioteca:
            try:
                volta,ped,m=parado(p);i=j.get('i');lista=ped['roteiro']['cenas']
                if type(i) is not int or not 0<=i<len(lista) or j.get('modo') not in ('ia','foto'):abort(400)
                if j['modo']=='ia' and not lista[i].get('grafico') and material.preco(base) is None:raise ValueError('Informe a chave do Gemini ou da fal para gerar imagens.')
                g=graficos.ler(j.get('grafico')) if lista[i].get('grafico') else None
                if lista[i].get('grafico') and not g:raise ValueError('Complete o gráfico: de 2 a 5 itens com texto e, nas barras, um valor em cada.')
                lista[i].update(imagem=frase(j,'imagem',700,True),busca=frase(j,'busca',160,True),**(dict(grafico=g) if g else {}))
            except ValueError as e:return erro(e)
            montagem.salvar(p,'dark.json',ped)
            return mandar(p,f'Refazendo cena {i+1}',volta,lambda p,state:montagem.refazer(p,base,i,j['modo'],state))

    @app.post('/api/dark/projeto/<id>/enquadro')
    def enquadrar(id):
        p=projeto(id);j=corpo();foco=j.get('foco')
        if j.get('modo') not in ('recorte','inteiro') or type(foco) not in (int,float) or not 0<=foco<=1:abort(400)
        with biblioteca:
            try:_,_,m=parado(p)
            except ValueError as e:return erro(e)
            x=next((x for lista in m['imagens'] for x in lista if x['arquivo']==j.get('arquivo')),None) or abort(404)
            x['enquadro']=dict(modo=j['modo'],foco=round(foco,3));montagem.salvar(p,'montagem.json',m)
        return {'ok':True}

    @app.post('/api/dark/projeto/<id>/montar')
    def montar_projeto(id):
        p=projeto(id)
        def fazer(p,state):
            montagem.montar(p,base,anotar,state)
            return 'Pronto'
        with biblioteca:
            try:volta=parado(p)[0]
            except ValueError as e:return erro(e)
            return mandar(p,'Na fila',volta,fazer)

    @app.post('/api/dark/projeto/<id>/cortes')
    def cortar_projeto(id):
        p=projeto(id)
        with biblioteca:
            try:
                volta,ped,m=parado(p)
                if ped.get('tela')!='horizontal':raise ValueError('Os cortes saem de vídeos em tela deitada.')
                if not (p/'saida/clips/video.mp4').is_file():raise ValueError('Monte o vídeo completo antes de cortar.')
                if m.get('sujo'):raise ValueError('Há cenas novas. Monte o vídeo de novo antes de cortar.')
                lista=cortes.conferir(corpo().get('trechos'),montagem.falas(ped['roteiro']),m['ditas'],m['fim'])
            except ValueError as e:return erro(e)
            return mandar(p,'Na fila',volta,lambda p,state:cortes.cortar(p,lista,state))
