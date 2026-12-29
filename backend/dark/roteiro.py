"""Do tema ao roteiro: fatos com fonte, pedido para a IA e leitura da resposta."""
import json, random, re, time, unicodedata, urllib.error, urllib.parse, urllib.request
from backend.dark import receitas

CURTOS=(30,45,60,90)
LONGOS=(480,600,720) # documentário: 8, 10 e 12 minutos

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
                    out.append((p['title'],f'https://{lingua}.wikipedia.org/wiki/'+urllib.parse.quote(p['title'].replace(' ','_')),texto[:14000]));break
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

GANCHOS=('contradição: dois fatos verdadeiros que não cabem juntos','no meio da ação: alguém faz agora uma coisa que ainda não se entende','objeto: uma coisa concreta no lugar errado',
    'número: um valor, tempo ou distância que parece erro','fim antes do começo: a consequência primeiro, a causa depois','regra: algo proibido, e o motivo ainda não dito',
    'na pele de quem ouve: a mesma situação acontecendo com a pessoa','certeza derrubada: o que quase todo mundo acredita e está errado')
CTAS=dict(auto='Escolha o que combina com o final: uma pergunta de opinião sobre este caso ou um convite para seguir dizendo o que vem no canal.',
    pergunta='Faça uma pergunta de opinião sobre este caso, que divida quem assistiu e tenha mais de uma resposta defensável.',
    seguir='Convide a seguir o canal dizendo o que a pessoa ganha: o tipo de história que vem depois.',nenhum='')

