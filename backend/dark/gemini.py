"""Gemini com a chave da própria pessoa: escreve, narra e desenha."""
import base64, json, os, urllib.error, urllib.request
from datetime import date
import win32crypt
from backend.dark import custos

URL='https://generativelanguage.googleapis.com/v1beta/models/'
TEXTO=('gemini-3.8-flash','gemini-3.5-flash-lite') # o segundo cobre cota ou queda do primeiro
VOZ='gemini-3.8-flash-lite-tts'
IMAGEM='gemini-3.1-flash-lite-image'
PRECO_IMAGEM=.0336 # dólar por imagem de 1K, dez/2026: ai.google.dev/gemini-api/docs/pricing

def precos():
    """Dólar por milhão de fichas (entrada, saída), da mesma página. Texto e voz dobram em 1º de janeiro de 2027."""
    k=2 if date.today()>=date(2027,1,1) else 1
    return {TEXTO[0]:(.75*k,3.75*k),TEXTO[1]:(.3,2.5),VOZ:(.5*k,6*k)}

def voz_por_segundo():return 25*precos()[VOZ][1]/1e6 # 25 fichas de áudio por segundo

RESERVA_TEXTO=.05 # teto de um roteiro longo; o valor real entra quando a resposta chega

def custo(modelo,uso,reserva):
    entra,sai=precos()[modelo]
    return (uso['promptTokenCount']*entra+(uso.get('candidatesTokenCount',0)+uso.get('thoughtsTokenCount',0))*sai)/1e6 if uso.get('promptTokenCount') else reserva

class Recusa(Exception):
    """Motivo que a pessoa entende."""

def arquivo(base):return base/'gemini.dpapi'

def chave(base):
    f=arquivo(base)
    return win32crypt.CryptUnprotectData(f.read_bytes(),None,None,None,0)[1].decode() if f.exists() else os.getenv('GEMINI_API_KEY','')

def guardar(base,key):
    if not key:return arquivo(base).unlink(missing_ok=True)
    arquivo(base).write_bytes(win32crypt.CryptProtectData(key.encode(),'Chill Studio',None,None,None,0))

def chamar(key,modelo,body,espera=90,uso=None):
    if not key:raise Recusa('Informe a chave do Gemini para usar a IA.')
    req=urllib.request.Request(URL+modelo+(':generateContent' if body else ''),data=json.dumps(body).encode() if body else None,
        headers={'Content-Type':'application/json','x-goog-api-key':key})
    try:
        with urllib.request.urlopen(req,timeout=espera) as r:j=json.load(r)
    except urllib.error.HTTPError as e:
        if e.code in (400,401,403):
            raise Recusa('O Gemini recusou a chave. Confira em Google AI Studio.' if e.code!=400 or b'API_KEY' in e.read() else 'O Gemini recusou este pedido.') from e
        if e.code==429:raise Recusa('A cota do Gemini acabou por agora. Espere um pouco ou ative o pagamento na sua conta Google.') from e
        raise Recusa('O Gemini está fora do ar. Tente de novo em instantes.') from e
    except (OSError,ValueError) as e:raise Recusa('Sem conexão com o Gemini. Confira a internet.') from e
    if not body:return j
    if uso is not None:uso.update(j.get('usageMetadata') or {})
    try:return j['candidates'][0]['content']['parts']
    except (KeyError,IndexError,TypeError) as e:raise Recusa('O Gemini não quis responder a este pedido. Mude o tema ou o texto.') from e

def escrever(key,pedido,livro=None,etapa='roteiro'):
    body=dict(contents=[dict(parts=[dict(text=pedido)])],generationConfig=dict(responseMimeType='application/json'))
    for modelo in TEXTO:
        try:
            with custos.pagar(livro,modelo,etapa,RESERVA_TEXTO,1,'pedido') as x:
                uso={}
                try:parts=chamar(key,modelo,body,240,uso)
                finally:x.custo=custo(modelo,uso,RESERVA_TEXTO)
            return ''.join(p.get('text','') for p in parts)
        except Recusa as e:falha=e
    raise falha

def binario(parts):
    for p in parts:
        if p.get('inlineData'):return base64.b64decode(p['inlineData']['data'])
    raise Recusa('O Gemini não devolveu o arquivo pedido.')

def narrar(key,texto,voz,estilo):
    """WAV da narração inteira: numa chamada só a entonação corre de uma cena para a outra."""
    return binario(chamar(key,VOZ,dict(contents=[dict(role='user',parts=[dict(text=texto,speech_metadata=dict(style=estilo))])],
        generationConfig=dict(responseModalities=['AUDIO'],speechConfig=dict(voiceConfig=dict(voice=voz)))),240))

def desenhar(key,pedido,aspecto='9:16',referencias=()):
    """`referencias`: JPEGs que a imagem nova deve seguir."""
    fotos=[dict(inlineData=dict(mimeType='image/jpeg',data=base64.b64encode(x).decode())) for x in referencias]
    return binario(chamar(key,IMAGEM,dict(contents=[dict(parts=[*fotos,dict(text=pedido)])],
        generationConfig=dict(responseModalities=['TEXT','IMAGE'],imageConfig=dict(aspectRatio=aspecto))),120))
