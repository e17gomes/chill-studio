"""Depois do rascunho: vídeo longo por envio manual, vínculo do Short com o vídeo completo e desempenho."""
import json, math, re, uuid, zipfile
from datetime import datetime, timedelta, timezone
from flask import abort, request, send_file

# support.buffer.com/articles/troubleshooting-video-uploads-in-buffer-LK0CldlFNB, dez/2026
SEM_LONGO='O Buffer só publica Shorts no YouTube: em pé e com até 3 minutos. Use o pacote para envio manual.'
JANELAS={'24h':timedelta(hours=24),'7d':timedelta(days=7)}
FOLGA={'24h':timedelta(hours=48),'7d':timedelta(days=9)} # o Buffer só informa o total de agora
METRICAS=dict(views=1e12,duracao=43200,retencao=1000,conversoes=1e12) # Short em laço passa de 100% de retenção
BRASILIA=timezone(timedelta(hours=-3))

def video_id(s):
    """Código do vídeo a partir do endereço do YouTube ou do Studio, ou dele mesmo."""
    m=re.fullmatch(r'(?:https?://)?(?:(?:www\.|m\.)?youtube\.com/(?:watch\?(?:[^#\s]*&)?v=|shorts/|live/)|youtu\.be/|studio\.youtube\.com/video/)([\w-]{11})(?:[/?&#]\S*)?',s.strip()) or re.fullmatch(r'([\w-]{11})',s.strip())
    return m[1] if m else None

def ficha(base,projeto):return base/'projetos'/projeto/'youtube.json'

def completar(base,j):
    """Junta ao rascunho o vídeo completo, que pode ter sido publicado depois do corte."""
    if j.get('pai') and not j.get('paiId'):
        try:j['paiId']=json.loads(ficha(base,j['pai']).read_text(encoding='utf8'))['id']
        except (OSError,ValueError,KeyError):pass
    return j

