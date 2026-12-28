"""Do tema ao roteiro: fatos com fonte, pedido para a IA e leitura da resposta."""
import json, re, time, unicodedata, urllib.error, urllib.parse, urllib.request
from backend.dark import receitas

AGENTE='desktop-video-tool/0.2' # genérico: nada sobre a pessoa ou o canal
PALAVRAS=2.45 # por segundo, na narração em português

def baixar(url,limite,espera=20):
    if not url.startswith('https://'):raise ValueError('endereço sem HTTPS')
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':AGENTE}),timeout=espera) as r:
        data=r.read(limite+1)
    if len(data)>limite:raise ValueError('arquivo grande demais')
    return data

def consulta(lingua,**q):
    q=urllib.parse.urlencode(dict(q,action='query',format='json',redirects=1,maxlag=5))
    for espera in (3,12,None):
        try:
            j=json.loads(baixar(f'https://{lingua}.wikipedia.org/w/api.php?{q}',5_000_000))
            if 'error' not in j:return j.get('query',{})
            falha=OSError(j['error'].get('code'))
        except urllib.error.HTTPError as e:
            if e.code not in (429,503):raise
            falha=e
            try:espera=espera and min(30,max(espera,int(e.headers.get('Retry-After') or 0)))
            except ValueError:pass
        if not espera:raise falha
        time.sleep(espera)

def wiki(lingua,**q):
    return [p for p in consulta(lingua,**q).get('pages',{}).values() if 'missing' not in p and 'invalid' not in p]

def artigos(lingua,nome,**q):
    """Artigo com este nome e, só se não houver, os que a busca achar."""
    return wiki(lingua,titles=nome,**q) or sorted(wiki(lingua,generator='search',gsrsearch=nome,gsrlimit=3,**q),key=lambda p:p['index'])

def termos(s):
    s=''.join(c for c in unicodedata.normalize('NFD',s.lower()) if not unicodedata.combining(c))
    return {w.rstrip('s') for w in re.findall(r'[a-z0-9]{3,}',s)}-{'the','and','que','dos','das','uma','com','por','para'}

def fatos(assunto):
    """[(título, endereço, texto)] da Wikipédia em português e inglês. `assunto` aceita os dois nomes separados por |.
    Só vale artigo cujo título é o assunto: um parecido traria fatos de outra história."""
    nomes=[x.strip() for x in assunto.split('|') if x.strip()][:2];out,falhas=[],0
    for lingua,nome in (('pt',nomes[0]),('en',nomes[-1])):
        try:
            for p in artigos(lingua,nome):
                a,b=termos(nome),termos(p['title'])
                # Nome exato pode redirecionar para outro título; um achado pela busca precisa bater.
                if 'index' in p and (not a or not b or 2*len(a&b)/(len(a)+len(b))<.6):continue
                x=wiki(lingua,titles=p['title'],prop='extracts',explaintext=1)[0]
                texto=re.split(r'\n==+ *(?:Ver também|Referências|Notas|Bibliografia|Ligações externas|See also|References|Notes|In popular culture)',x.get('extract') or '')[0].strip()
                if len(texto)>400:
                    out.append((p['title'],f'https://{lingua}.wikipedia.org/wiki/'+urllib.parse.quote(p['title'].replace(' ','_')),texto[:9000]));break
        except (OSError,ValueError):falhas+=1
    if not out and falhas:raise ValueError('A Wikipédia não respondeu agora. Tente de novo em um minuto.')
    return out

def pedido_temas(rec,quantos,foco,feitos):
    return f"""Você é o editor de um canal brasileiro de vídeos narrados, sem apresentador.
Canal: {rec['nome']}. Público: {rec['publico']} Promessa: {rec['promessa']}
Cuidado: {rec['cuidado']}
{'Foco pedido: '+foco if foco else ''}
Já publicados, não repita nem o assunto nem o ângulo: {json.dumps(feitos[-60:],ensure_ascii=False)}
Proponha {quantos} temas bem diferentes entre si (época, lugar, tipo de história). Prefira o específico e pouco batido ao famoso.{' Todos precisam ter artigo na Wikipédia.' if rec['fatos'] else ''}
Responda só JSON: {{"temas":[{{"tema":"assunto em até 90 letras","gancho":"primeira frase do vídeo, até 14 palavras","pesquisa":"{'título do artigo na Wikipédia em português | título em inglês' if rec['fatos'] else 'vazio'}"}}]}}"""

