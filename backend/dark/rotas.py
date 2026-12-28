"""Rotas do Canal dark."""
import json, random, re, threading, uuid
from flask import abort, request
from backend.biblioteca.catalog import Catalog
from backend.criacoes import ia, palco
from backend.dark import gemini, material, montagem, receitas, roteiro

def install(app,base,pool):
    db=base/'dark.json'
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
        return dict(cta=cta,partes=partes)

    def preparar(rec,tema,pesquisa,segundos,cta='auto',partes=1):
        """Pedido completo do roteiro, com fatos e uma estrutura que os últimos vídeos do canal não usaram."""
        usadas=list(dict.fromkeys(x.get('estrutura') for x in reversed(historico(rec['id']))))[:(len(rec['estruturas'])-1)]
        estrutura=random.choice([e for e in rec['estruturas'] if e not in usadas] or rec['estruturas'])
        fontes=roteiro.fatos(pesquisa or tema) if rec['fatos'] else []
        if rec['fatos'] and not fontes:raise ValueError('Não achei fatos sobre este tema na Wikipédia. Preencha o assunto da pesquisa com o nome do artigo, em português | em inglês.')
        return dict(pedido=roteiro.pedido_roteiro(rec,tema,segundos,estrutura,fontes,feitos(rec['id']),cta,partes),estrutura=estrutura,fontes=[[t,u] for t,u,_ in fontes])

    def escrever(ped):
        assunto=ped.get('pesquisa')
        if not assunto and ped['receita']['fatos']:
            # Tema digitado raramente é o nome do artigo.
            assunto=str(roteiro.json_de(gemini.escrever(gemini.chave(base),'Qual artigo da Wikipédia trata deste assunto? '+ped['tema']+'\nResponda só JSON: {"artigo":"título em português | título em inglês"}')).get('artigo') or '')[:200]
        x=preparar(ped['receita'],ped['tema'],assunto,ped['segundos'],ped.get('cta','auto'),ped.get('partes',1))
        return dict(partes=roteiro.ler_partes(roteiro.json_de(gemini.escrever(gemini.chave(base),x['pedido']))),estrutura=x['estrutura'],fontes=x['fontes'])

    def seriar(partes):
        """Numera o título da parte 2 em diante. O da primeira não avisa que há continuação."""
        n=len(partes);out=[]
        for k,r in enumerate(partes,1):
            if k>1 and f'parte {k}' not in r['titulo'].lower():r=dict(r,titulo=f"{r['titulo'][:88]} | Parte {k}")
            out.append(dict(roteiro=r,parte=k,total=n))
        return out

    def em_lote(ped):
        """Escreve já na fila: a primeira parte segue neste trabalho e as outras entram atrás."""
        x=escrever(ped);primeira,*outras=seriar(x.pop('partes'))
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
        if voz not in ('gemini',*montagem.VOZES) or imagens not in ('aberto','misto','ia') or segundos not in (30,45,60,90) or type(j.get('trilha')) is not bool:abort(400)
        if voz=='gemini' and not gemini.chave(base):raise ValueError('Informe a chave do Gemini ou escolha outra voz.')
        if voz=='local' and not (palco.base/'voz/Scripts/python.exe').is_file():raise ValueError('Instale Animação e vozes em Ajustes ou escolha outra voz.')
        if imagens!='aberto' and material.preco(base) is None:raise ValueError('Informe a chave do Gemini ou da fal para gerar imagens, ou use só o acervo aberto.')
        return dict(voz=voz,imagens=imagens,segundos=segundos,trilha=j['trilha'])

    def enfileirar(ped):
        p=base/'projetos'/uuid.uuid4().hex
        p.mkdir()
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
            fal=ia.arquivo(base).exists(),preco=preco,vozes=[dict(value=k,label=v[1]) for k,v in montagem.VOZES.items() if k!='local' or (palco.base/'voz/Scripts/python.exe').is_file()])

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
        try:x=roteiro.json_de(gemini.escrever(gemini.chave(base),roteiro.pedido_temas(rec,10,frase(j,'foco',300,True),feitos(rec['id'])))).get('temas')
        except (gemini.Recusa,ValueError) as e:return erro(e)
        lista=[{k:str(t.get(k) or '')[:200] for k in ('tema','gancho','pesquisa')} for t in x if isinstance(t,dict) and t.get('tema')] if isinstance(x,list) else []
        return dict(temas=lista[:12]) if lista else ({'error':'A IA não trouxe temas. Tente de novo.'},502)

    @app.post('/api/dark/roteiro')
    def escrever_roteiro():
        """`modo`: ia escreve; pedido devolve o texto para usar em outra IA; colar lê a resposta dela."""
        j=corpo();rec=receita(j.get('receita'))
        try:
            if j.get('modo')=='colar':return dict(partes=roteiro.ler_partes(roteiro.json_de(frase(j,'resposta',60000))))
            if j.get('segundos') not in (30,45,60,90):abort(400)
            ped=dict(receita=rec,tema=frase(j,'tema',200),pesquisa=frase(j,'pesquisa',200,True),segundos=j['segundos'],**formato(j))
            return preparar(rec,ped['tema'],ped['pesquisa'],ped['segundos'],ped['cta'],ped['partes']) if j.get('modo')=='pedido' else escrever(ped)
        except (gemini.Recusa,ValueError) as e:return erro(e)

    @app.post('/api/dark/gerar')
    def gerar():
        j=corpo();rec=receita(j.get('receita'))
        fontes=j.get('fontes') or []
        if not isinstance(fontes,list) or any(not isinstance(f,list) or len(f)!=2 or not all(isinstance(v,str) and len(v)<500 for v in f) for f in fontes[:6]):abort(400)
        try:ped=dict(opcoes(j,rec['id']),receita=rec,tema=frase(j,'tema',200),estrutura=frase(j,'estrutura',600,True),fontes=fontes[:6]);partes=roteiro.ler_partes(dict(partes=j.get('partes')))
        except ValueError as e:return erro(e)
        return dict(ids=[enfileirar(dict(ped,**r)) for r in seriar(partes)])

    @app.post('/api/dark/lote')
    def lote():
        j=corpo();rec=receita(j.get('receita'));lista=j.get('temas')
        if not isinstance(lista,list) or not 1<=len(lista)<=12 or any(not isinstance(t,dict) for t in lista):abort(400)
        if not gemini.chave(base):return {'error':'A produção em lote precisa da chave do Gemini para escrever os roteiros.'},400
        try:op=dict(opcoes(j,rec['id']),**formato(j))
        except ValueError as e:return erro(e)
        return dict(ids=[enfileirar(x) for x in [dict(op,receita=rec,tema=frase(t,'tema',200),pesquisa=frase(t,'pesquisa',200,True)) for t in lista]])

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
