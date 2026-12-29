"""Cenas animadas pelo Kling, pela API da fal.ai, com a chave e o crédito da própria pessoa."""
import base64, json, math, re, subprocess, time, urllib.error, urllib.request
from flask import abort, request
import win32crypt

API='https://queue.fal.run/fal-ai/kling-video/'
# Preço por segundo em dólar, sem áudio (dez/2026): fal.ai/models/fal-ai/kling-video/v3/pro/image-to-video
MODELOS={'standard':('Kling 3.0 Standard',.084),'pro':('Kling 3.0 Pro',.112)}
MAX_CENAS=30
ESPERA=30*60
CAMERAS={'close':'close-up shot','aproxima':'the camera slowly pushes in','afasta':'the camera slowly pulls back','lateral':'the camera slides sideways',
 'orbita':'the camera orbits around them','treme':'handheld shaky camera'}

class Recusa(Exception):
    """Motivo que a pessoa entende; `fatal` vale para as próximas cenas também."""
    def __init__(self,texto,fatal=False):
        super().__init__(texto);self.fatal=fatal

def arquivo(base):return base/'fal.dpapi'

def chave(base):
    f=arquivo(base)
    return win32crypt.CryptUnprotectData(f.read_bytes(),None,None,None,0)[1].decode() if f.exists() else ''

def chamar(url,key,body=None,method=None):
    # A chave só sai para a fila da fal.
    if not url.startswith('https://queue.fal.run/'):raise Recusa('A fal respondeu um endereço inesperado.')
    headers={'Authorization':'Key '+key,'Content-Type':'application/json','X-Fal-Object-Lifecycle-Preference':'{"expiration_duration_seconds":86400}'}
    req=urllib.request.Request(url,data=None if body is None else json.dumps(body).encode(),headers=headers,method=method)
    with urllib.request.urlopen(req,timeout=60) as r:return json.load(r)

def motivo(e):
    if isinstance(e,Recusa):return e
    code=getattr(e,'code',0)
    if code==401:return Recusa('a fal recusou a chave',True)
    if code in (402,403):return Recusa('sem saldo ou sem permissão na fal',True)
    if code==422:return Recusa('a IA recusou a imagem ou o texto da cena')
    return Recusa('a fal não respondeu como esperado')

def segundos(tempo):return min(15,max(3,math.ceil(tempo-.05)))

def pedido(linha,visual):
    estilo={'2d':'flat 2D cartoon animation','roblox':'blocky plastic toy avatar 3D animation','minecraft':'voxel pixel-art block world 3D animation'}.get(visual,'3D cartoon animation')
    fala='The character speaks, mouth moving naturally.' if linha['line'] and linha['who']>=0 else 'Nobody speaks, mouths closed.'
    partes=[linha.get('acao',''),CAMERAS.get(linha['camera'],''),fala,f'Keep the exact {estilo} style, colors, characters and place of the image. No text, no captions.']
    return ' '.join(p.strip().rstrip('.')+'.' for p in partes if p.strip())[:2400]