def pedido_roteiro(rec,tema,segundos,estrutura,fontes,feitos):
    base='\n\n'.join(f'FONTE: {t} ({u})\n{x}' for t,u,x in fontes)
    verdade=('Use somente os fatos abaixo. O que não estiver neles não entra. Se uma informação for discutida, diga isso na fala.\n\n'+base) if rec['fatos'] else 'É ficção original. Não use personagem, lugar ou enredo de obra conhecida.'
    n=round(segundos*PALAVRAS)
    return f"""Você é roteirista de um canal brasileiro de vídeos narrados, sem apresentador.
Canal: {rec['nome']}. Público: {rec['publico']} Tom: {rec['tom']}
Cuidado: {rec['cuidado']}

Escreva um vídeo vertical sobre: {tema}
Tamanho: de {round(n*.92)} a {round(n*1.05)} palavras faladas no total.
Estrutura deste vídeo: {estrutura}

Regras da fala:
- A primeira frase tem até 12 palavras, é concreta e abre uma pergunta na cabeça de quem ouve.
- Português brasileiro falado. Frases curtas, com tamanhos variados. Verbo no lugar de adjetivo.
- Cada cena traz uma informação nova. Perto da metade, algo muda o que se pensava.
- O final responde ou aprofunda a primeira frase. Sem pedir curtida nem "até a próxima".
- Proibido: "você não vai acreditar", "prepare-se", "o que ninguém te conta", "mergulhe", "mas calma", "no mundo de hoje".
- Escreva números e siglas do jeito que se fala.
Títulos recentes do canal, para não repetir abertura nem fórmula: {json.dumps(feitos[-15:],ensure_ascii=False)}

Imagens: cada cena mostra o que a fala diz, nunca um símbolo genérico, e nenhuma repete a composição da anterior.
- "tipo":"real" para pessoa, lugar, obra, animal, objeto ou documento que existe; "gerada" para reconstituição, atmosfera ou ideia.
- "busca": 3 nomes exatos, em inglês, de artigos da Wikipédia com foto do que a cena mostra, do mais específico ao mais geral, separados por | (exemplo: "Flannan Isles | Lighthouse keeper | Cliff"). Não repita artigos entre as cenas.
- "imagem": descrição em inglês do quadro: o que aparece, onde, enquadramento e luz. Sem texto na imagem e sem rosto de pessoa real.

{verdade}

Responda só JSON, com {max(6,round(segundos/6.5))} a {round(segundos/4.5)} cenas:
{{"titulo":"até 70 letras, sem caixa alta","descricao":"2 frases que não entregam o final","hashtags":["#Assim"],"cenas":[{{"fala":"1 ou 2 frases","tipo":"real","busca":"...","imagem":"..."}}],"conferir":["afirmação que merece ser checada antes de publicar"]}}"""

def pedido_receita(descricao):
    modelo=receitas.PRONTAS[0]
    return f"""Crie a receita de um canal brasileiro de vídeos narrados, sem apresentador, a partir desta ideia:
{descricao}

Siga exatamente os campos e o formato deste exemplo, com conteúdo novo e próprio do nicho:
{json.dumps({k:v for k,v in modelo.items() if k!='id'},ensure_ascii=False)}

"estruturas": 5 caminhos realmente diferentes de contar. "cuidado": riscos de direitos, difamação, saúde e dinheiro do nicho.
"imagem", "narracao" e "trilha" em inglês; "trilha" tem de 1 a 3 palavras. "fonte" é uma destas: {', '.join(receitas.FONTES)}.
"voz" é uma destas: Charon, Orus, Puck, Kore, Fenrir, Aoede. "tratamento" é a cor do vídeo, uma destas: {', '.join(receitas.CORES)}. "corte" são os segundos por imagem, de 2.4 a 4. "fatos" é false só para ficção.
Responda só o JSON."""

def json_de(texto):
    """O objeto JSON da resposta, mesmo com crase ou conversa em volta."""
    a,b=texto.find('{'),texto.rfind('}')
    try:x=json.loads(texto[a:b+1]) if a>=0 else None
    except ValueError:x=None
    if not isinstance(x,dict):raise ValueError('A resposta não veio em JSON. Peça de novo ou cole a resposta inteira.')
    return x

def ler(x):
    """Roteiro conferido. Serve para a IA, para a resposta colada e para o que a pessoa editou."""
    if not isinstance(x,dict):raise ValueError('O roteiro não está no formato esperado.')
    linha=lambda v,n:re.sub(r'\s+',' ',v).strip()[:n] if isinstance(v,str) else ''
    cenas=[]
    for c in x.get('cenas') if isinstance(x.get('cenas'),list) else []:
        fala=linha(c.get('fala'),500) if isinstance(c,dict) else ''
        if re.search(r'\w',fala):cenas.append(dict(fala=fala,tipo='real' if c.get('tipo')=='real' else 'gerada',busca=linha(c.get('busca'),160),imagem=linha(c.get('imagem'),700)))
    if not 3<=len(cenas)<=60:raise ValueError('O roteiro precisa ter de 3 a 60 cenas com fala.')
    titulo=linha(x.get('titulo'),100)
    if not titulo:raise ValueError('Falta o título do vídeo.')
    lista=lambda k,n,q:[linha(v,n) for v in x.get(k) if linha(v,n)][:q] if isinstance(x.get(k),list) else []
    return dict(titulo=titulo,descricao=linha(x.get('descricao'),600),cenas=cenas,conferir=lista('conferir',300,8),
        hashtags=['#'+re.sub(r'\W','',h) for h in lista('hashtags',40,8) if re.sub(r'\W','',h)])