def pedido_roteiro(rec,tema,segundos,estrutura,fontes,feitos,cta='auto',partes=1):
    base='\n\n'.join(f'FONTE: {t} ({u})\n{x}' for t,u,x in fontes)
    verdade=('Use somente os fatos abaixo. O que não estiver neles não entra, nem para deixar o gancho mais forte. Se uma informação for discutida, diga isso na fala.\n\n'+base) if rec['fatos'] else 'É ficção original. Não use personagem, lugar ou enredo de obra conhecida.'
    n=round(segundos*PALAVRAS);seg=lambda x:round(segundos*x)
    serie=f"""
Série: conte em {partes} partes, um vídeo de {segundos} segundos cada, publicados separados.
- Cada parte se sustenta sozinha: responde a pergunta do próprio gancho e entrega algo que valeu o tempo.
- Toda parte, menos a última, revela perto do fim um fato novo que abre uma pergunta MAIOR, e para antes de responder. O "cta" dela diz qual pergunta a próxima parte responde, com o detalhe concreto. Nada de "parte 2 em breve" sem dizer o quê.
- Da parte 2 em diante, o gancho funciona para quem não viu a anterior, e a cena 2 situa a história em uma frase.
- Título, chamada, descrição e falas da parte 1 nunca dizem que é uma série; só o "cta" revela. Nenhuma parte fala o próprio número.
- A pergunta aberta é respondida logo na primeira metade da parte seguinte. Só a última usa este fechamento: {CTAS[cta] or 'sem cta.'}
""" if partes>1 else ''
    fecho=CTAS[cta]
    return f"""Você é roteirista de um canal brasileiro de vídeos narrados, sem apresentador. Seu trabalho é fazer a pessoa ficar até o último segundo porque quer saber, e não porque foi enganada.
Canal: {rec['nome']}. Público: {rec['publico']} Tom: {rec['tom']}
Cuidado: {rec['cuidado']}

Escreva {'uma série vertical' if partes>1 else 'um vídeo vertical'} sobre: {tema}
Tamanho{' de cada parte' if partes>1 else ''}: de {round(n*.92)} a {round(n*1.05)} palavras faladas no total.
Estrutura: {estrutura}
{serie}
Mapa de atenção, em segundos:
- 0 a 3, GANCHO. Até 12 palavras, com uma coisa concreta que dá para ver. Já começa no estranho: sem saudação, data, contexto nem "você sabia".
- 3 a {seg(.15)}, MOTIVO PARA FICAR. Aumenta a pergunta do gancho e dá a primeira pista. Não repete o gancho com outras palavras.
- {seg(.15)} a {seg(.4)}, primeira pista completa, e perto de {seg(.38)} a PRIMEIRA VIRADA: um fato que muda o que se pensava.
- {seg(.4)} a {seg(.7)}, a dúvida cresce. Cada resposta traz outra pergunta. Perto de {seg(.65)}, a VIRADA MAIOR.
- {seg(.7)} a {seg(.92)}, RESPOSTA. Entregue o que o gancho prometeu, por inteiro.
- Última cena: uma frase que muda o sentido da primeira, para dar vontade de ver de novo.
Ligue as cenas por "mas", "por isso" ou "só que", nunca por "e depois". No fim de cada cena, algo ainda falta.

Ganchos: escreva em silêncio 10, com ângulos destes tipos: {'; '.join(random.sample(GANCHOS,4))}. Corte os que serviriam para outro vídeo, os que entregam a resposta e os que prometem o que a história não tem. O melhor é a fala da cena 1. Mais 3, de tipos diferentes, vão em "ganchos".
"chamada": texto que aparece na tela nos primeiros segundos, de 2 a 6 palavras. Completa o gancho falado, não o repete. Quem vê sem som entende o assunto.
"cta": {'fala final, depois da resposta, com até 16 palavras. '+(fecho or 'Só nas partes que têm continuação.') if fecho or partes>1 else 'deixe vazio.'} Nunca peça curtida, voto, "comente SIM", marcar amigos ou compartilhar: as redes escondem quem faz isso.

Regras da fala:
- Português brasileiro falado. Frases curtas, com tamanhos variados. Verbo no lugar de adjetivo.
- Cada cena traz uma informação nova e tem no máximo 24 palavras.
- Proibido: "você não vai acreditar", "prepare-se", "fica até o final", "o que ninguém te conta", "mergulhe", "mas calma", "no mundo de hoje".
- Escreva números e siglas do jeito que se fala.
Títulos recentes do canal, para não repetir abertura nem fórmula: {json.dumps(feitos[-15:],ensure_ascii=False)}

Imagens: cada cena mostra o que a fala diz, nunca um símbolo genérico, e nenhuma repete a composição da anterior. A da cena 1 é a mais forte de todas.
- "virada": true só nas duas viradas. O vídeo ganha impacto de som e imagem ali.
- "tipo":"real" para pessoa, lugar, obra, animal, objeto ou documento que existe; "gerada" para reconstituição, atmosfera ou ideia.
- "busca": 3 nomes exatos, em inglês, de artigos da Wikipédia com foto do que a cena mostra, do mais específico ao mais geral, separados por | (exemplo: "Flannan Isles | Lighthouse keeper | Cliff"). Não repita artigos entre as cenas.
- "imagem": descrição em inglês do quadro: o que aparece, onde, enquadramento e luz. Sem texto na imagem e sem rosto de pessoa real.

{verdade}

Releia antes de responder: a cena 1 faria alguém parar o dedo? Alguma cena pode sair sem fazer falta? Se sim, reescreva.
Responda só JSON, com {max(6,round(segundos/6))} a {round(segundos/4)} cenas{' por parte' if partes>1 else ''}:
{'{"partes":[' if partes>1 else ''}{{"titulo":"até 70 letras, sem caixa alta","chamada":"2 a 6 palavras","ganchos":["...","...","..."],"descricao":"2 frases que não entregam o final","hashtags":["#Assim"],"cenas":[{{"fala":"1 ou 2 frases","virada":false,"tipo":"real","busca":"...","imagem":"..."}}],"cta":"","conferir":["afirmação que merece ser checada antes de publicar"]}}{', ... ]}' if partes>1 else ''}"""