def install(app,base,store,lock,draft,media,token,gql,settings):
    load,save=store.load,store.save
    queue=base/'fila'

    def corpo():
        j=request.get_json(silent=True)
        return j if isinstance(j,dict) and isinstance(j.get('id'),str) else abort(400)

    def lembrar(projeto,video):
        """O código fica no projeto e nos rascunhos, para sobreviver se um dos dois sair."""
        if ficha(base,projeto).parent.is_dir():ficha(base,projeto).write_text(json.dumps(dict(id=video)),encoding='utf8')
        for p in queue.glob('*.json'):
            j=load(p)
            if j.get('pai')!=projeto or j.get('paiId')==video or j.get('status')=='Enviando':continue
            # Outro vídeo completo desfaz a confirmação anterior.
            j.update(paiId=video,vinculo='Pendente');save(p,j)

    @app.get('/midia/pacote/<id>')
    def pacote(id):
        """ZIP com tudo para publicar à mão no YouTube Studio."""
        with lock:j=load(draft(id));video=media(j)
        capas=sorted((base/'projetos'/id[:32]/'capas'/video.stem[33:]).glob('*-capa.*')) if re.match('[a-f0-9]{32}-',id) else []
        quando=j.get('quando','').replace('T',' às ')
        texto=f"""TÍTULO
{j['titulo']}

DESCRIÇÃO
{j['texto']}

QUANDO
{quando+' (horário de Brasília, UTC-3)' if quando else 'Escolha no YouTube Studio.'}

NO YOUTUBE STUDIO (https://studio.youtube.com)
1. Criar > Enviar vídeos e escolha video.mp4.
2. Cole o título e a descrição acima.
3. {'Envie a miniatura deste pacote.' if capas else 'Miniatura: exporte uma em Meus vídeos > Editar capa.'}
4. Público: {'É conteúdo para crianças.' if j.get('infantil') else 'Não é conteúdo para crianças.'}
5. Conteúdo alterado ou gerado por IA: {'Sim.' if j.get('ia') else 'Não.'}
6. Em Visibilidade, escolha Programar.
7. Copie o link do vídeo e registre em Publicar, no Chill Studio.
"""
        for velho in queue.glob('pacote-*.zip'):velho.unlink(missing_ok=True)
        out=queue/f'pacote-{uuid.uuid4().hex[:8]}.zip'
        with zipfile.ZipFile(out,'w',zipfile.ZIP_STORED) as z: # vídeo não comprime
            z.write(video,'video.mp4');z.writestr('publicacao.txt',texto.replace('\n','\r\n').encode('utf-8-sig'))
            for c in capas[:2]:z.write(c,'miniatura'+c.suffix)
        r=send_file(out,as_attachment=True,max_age=0);r.call_on_close(lambda:out.unlink(missing_ok=True))
        return r

    @app.post('/api/agenda/publicado')
    def publicado():
        """Registra o vídeo longo que a pessoa enviou pelo YouTube Studio."""
        data=corpo();video=video_id(str(data.get('url') or ''))
        if not video:return {'error':'Cole o link do vídeo no YouTube ou o código de 11 letras.'},400
        try:dt=datetime.strptime(str(data.get('quando')),'%Y-%m-%dT%H:%M').replace(tzinfo=BRASILIA)
        except ValueError:return {'error':'Informe a data e a hora da publicação.'},400
        with lock:
            path=draft(data['id']);j=load(path)
            if j.get('formato')!='longo':return {'error':'Este rascunho é enviado pelo Buffer.'},400
            if any(p!=path and load(p).get('youtubeId')==video for p in queue.glob('*.json')):return {'error':'Este link já está em outra publicação.'},409
            j.update(status='Publicado',youtubeId=video,destino='YouTube · envio manual',quando=data['quando'],utc=dt.astimezone(timezone.utc).isoformat().replace('+00:00','Z'))
            save(path,j)
            if re.match('[a-f0-9]{32}-',path.stem):lembrar(path.stem[:32],video)
        return {'ok':True}

    @app.post('/api/agenda/vinculo')
    def vinculo():
        """O YouTube não tem API para vídeo relacionado: a pessoa associa no Studio e confirma aqui."""
        data=corpo()
        if type(data.get('confirmado')) is not bool:abort(400)
        with lock:
            path=draft(data['id']);j=completar(base,load(path))
            if not j.get('pai'):abort(400)
            if j.get('status')=='Enviando':return {'error':'Aguarde o envio terminar.'},409
            if data.get('url'):
                video=video_id(str(data['url']))
                if not video:return {'error':'Cole o link do vídeo completo no YouTube.'},400
                lembrar(j['pai'],video);j=load(path)
            if data['confirmado'] and not j.get('paiId'):return {'error':'Informe primeiro o link do vídeo completo.'},400
            j['vinculo']='Confirmado' if data['confirmado'] else 'Pendente';save(path,j)
        return {'ok':True}

    def aberta(j,janela):
        """Tempo desde a publicação, ou o motivo de ainda não haver número."""
        if janela not in JANELAS:abort(400)
        if j.get('status') not in ('Agendado','Publicado') or not j.get('utc'):raise ValueError('Registre o desempenho depois de publicar.')
        idade=datetime.now(timezone.utc)-datetime.fromisoformat(j['utc'].replace('Z','+00:00'))
        if idade<JANELAS[janela]:raise ValueError('Esta publicação ainda não completou '+('24 horas.' if janela=='24h' else '7 dias.'))
        return idade

    def guardar(id,janela,valores,fonte):
        path=draft(id);j=load(path)
        j.setdefault('metricas',{})[janela]=dict(valores,fonte=fonte,em=datetime.now(timezone.utc).isoformat(timespec='seconds'));save(path,j)

    @app.post('/api/agenda/metricas')
    def metricas():
        """Números digitados. Campo ausente ou null é dado indisponível, que não é zero."""
        data=corpo();v=data.get('valores')
        if not isinstance(v,dict):abort(400)
        for k,maximo in METRICAS.items():
            x=v.get(k)
            if x is not None and (type(x) not in (int,float) or not math.isfinite(x) or not 0<=x<=maximo):return {'error':'Confira os números: use só valores a partir de zero.'},400
        with lock:
            try:aberta(load(draft(data['id'])),data.get('janela'))
            except ValueError as e:return {'error':str(e)},400
            guardar(data['id'],data['janela'],{k:v.get(k) for k in METRICAS},'manual')
        return {'ok':True}

    @app.post('/api/agenda/metricas/buscar')
    def buscar():
        data=corpo();janela=data.get('janela')
        with lock:
            j=load(draft(data['id']))
            try:idade=aberta(j,janela)
            except ValueError as e:return {'error':str(e)},400
            s=settings();canal=j.get('canal') or s['map'].get(j['nicho']+'-'+j['rede']);c=next((x for x in s['channels'] if x['id']==canal),None);k=token(c) if c else ''
        if not j.get('bufferId') or not k:return {'error':'Só publicações feitas pelo Buffer têm busca automática. Digite os números.'},400
        if idade>FOLGA[janela]:return {'error':'O Buffer só informa o total de hoje, que já passou desta janela. Digite os números da própria rede.'},400
        try:post=gql('query {post(input:{id:'+json.dumps(j['bufferId'])+'}){metrics{type value unit} metricsUpdatedAt}}',k)['data']['post']
        except Exception:return {'error':'O Buffer não devolveu os números. A chave precisa ser pessoal, com acesso a métricas.'},400
        # A API devolve 0 também para o que a rede não informou, então 0 vira indisponível.
        x={m['type']:m['value'] for m in post.get('metrics') or [] if m.get('value')}
        antes=(j.get('metricas') or {}).get(janela) or {}
        novos=dict(views=x.get('views'),duracao=x.get('averageTimeWatched'),retencao=None,conversoes=None)
        if all(v is None for v in novos.values()):return {'error':'O Buffer ainda não tem números desta publicação. Tente mais tarde ou digite.'},400
        with lock:guardar(data['id'],janela,{k:novos[k] if novos[k] is not None else antes.get(k) for k in METRICAS},'Buffer')
        return {'ok':True}
