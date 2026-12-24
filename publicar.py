from contextlib import closing
import base64, hashlib, json, os, sqlite3, sys
from pathlib import Path
from datetime import datetime, timezone
from urllib.request import Request, urlopen

root = Path(__file__).resolve().parent
def request(url, data, headers, token=None):
    headers['Authorization']='Bearer '+(token or os.environ['BUFFER_API_KEY'])
    with urlopen(Request(url,data,headers),timeout=180) as res:
        return json.load(res)

def upload(data, org, token=None):
    enc=lambda s:base64.b64encode(s.encode()).decode()
    asset=request('https://uploads.buffer.com/uploads',data,{
        'Content-Type':'application/offset+octet-stream','Tus-Resumable':'1.0.0',
        'Upload-Length':str(len(data)),
        'Upload-Metadata':'filename '+enc('video.mp4')+',organizationId '+enc(org)},token)
    return asset['id']

def mutation(job, channel, asset):
    net=job['rede']
    ai=json.dumps(job['ia'])
    caption=job['texto']
    if net=='tiktok' and not caption.lstrip().startswith(job['titulo']):
        caption=(job['titulo']+'\n\n'+caption).strip()
    meta='tiktok:{isAiGenerated:'+ai+'}'
    if net=='youtube':
        meta='youtube:{type:short categoryId:"24" title:'+json.dumps(job['titulo'],ensure_ascii=False)+' madeForKids:'+json.dumps(job['infantil'])+' isAiGenerated:'+ai+'}'
    return '''mutation {createPost(input:{channelId:%s text:%s schedulingType:automatic
      mode:customScheduled dueAt:%s assets:[{video:{id:%s}}] metadata:{%s}}){
      ... on PostActionSuccess {post{id dueAt}} ... on MutationError {message}}}''' % (
        json.dumps(channel),json.dumps(caption,ensure_ascii=False),json.dumps(job['utc']),json.dumps(asset),meta)

def run(path, live=False):
    cfg=json.loads((root/'contas.json').read_text(encoding='utf-8-sig'))
    with closing(sqlite3.connect(root/'fila.db' if live else ':memory:')) as db:
        db.execute('create table if not exists posts (canal text, hash text, estado text, primary key(canal,hash))')
        for p in sorted(path.glob('*.json')):
            j=json.loads(p.read_text(encoding='utf-8-sig'))
            if j.get('aprovado') is not True:
                print(p.name,'aguardando aprovação')
                continue
            net=j['rede']
            if net not in ('youtube','tiktok') or type(j['ia'])!=bool or type(j['infantil'])!=bool:
                raise ValueError(p.name)
            if j['nicho']=='animacoes' and not j['infantil']:
                raise ValueError('Confira a classificação infantil')
            ch=cfg[j['nicho']][net]
            if live and (not ch or not cfg['org']):
                raise ValueError('Conecte a conta em contas.json')
            ch=ch or j['nicho']+'-'+net
            f=(path/j['arquivo']).resolve()
            if f.parent!=path.resolve() or f.suffix.lower()!='.mp4' or not 0<f.stat().st_size<=100000000:
                raise ValueError('MP4 local de até 100 MB')
            data=f.read_bytes()
            key=(ch,hashlib.sha256(data).hexdigest())
            if db.execute('select estado from posts where canal=? and hash=?',key).fetchone():
                print(p.name,'duplicado ou em conferência')
                continue
            dt=datetime.fromisoformat(j['quando'])
            if not dt.tzinfo or dt<=datetime.now(timezone.utc):
                raise ValueError('Informe data futura com fuso horário')
            j['utc']=dt.astimezone(timezone.utc).isoformat().replace('+00:00','Z')
            query=mutation(j,ch,'simulado')
            if not live:
                print(query)
            asset=upload(data,cfg['org']) if live else 'simulado'
            db.execute("insert into posts values(?,?,'conferir')",key)
            db.commit()
            if live:
                reply=request('https://api.buffer.com',json.dumps({'query':mutation(j,ch,asset)}).encode(),{'Content-Type':'application/json'})
                print(reply)
                post=reply['data']['createPost']['post']['id']
                db.execute('update posts set estado=? where canal=? and hash=?',(post,*key))
                db.commit()

if __name__=='__main__':
    run(root/'fila',sys.argv[1:]==['--agendar'])