def pedido_documentario(rec,tema,segundos,estrutura,fontes,feitos,cta='auto'):
    base='\n\n'.join(f'FONTE: {t} ({u})\n{x}' for t,u,x in fontes)
    verdade=('Use somente os fatos abaixo. O que não estiver neles não entra. Se uma informação for discutida, diga isso na fala.\n\n'+base) if rec['fatos'] else 'É ficção original. Não use personagem, lugar ou enredo de obra conhecida.'
    n=round(segundos*PALAVRAS);caps=round(segundos/80);por=round(n/caps)
    return f"""Você é roteirista de documentários narrados em português do Brasil, sem apresentador, para o YouTube em tela deitada.
Canal: {rec['nome']}. Público: {rec['publico']} Tom: {rec['tom']}
Cuidado: {rec['cuidado']}

Escreva um documentário de {segundos//60} minutos sobre: {tema}
Tamanho: {n} palavras faladas no total, em {caps} capítulos de {round(por*.93)} a {round(por*1.07)} palavras cada. Conte as palavras: roteiro curto demais não serve.
Linha geral: {estrutura}

Cada capítulo precisa funcionar sozinho, porque vira um vídeo curto separado:
- ABERTURA, a primeira cena: uma coisa concreta e estranha que se entende sem ter visto o resto. Nunca "como vimos", "voltando" ou pronome sem dono.
- DESENVOLVIMENTO: a dúvida cresce, cada cena traz uma informação nova. Uma cena com "virada": true.
- CONCLUSÃO, a última cena: responde a abertura deste capítulo com frase completa. A vontade de seguir vem do assunto, não de frase cortada.
O capítulo 1 abre com o momento mais forte da história. O último responde a pergunta central. Nenhum repete informação de outro.

"chamada": 2 a 6 palavras na tela no começo. "cta": {'fala final com até 16 palavras. '+CTAS[cta] if CTAS[cta] else 'deixe vazio.'} Nunca peça curtida, voto ou compartilhamento.

Fala: português brasileiro falado, frases curtas de tamanhos variados, verbo no lugar de adjetivo, no máximo 26 palavras por cena. Números e siglas do jeito que se fala.
Proibido: "você não vai acreditar", "prepare-se", "fica até o final", "mergulhe", "no mundo de hoje".
Títulos recentes do canal, para não repetir: {json.dumps(feitos[-15:],ensure_ascii=False)}

Imagens: cada cena mostra o que a fala diz e nenhuma repete a composição da anterior.
- "tipo":"real" para pessoa, lugar, obra, animal, objeto ou documento que existe; "gerada" para reconstituição, atmosfera ou ideia.
- "busca": 3 nomes exatos, em inglês, de artigos da Wikipédia com foto do que a cena mostra, separados por |. Não repita artigos entre as cenas.
- "imagem": descrição em inglês do quadro deitado: o que aparece, onde, enquadramento e luz. Quem ou o que se repete entra sempre com o mesmo nome. Sem texto e sem rosto de pessoa real.
- "grafico": null na maioria. De 2 a 5 cenas do documentário explicam um processo ou comparam números com um destes, e a fala cita os itens na mesma ordem, com as mesmas palavras:
  {{"tipo":"etapas","titulo":"até 40 letras","itens":[{{"texto":"até 30 letras"}}]}} com 2 a 5 itens
  {{"tipo":"barras","titulo":"até 40 letras","unidade":"km","itens":[{{"texto":"até 30 letras","valor":12.5}}]}} com 2 a 5 itens{' e valores que estão nos fatos' if rec['fatos'] else ''}
- "fichas": até 6 personagens ou lugares que voltam em imagens geradas, com "nome" igual ao usado em "imagem" e "descricao" fixa em inglês: idade, roupa, cores, material.

{verdade}

Responda só JSON:
{{"titulo":"até 70 letras, sem caixa alta","chamada":"...","descricao":"2 ou 3 frases que não entregam o final","hashtags":["#Assim"],"fichas":[{{"nome":"...","descricao":"..."}}],"capitulos":[{{"titulo":"até 45 letras","cenas":[{{"fala":"...","virada":false,"tipo":"real","busca":"...","imagem":"...","grafico":null}}]}}],"cta":"","conferir":["afirmação que merece ser checada"]}}"""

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

def ler_visual(x):
    """Estilo e fichas do projeto."""
    x=x if isinstance(x,dict) else {}
    linha=lambda v,n:re.sub(r'\s+',' ',v).strip()[:n] if isinstance(v,str) else ''
    fichas=[dict(nome=linha(f.get('nome'),60),descricao=linha(f.get('descricao'),400)) for f in x.get('fichas') or [] if isinstance(f,dict)] if isinstance(x.get('fichas'),list) else []
    return dict(estilo=linha(x.get('estilo'),500),fichas=[f for f in fichas if f['nome'] and f['descricao']][:6])