def animar(p,data,cfg,key,avisar):
    """Devolve ([(arquivo, início, fim)], recado). Cena que falhar ou passar do limite fica com o desenho do Studio."""
    nome,preco=MODELOS[cfg['modelo']]
    linhas=data['lines'][:1] if cfg['cenas']=='abertura' else data['lines']
    pasta=p/'ia';pasta.mkdir(exist_ok=True)
    gasto,enviados,prontos,falhas=0,[],[],[]
    for i,l in enumerate(linhas):
        tempo=l['fim']-l['inicio'];dura=segundos(tempo)
        if gasto+dura*preco>cfg['limite']+1e-6:
            falhas.append('passaria do limite de gasto');continue
        avisar(f'Renderizando em 3D · enviando cena {i+1} de {len(linhas)} para a IA')
        try:
            # Um pouco depois do corte: quem entra em cena já chegou e a transição acabou.
            subprocess.run(['ffmpeg','-y','-v','error','-ss',str(l['inicio']+min(1.2,tempo*.6)),'-i','render.avi','-frames:v','1','-q:v','3',str(pasta/f'{i}.jpg')],
                stdin=subprocess.DEVNULL,cwd=p,check=True,timeout=120,creationflags=0x08000000)
            # shortcut: imagem embutida no pedido (~150 KB); trocar pelo envio ao CDN da fal se ela passar a recusar.
            imagem='data:image/jpeg;base64,'+base64.b64encode((pasta/f'{i}.jpg').read_bytes()).decode()
            r=chamar(API+f"v3/{cfg['modelo']}/image-to-video",key,dict(start_image_url=imagem,prompt=pedido(l,data.get('visual')),duration=str(dura),generate_audio=False))
            enviados.append((i,l,dura,r));gasto+=dura*preco
        except Exception as e:
            m=motivo(e);falhas.append(str(m))
            if m.fatal:
                falhas+=[str(m)]*(len(linhas)-i-1);break
    limite=time.monotonic()+ESPERA
    for n,(i,l,dura,r) in enumerate(enviados):
        avisar(f'Renderizando em 3D · IA animando {n+1} de {len(enviados)}')
        try:
            while True:
                try:s=chamar(r['status_url'],key)
                except Exception as e:
                    code=getattr(e,'code',0)
                    if isinstance(e,(Recusa,KeyError)) or 400<=code<500 and code!=429:raise
                    s={} # queda de rede: o pedido segue vivo na fal
                if s.get('status')=='COMPLETED':break
                if time.monotonic()>limite:
                    try:chamar(r['cancel_url'],key,method='PUT')
                    except Exception:pass
                    raise Recusa('a IA demorou demais')
                time.sleep(5)
            if s.get('error'):raise Recusa('a IA não conseguiu animar a cena')
            url=chamar(r['response_url'],key)['video']['url']
            if not url.startswith('https://'):raise Recusa('a fal respondeu um endereço inesperado')
            destino=pasta/f'{i}.mp4'
            with urllib.request.urlopen(url,timeout=120) as v:destino.write_bytes(v.read(200*1024**2))
            subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width','-of','csv=p=0',str(destino)],
                stdin=subprocess.DEVNULL,capture_output=True,check=True,timeout=30,creationflags=0x08000000)
            prontos.append((destino,l['inicio'],min(l['fim'],l['inicio']+dura)))
        except Exception as e:falhas.append(str(motivo(e)))
    recado=f"IA em {len(prontos)} de {len(linhas)} cenas, cerca de US$ {gasto:.2f} na fal.".replace('.',',',1) if gasto else 'Nenhuma cena foi feita com IA e nada foi cobrado.'
    if falhas:recado+=' O resto ficou com a animação do Studio: '+'; '.join(list(dict.fromkeys(falhas))[:2])+'.'
    return prontos,recado

def filtro(cenas):
    """Põe cada vídeo da IA por cima do trecho dele e as legendas por cima de tudo. As entradas 0 e 1 são o palco e as vozes."""
    partes,ultimo=[],'0:v'
    for n,(_,ini,fim) in enumerate(cenas):
        partes.append(f'[{n+2}:v]scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,setsar=1,fps=24,setpts=PTS-STARTPTS+{ini:.4f}/TB[c{n}]')
        partes.append(f"[{ultimo}][c{n}]overlay=eof_action=pass:enable='between(t,{ini:.4f},{fim-.02:.4f})'[v{n}]")
        ultimo=f'v{n}'
    return ';'.join(partes+[f'[{ultimo}]ass=legenda.ass[v]'])

def ler(j,base,cenas):
    """Valida a escolha feita ao gerar; None = tudo no Studio."""
    cfg=j.get('ia')
    if cfg is None:return None
    if not isinstance(cfg,dict) or cfg.get('modelo') not in MODELOS or cfg.get('cenas') not in ('abertura','todas'):abort(400)
    limite=cfg.get('limite')
    if type(limite) not in (int,float) or not 0<limite<=200:abort(400)
    if cfg['cenas']=='todas' and cenas>MAX_CENAS:raise Recusa(f'Com IA em todas as cenas, use até {MAX_CENAS} cenas.')
    if not chave(base):raise Recusa('Informe a chave da fal para gerar com IA.')
    return dict(modelo=cfg['modelo'],cenas=cfg['cenas'],limite=limite)

def install(app,base):
    @app.route('/api/diretor/video-ia',methods=['GET','POST'])
    def video_ia():
        if request.method=='POST':
            key=(request.get_json(silent=True) or {}).get('key')
            if not isinstance(key,str) or len(key)>500:abort(400)
            key=key.strip()
            if not key:arquivo(base).unlink(missing_ok=True)
            elif not re.fullmatch(r'[\x21-\x7e]+',key):return {'error':'Essa chave tem caracteres inválidos. Copie de novo na fal.'},400
            else:
                # Consulta um pedido que não existe: chave boa responde 404, e nada é cobrado.
                try:chamar(API+'requests/00000000-0000-0000-0000-000000000000/status',key)
                except urllib.error.HTTPError as e:
                    if e.code in (401,403):return {'error':'A fal recusou esta chave. Confira se copiou inteira.'},400
                    if e.code>=500:return {'error':'A fal está fora do ar. Tente de novo em instantes.'},502
                except (OSError,ValueError):return {'error':'Sem conexão com a fal. Confira a internet.'},502
                arquivo(base).write_bytes(win32crypt.CryptProtectData(key.encode(),'Chill Studio',None,None,None,0))
        return dict(chave=arquivo(base).exists(),max=MAX_CENAS,modelos=[dict(value=k,label=n,preco=v) for k,(n,v) in MODELOS.items()])
