"""Gemini com a chave da própria pessoa: escreve, narra e desenha."""
import base64, json, os, urllib.error, urllib.request
import win32crypt

URL='https://generativelanguage.googleapis.com/v1beta/models/'
TEXTO=('gemini-3.8-flash','gemini-3.5-flash-lite') # o segundo cobre cota ou queda do primeiro
VOZ='gemini-3.8-flash-lite-tts'
IMAGEM='gemini-3.1-flash-lite-image'
PRECO_IMAGEM=.0336 # dólar por imagem de 1K, dez/2026: ai.google.dev/gemini-api/docs/pricing

class Recusa(Exception):
    """Motivo que a pessoa entende."""

def arquivo(base):return base/'gemini.dpapi'

def chave(base):
    f=arquivo(base)
    return win32crypt.CryptUnprotectData(f.read_bytes(),None,None,None,0)[1].decode() if f.exists() else os.getenv('GEMINI_API_KEY','')

def guardar(base,key):
    if not key:return arquivo(base).unlink(missing_ok=True)
    arquivo(base).write_bytes(win32crypt.CryptProtectData(key.encode(),'Chill Studio',None,None,None,0))

def chamar(key,modelo,body,espera=90):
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
    try:return j['candidates'][0]['content']['parts']
    except (KeyError,IndexError,TypeError) as e:raise Recusa('O Gemini não quis responder a este pedido. Mude o tema ou o texto.') from e

def escrever(key,pedido):
    body=dict(contents=[dict(parts=[dict(text=pedido)])],generationConfig=dict(responseMimeType='application/json'))
    for modelo in TEXTO:
        try:return ''.join(p.get('text','') for p in chamar(key,modelo,body))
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

def desenhar(key,pedido):
    return binario(chamar(key,IMAGEM,dict(contents=[dict(parts=[dict(text=pedido)])],
        generationConfig=dict(responseModalities=['TEXT','IMAGE'],imageConfig=dict(aspectRatio='9:16'))),120))