def ler(x,exigir=False):
    """Roteiro conferido. Serve para a IA, para a resposta colada e para o que a pessoa editou.
    `exigir` recusa capítulo sem abertura, desenvolvimento e conclusão: a IA pode errar isso e a pessoa corrige na tela."""
    from backend.dark import graficos
    if not isinstance(x,dict):raise ValueError('O roteiro não está no formato esperado.')
    caps=x.get('capitulos') if isinstance(x.get('capitulos'),list) else []
    if caps and all(isinstance(c,dict) for c in caps):
        # A IA responde com as cenas dentro do capítulo; a tela devolve a lista corrida.
        x=dict(x,capitulos=[c.get('titulo') for c in caps],cenas=[dict(s,capitulo=k) for k,c in enumerate(caps) for s in (c.get('cenas') if isinstance(c.get('cenas'),list) else []) if isinstance(s,dict)])
        caps=x['capitulos']
    linha=lambda v,n:re.sub(r'\s+',' ',v).strip()[:n] if isinstance(v,str) else ''
    cenas=[];perdidos=[]
    for c in x.get('cenas') if isinstance(x.get('cenas'),list) else []:
        fala=linha(c.get('fala'),500) if isinstance(c,dict) else ''
        if not re.search(r'\w',fala):continue
        cena=dict(fala=fala,tipo='real' if c.get('tipo')=='real' else 'gerada',busca=linha(c.get('busca'),160),imagem=linha(c.get('imagem'),700),virada=c.get('virada') is True)
        if c.get('grafico'):
            if g:=graficos.ler(c['grafico']):cena['grafico']=g
            else:perdidos.append(cena)
        if caps:
            k=c.get('capitulo')
            if type(k) is not int or not 0<=k<len(caps):raise ValueError('Há uma cena fora dos capítulos do roteiro.')
            cena['capitulo']=k
        cenas.append(cena)
    maximo=220 if caps else 60
    if not 3<=len(cenas)<=maximo:raise ValueError(f'O roteiro precisa ter de 3 a {maximo} cenas com fala.')
    if caps:
        cenas.sort(key=lambda c:c['capitulo'])
        usados=sorted({c['capitulo'] for c in cenas});caps=[linha(caps[k],80) or f'Capítulo {n}' for n,k in enumerate(usados,1)]
        for c in cenas:c['capitulo']=usados.index(c['capitulo'])
        curto=next((t for k,t in enumerate(caps) if sum(c['capitulo']==k for c in cenas)<3),None)
        if exigir and curto:raise ValueError(f'O capítulo “{curto}” precisa de abertura, desenvolvimento e conclusão: ao menos 3 cenas.')
    aviso=[f"O gráfico da cena {next(n for n,c in enumerate(cenas,1) if c is p)} veio incompleto e foi retirado." for p in perdidos]
    titulo=linha(x.get('titulo'),100)
    if not titulo:raise ValueError('Falta o título do vídeo.')
    lista=lambda k,n,q:[linha(v,n) for v in x.get(k) if linha(v,n)][:q] if isinstance(x.get(k),list) else []
    return dict(titulo=titulo,chamada=linha(x.get('chamada'),60),ganchos=lista('ganchos',200,5),cta=linha(x.get('cta'),200),descricao=linha(x.get('descricao'),600),cenas=cenas,capitulos=caps,fichas=ler_visual(x)['fichas'],conferir=[*aviso,*lista('conferir',300,8)][:12],
        hashtags=['#'+re.sub(r'\W','',h) for h in lista('hashtags',40,8) if re.sub(r'\W','',h)])

def ler_partes(x,exigir=False):
    """Um vídeo ou uma série de até 3 partes."""
    partes=x.get('partes') if isinstance(x,dict) and 'partes' in x else [x]
    if not isinstance(partes,list) or not 1<=len(partes)<=3:raise ValueError('A série precisa ter de 1 a 3 partes.')
    return [ler(p,exigir) for p in partes]
