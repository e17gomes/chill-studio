import json, uuid, sqlite3, hashlib, threading, os, re
from pathlib import Path
from datetime import datetime, timezone, timedelta
from contextlib import closing
from flask import request, abort, send_file
import win32crypt
from backend.biblioteca.catalog import Catalog
from backend.criacoes import palco, rapido
from backend.publicacao import acompanhar, publicar
from motor.roles import parts

tz=timezone(timedelta(hours=-3))
lock=threading.Lock()
nets=tuple(publicar.redes)
niches=('chill','animacoes','novelas')
def install(app,base,pool,clip):
    queue=base/'fila'
    keyfile=base/'buffer.dpapi'
    config=base/'canais.json'
    store=Catalog(base)
    load,save=store.load,store.save
    def contas():
        """[{id, nome, key}] de cada conta do Buffer. Antes o arquivo guardava só uma chave solta."""
        if keyfile.exists():
            raw=win32crypt.CryptUnprotectData(keyfile.read_bytes(),None,None,None,0)[1].decode()
            return json.loads(raw) if raw.startswith('[') else [dict(id='principal',nome='Buffer',key=raw)]
        k=os.environ.get('BUFFER_API_KEY','')
        return [dict(id='principal',nome='Buffer',key=k)] if k else []
    def guardar(lista):
        if not lista:return keyfile.unlink(missing_ok=True)
        # Troca de uma vez: uma gravação interrompida não pode levar todas as chaves.
        tmp=keyfile.with_name('buffer.novo.dpapi')
        tmp.write_bytes(win32crypt.CryptProtectData(json.dumps(lista).encode(),'Chill Studio',None,None,None,0))
        tmp.replace(keyfile)
    def dona(c,lista):
        # Canal salvo antes de haver várias contas é da primeira.
        return c.get('conta') or (lista[0]['id'] if lista else '')
    def token(c):
        lista=contas()
        return next((a['key'] for a in lista if a['id']==dona(c,lista)),'')
    def canais(k):
        """(conta no Buffer, nome, canais) que a chave alcança."""
        found=gql('query {account {id name organizations {id name}}}',k)['data']['account']
        channels=[]
        for org in found['organizations']:
            q='query {channels(input:{organizationId:'+json.dumps(org['id'])+'}){id name service metadata{... on PinterestMetadata{boards{serviceId name}}}}}'
            for c in gql(q,k)['data']['channels']:
                if c['service'].lower() in nets:
                    entry=dict(id=c['id'],org=org['id'],name=c['name'],service=c['service'].lower())
                    # Pinterest exige um board: cada um vira um destino.
                    channels+=[dict(entry,id=c['id']+'/'+b['serviceId'],name=c['name']+' · '+b['name'])
                               for b in (c.get('metadata') or {}).get('boards',[])] if entry['service']=='pinterest' else [entry]
        return found.get('id'),found.get('name'),channels
    def gql(q,k):
        return publicar.request('https://api.buffer.com',json.dumps({'query':q}).encode(),{'Content-Type':'application/json'},k)
    def settings(): return load(config) if config.exists() else {'channels':[],'map':{}}
    def draft(id):
        if Path(id).name!=id or ':' in id: abort(404)
        p=queue/(id+'.json')
        if not p.is_file(): abort(404)
        return p
    def media(j):
        p=(queue/j['arquivo']).resolve()
        if p.parent!=queue.resolve() or p.suffix.lower()!='.mp4' or not p.is_file():abort(404)
        return p
    @app.post('/episodio')
    def episode():
        j=request.get_json()
        lines=[s.strip() for s in j['script'].splitlines() if s.strip()]
        if not lines or len(lines)>100 or len(j['script'])>10000 or not 0<len(j['titulo'].strip())<=36:abort(400)
        voices=tuple(g+str(n) for g in 'FM' for n in range(1,6))
        if j.get('mode','auto') not in ('auto','dialogue','narrator') or j.get('voiceN','M2') not in voices: abort(400)
        if j.get('dupla') not in rapido.DUPLAS or j.get('visual','2d') not in rapido.VISUAIS: abort(400)
        if j.get('cenario','auto') not in ('auto',*rapido.LUGARES): abort(400)
        plan=j.get('scenePlan')
        if plan is not None and (not isinstance(plan,list) or len(plan)!=len(list(parts(j))) or any(x not in rapido.LUGARES for x in plan)): abort(400)
        if j.get('voiceA','F1') not in voices or j.get('voiceB','M4') not in voices: abort(400)
        if str(j.get('speed',1)) not in ('0.9','1','1.0','1.1'): abort(400)
        if any(not re.search(r'\w',text) for _,text,_ in parts(j)): abort(400)
        p=base/'projetos'/uuid.uuid4().hex
        p.mkdir()
        cast,places,scenes=rapido.montar(list(parts(j)),j['dupla'],j.get('cenario','auto'),plan)
        save(p/'roteiro.json',dict(titulo=j['titulo'],nicho='animacoes',script=j['script'],mode=j.get('mode','auto'),speed=j.get('speed',1),
            subs=True,visual=j.get('visual','2d'),elenco=cast,lugares=places,cenas=scenes))
        (p/'nome').write_text(j['titulo'],encoding='utf8')
        (p/'estado').write_text('Na fila')
        pool.submit(palco.render,p)
        return {'ok':True}
    @app.get('/api/agenda')
    def agenda():
        with lock:
            s,lista=settings(),contas()
            return dict(channels=[dict(c,conta=dona(c,lista)) for c in s['channels']],map=s['map'],
                contas=[dict(id=a['id'],nome=a['nome']) for a in lista],connected=bool(lista),items=[acompanhar.completar(base,dict(load(p),id=p.stem)) for p in sorted(queue.glob('*.json'))])
    @app.get('/previa/<id>')
    def preview(id):return send_file(media(load(draft(id))),conditional=True)
    @app.post('/conectar')
    def connect():
        """Com `key`, adiciona uma conta (ou troca a chave de `conta`). Sem chave, atualiza os canais de todas."""
        j=request.json
        k,nome,alvo=(str(j.get(x) or '').strip() for x in ('key','nome','conta'))
        if len(k)>1000 or len(nome)>40:abort(400)
        with lock:lista=contas()
        if alvo and not any(a['id']==alvo for a in lista):return {'error':'Esta conta não existe mais. Atualize a tela.'},404
        pedir=[dict(id=alvo,nome=nome,key=k)] if k else lista
        if not pedir:return {'error':'Informe a chave do Buffer.'},400
        achados,falhas=[],[]
        for a in pedir:
            try:achados.append((a,*canais(a['key'])))
            except Exception:falhas.append(a['nome'] or 'nova conta')
        if not achados:return {'error':'Não foi possível consultar os canais. Confira a chave e a conexão.'},400
        with lock:
            lista,s=contas(),settings()
            velhos=[dict(c,conta=dona(c,lista)) for c in s['channels']]
            for a,buffer,titulo,channels in achados:
                # A mesma chave, ou outra chave da mesma conta, atualiza em vez de duplicar.
                atual=next((x for x in lista if x['id']==a['id']),None) if a['id'] else \
                    next((x for x in lista if x['key']==a['key'] or buffer and x.get('buffer')==buffer),None)
                if a['id'] and not atual:continue # removida enquanto o Buffer respondia
                if not atual:
                    atual=dict(id=uuid.uuid4().hex if lista else 'principal',nome=(titulo or '')[:40] or f'Conta {len(lista)+1}')
                    lista.append(atual)
                if k:atual['key']=k
                if nome:atual['nome']=nome
                if buffer:atual['buffer']=buffer
                novos={c['id'] for c in channels}
                velhos=[c for c in velhos if c['conta']!=atual['id'] and c['id'] not in novos]+[dict(c,conta=atual['id']) for c in channels]
            guardar(lista)
            save(config,dict(channels=velhos,map={a:b for a,b in s['map'].items() if any(c['id']==b for c in velhos)}))
        return {'ok':True,'falhas':falhas}
    @app.post('/conta/<id>/remover')
    def disconnect(id):
        with lock:
            lista,s=contas(),settings()
            if not any(a['id']==id for a in lista):return {'error':'Esta conta não existe mais. Atualize a tela.'},404
            if not keyfile.exists():return {'error':'Esta conta vem da variável BUFFER_API_KEY do Windows. Remova por lá.'},400
            channels=[dict(c,conta=dona(c,lista)) for c in s['channels']]
            channels=[c for c in channels if c['conta']!=id]
            guardar([a for a in lista if a['id']!=id])
            save(config,dict(channels=channels,map={a:b for a,b in s['map'].items() if any(c['id']==b for c in channels)}))
        return {'ok':True}
    @app.post('/mapa')
    def mapping():
        with lock:
            s=settings()
            for key,val in request.json.items():
                if key not in [a+'-'+b for a in niches for b in nets] or not any(c['id']==val and key.endswith('-'+c['service']) for c in s['channels']):abort(400)
            s['map']=request.json
            save(config,s)
        return {'ok':True}
    @app.post('/api/agenda/conferir')
    def review():
        items=(request.get_json(silent=True) or {}).get('itens')
        if not isinstance(items,list) or not all(isinstance(x,dict) and isinstance(x.get('id'),str) and isinstance(x.get('canal'),str) for x in items):abort(400)
        with lock:
            keys=[(x['id'],(x['canal'],hashlib.sha256(media(load(draft(x['id']))).read_bytes()).hexdigest())) for x in items]
            with closing(sqlite3.connect(base/'fila.db')) as db:
                db.execute('create table if not exists posts (canal text, hash text, estado text, primary key(canal,hash))')
                sent={k for _,k in keys if db.execute('select 1 from posts where canal=? and hash=?',k).fetchone()}
        all_keys=[k for _,k in keys]
        return {'duplicados':[i for i,k in keys if k in sent or all_keys.count(k)>1]}
    @app.post('/post/<id>')
    def post(id):
        data=request.json
        with lock:
            path=draft(id)
            j=load(path)
            if j.get('status') in ('Agendado','Conferir','Enviando','Publicado') or j.get('aprovado'):return {'error':'Item já enviado ou reservado.'},409
            n=data['nicho']
            if n not in niches or j['rede'] not in nets or not 0<len(data['titulo'].strip())<=100 or len(data['texto'])>5000:abort(400)
            j.update(nicho=n,titulo=data['titulo'],texto=data['texto'],ia=bool(data['ia']),infantil=n=='animacoes' or bool(data['infantil']),quando=data['quando'])
            j['status']='Rascunho'
            if 'tagsAuto' in data:
                j.update(tagsAuto=bool(data['tagsAuto']),tagsGeridas=data.get('tagsGeridas',[]))
            save(path,j)
            if data.get('enviar') is not True:return {'ok':True}
            if j.get('formato')=='longo':return {'error':acompanhar.SEM_LONGO},400
            over=publicar.excess(j)
            if over:return {'error':f'O texto passa {over} caracteres do limite desta rede.'},400
            s=settings()
            channel=s['map'].get(n+'-'+j['rede'])
            c=next((x for x in s['channels'] if x['id']==channel and x['service']==j['rede']),None)
            k=token(c) if c else ''
            if not k or channel!=data.get('canal'):return {'error':'Conecte e confira a conta em Contas.'},400
            try:
                dt=datetime.strptime(j['quando'],'%Y-%m-%dT%H:%M').replace(tzinfo=tz)
                if dt<=datetime.now(tz)+timedelta(minutes=2):raise ValueError()
            except ValueError:return {'error':'Escolha um horário pelo menos 3 minutos à frente.'},400
            video=media(j)
            if not 0<video.stat().st_size<=100000000:return {'error':'O envio aceita MP4 de até 100 MB.'},400
            payload=video.read_bytes()
            key=(channel,hashlib.sha256(payload).hexdigest())
            with closing(sqlite3.connect(base/'fila.db')) as db:
                db.execute('create table if not exists posts (canal text, hash text, estado text, primary key(canal,hash))')
                try: db.execute("insert into posts values(?,?,'conferir')",key)
                except sqlite3.IntegrityError:return {'error':'Vídeo já enviado ou pendente de conferência nessa conta.'},409
                db.commit()
            j.update(status='Enviando',destino=c['name'],canal=channel,utc=dt.astimezone(timezone.utc).isoformat().replace('+00:00','Z'))
            save(path,j)
        attempted=False
        refusal=''
        try:
            asset=publicar.upload(payload,c['org'],k)
            attempted=True
            reply=gql(publicar.mutation(j,channel,asset),k)
            result=reply['data']['createPost']
            if result and result.get('message') and not result.get('post'):
                attempted=False
                refusal=result['message']
                raise ValueError()
            j['bufferId']=result['post']['id']
            if result['post'].get('dueAt'):j['confirmado']=result['post']['dueAt']
            j['status']='Agendado'
        except Exception:
            j['status']='Conferir' if attempted else 'Falha'
        with lock, closing(sqlite3.connect(base/'fila.db')) as db:
            if not attempted:db.execute('delete from posts where canal=? and hash=?',key)
            elif j.get('bufferId'):db.execute('update posts set estado=? where canal=? and hash=?',(j['bufferId'],*key))
            db.commit()
            save(path,j)
        if j['status']=='Conferir':return {'error':'Resposta incerta. Confira a fila no Buffer antes de reenviar.'},409
        if refusal:return {'error':'O Buffer recusou: '+refusal},400
        if j['status']=='Falha':return {'error':'Falha no envio. Verifique mídia, dados da postagem e limites do Buffer.'},400
        return {'ok':True}
    acompanhar.install(app,base,store,lock,draft,media,lambda c:token(c),gql,settings)
