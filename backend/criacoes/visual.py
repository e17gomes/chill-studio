"""Transforma descrições em português no desenho que o palco 3D monta. Tudo local, sem IA."""
import re, unicodedata, zlib

VISUAIS=('2d','3d','roblox','minecraft')

def norm(text):
    text=unicodedata.normalize('NFD',str(text or '').lower())
    return ''.join(c for c in text if unicodedata.category(c)!='Mn')

# Ordem importa: compostos antes das cores simples.
CORES=[('azul[ -]petroleo|petroleo','1f5f6b'),('verde[ -]salvia|salvia','9caf88'),('mostarda','d9a21b'),('azul[ -]marinho','1c2f66'),('azul[ -]claro|celeste','8fd0ff'),('verde[ -]escuro|musgo','2c6440'),
 ('verde[ -]claro|verde[ -]limao','a8dc4a'),('verde[ -]agua|turquesa|ciano','27c4bd'),
 ('vermelh[oa]s?|escarlate|rubi','dd2540'),('azul|azuis','2f74dd'),('verdes?|esmeralda','3aa454'),
 ('amarel[oa]s?','ffd034'),('laranjas?|alaranjad[oa]s?','f7862b'),('rox[oa]s?|purpura|violeta','7d3fc4'),
 ('lilas|lavanda','b69aee'),('rosas?|pink|magenta','f673ad'),('vinho|bordo','7b1838'),('marro[mn]s?|castanh[oa]s?','74462c'),
 ('bege|creme|caramelo','dcb685'),('pret[oa]s?|negr[oa]s?','26222f'),('branc[oa]s?','f7f3ea'),('cinzas?|grisalh[oa]s?','8c929e'),
 ('dourad[oa]s?|ouro','f0b92e'),('pratead[oa]s?|prata','c3cbd6'),('loir[oa]s?','f3cd63'),('ruiv[oa]s?','d2562a')]
PELES=[('negr[oa]|pret[oa]|escur[oa]','75452f'),('moren[oa]|pard[oa]|bronzead[oa]','b97850'),('branc[oa]|clar[oa]|palid[oa]','ffd8b8')]
# especie: palavras, cor padrão
ESPECIES={'framboesa':('framboesas?','d8204c'),'pera':('peras?','a9cf3e'),'uva':('uvas?','7a3fae'),'morango':('morangos?|moranga','ea2b3f'),
 'banana':('bananas?','ffd84a'),'abacaxi':('abacaxis?','f2b12c'),'limao':('limao|limoes','a4d63a'),'maca':('macas?','e0303a'),
 'melancia':('melancias?','3f9c4c'),'tomate':('tomates?','ee3b2b'),'abacate':('abacates?','5e9440'),
 'laranja':('cabeca de laranja|(?:uma|fruta) laranja','fb8c22'),'manga':('cabeca de manga|(?:uma|fruta) manga','ffae35'),
 'gato':('gat[oa]s?|gatinh[oa]s?|felin[oa]','f0a04b'),'cachorro':('cachorr[oa]s?|cachorrinh[oa]|cao|caezinho|cadela','c58a56'),
 'coelho':('coelh[oa]s?|coelhinh[oa]','efe6e2'),'urso':('urs[oa]s?|ursinh[oa]|panda','8a5a3c'),'raposa':('raposas?|raposinha','ee7430'),
 'rato':('rat[oa]s?|ratinh[oa]|camundongo','a5a3ad'),'porco':('porc[oa]s?|porquinh[oa]','f7a3b4'),'leao':('leao|leoa','eab050'),
 'sapo':('sap[oa]s?|ra|perereca','5cb84a'),'passaro':('passar[oa]s?|passarinho|coruja|pato|galinha|pinguim|papagaio','4b9be8'),
 'dragao':('dragao|dragoes|dinossauro|dino','42ab6b'),'unicornio':('unicornios?','fbeefb'),
 'robo':('robos?|androide','aab6c6'),'alien':('aliens?|alienigena|extraterrestre|et','7ed957'),
 'monstro':('monstr[oa]s?|monstrinh[oa]|demonio|diabinho','8a55cf'),'fantasma':('fantasmas?|assombracao','eef2ff'),
 'esqueleto':('esqueletos?|caveira|zumbi','e6e8d8')}
FRUTAS=list(ESPECIES)[:13]
BICHOS=list(ESPECIES)[13:25]
QUADRUPEDES=[k for k in BICHOS if k!='passaro']
CABELOS={'trancas':'trancas?|maria[ -]chiquinhas?','coque':'coque','cacheado':'cachead[oa]s?|crespo|black power|afro|cachos',
 'moicano':'moicano|topete|espetad[oa]s?','rabo':'rabo de cavalo','ondulado':'ondulad[oa]s?','longo':'cabelos? (?:\\w+ )?(?:longos?|compridos?)|longos cabelos',
 'curto':'cabelos? (?:\\w+ )?curt(?:o|os|inho)','nenhum':'carecas?|sem cabelo'}
ROUPAS={'vestido':'vestid(?:o|inho)|saia','terno':'terno|smoking|palet[oa]|blazer','macacao':'macacao|jardineira',
 'jaqueta':'jaqueta|casaco|cardigan?|sueter|moletom|jaleco|sobretudo','armadura':'armadura','robe':'robe|tunica|manto|pijama|quimono',
 'camisa':'camis(?:a|eta)|blusa|uniforme|roupas?|colete'}
ACESSORIOS={'oculos':'oculos','cartola':'cartola','coroa':'coroa|tiara','bone':'bone','chapeu':'chapeu|gorro','laco':'laco|lacinho',
 'mochila':'mochila','capa':'capa','gravata':'gravata','cachecol':'cachecol|lenco','barba':'barba|barbud[oa]','bigode':'bigode|bigodud[oa]',
 'brincos':'brincos?','chifres':'chifres?','asas':'asas?','antenas':'antenas?','tapa-olho':'tapa[ -]olho|pirata','avental':'avental'}
COR_PADRAO={'oculos':'26222f','cartola':'26222f','coroa':'f0b92e','bone':'2f74dd','chapeu':'74462c','laco':'f673ad','mochila':'b69aee',
 'capa':'dd2540','gravata':'dd2540','cachecol':'dd2540','barba':'','bigode':'','brincos':'f0b92e','chifres':'f7f3ea','asas':'f7f3ea',
 'antenas':'26222f','tapa-olho':'26222f','avental':'f7f3ea'}

def hits(text,table):
    """[(posição, chave)] de cada expressão encontrada, na ordem do texto."""
    out=[]
    for key,pattern in table.items():
        out+=[(m.start(),key) for m in re.finditer(rf'\b(?:{pattern})\b',text)]
    return sorted(out)

# Palavras que não pedem desenho próprio: qualidades, partes do corpo, posições, tempo e verbos de conversa.
COMUNS=(r'\d+|um|uma|dois|duas|tres|quatro|cinco|seis|sete|oito|nove|dez|cem|mil|varios|varias|muit[oa]s?|pouc[oa]s?|mais|menos|bem|tod[oa]s?|tudo|nada|cada|outr[oa]s?|mesm[oa]s?|'
 r'grandes?|pequen[oa]s?|gigantes?|enormes?|alt[oa]s?|baix[oa]s?|long[oa]s?|compridos?|compridas?|curt[oa]s?|larg[oa]s?|fin[oa]s?|gross[oa]s?|nov[oa]s?|velh[oa]s?|antig[oa]s?|modern[oa]s?|simples|'
 r'bonit[oa]s?|lind[oa]s?|limp[oa]s?|vazi[oa]s?|chei[oa]s?|clar[oa]s?|escur[oa]s?|brilhantes?|lis[oa]s?|ultim[oa]s?|primeir[oa]s?|unic[oa]s?|cor|cores|tons?|pintad[oa]s?|feit[oa]s?|jovem|jovens|adult[oa]s?|'
 r'criancas?|menin[oa]s?|garot[oa]s?|homem|homens|mulher|mulheres|moc[oa]s?|rapaz|senhor[a]?|princip[e]|princesa|rei|rainha|brux[oa]|mag[oa]|fada|avo|vovo|pai|mae|filh[oa]s?|irma[o]?|marido|esposa|human[oa]s?|'
 r'bebe|baixinh[oa]|filhote|gord[oa]|gordinh[oa]|fofinh[oa]|robust[oa]|forte|musculos[oa]|magr[oa]|esguio|esbelt[oa]|loir[oa]|ruiv[oa]|idos[oa]|moren[oa]|pard[oa]|'
 r'cabecas?|corpo|rostos?|cara|cabelos?|franja|juba|crina|pele|pelos?|pelagem|penas|escamas|olhos?|olhar|bocas?|dentes|maos?|dedos?|bracos?|pernas?|pes?|patas?|costas|ombros?|calcas?|bermuda|shorts?|sapatos?|tenis|botas?|'
 r'lados?|centro|meio|fundo|frente|tras|cima|volta|direita|esquerda|dentro|fora|longe|perto|direcao|lugar|local|cena|vez|vezes|momento|hora|dia|manha|tarde|instante|tempo|silencio|fim|inicio|'
 r'ceu|paredes?|azulejos?|chao|piso|grama|areia|tapete|voz|fala|historia|camera|plano|zoom|close|travelling|narrador[a]?|ar|jeito|'
 r'quadrupede|blocos?|cubos?|quadrad[oa]s?|que|quem|qual|onde|quando|como|se|ja|so|ainda|tambem|nao|nem|ele|ela|eles|elas|isso|isto|aquilo|aqui|ali|la|cad[ae]|enquanto|depois|antes|agora|sempre|nunca|quase|muito|tao|'
 r'esta|estao|e|sao|era|fica|ficam|ficando|olha|olham|olhando|fala|falam|falando|diz|dizem|tem|ve|veem|vem|vai|vao|faz|fazem|continua|comeca|para|parece|sente|pensa|pensando|sabe|quer|percebe|responde|pergunta|explica|'
 r'conta|conversa|conversam|observa|observam|encara|escuta|ouve|espera|esperam|narra|narrando|off')
VAZIAS=re.compile('(?:'+'|'.join([COMUNS,*(p for p,_ in CORES)])+')')
JUNTA=re.compile(r'[,;.:()]|\b(?:e|com|sem|no|na|nos|nas|ao|aos|sob|sobre|entre|perto|ao lado)\b')
LIGA='de|do|da|dos|das|em|o|a|os|as|um|uma'.split('|')

def vazia(word):return word in LIGA or bool(VAZIAS.fullmatch(word))

def alheia(between,strict=''):
    """A cor é de outra coisa, fora do vocabulário, dita entre o substantivo e ela ("praça, peça verde")."""
    if strict:part=re.sub(rf'^(?:{strict})\b','',between)
    else:
        parts=JUNTA.split(between)
        if len(parts)<2:return False
        part=parts[-1]
    return any(not vazia(w) for w in re.findall(r'\w+',part))

def paint(text,nouns,colors=CORES,strict=None):
    """Liga cada cor ao último substantivo antes dela ("vestido vinho", "cabelo verde")."""
    found,used=[],[]
    for pattern,color in colors:
        for m in re.finditer(rf'\b(?:{pattern})\b',text):
            if not any(a<m.end() and m.start()<b for a,b in used):
                used.append(m.span());found.append((m.start(),color))
    out={}
    for at,color in sorted(found):
        before=[(pos,key) for pos,key in nouns if pos<at]
        if before and not alheia(text[before[-1][0]:at],(strict or {}).get(before[-1][1],'')):out.setdefault(before[-1][1],color)
    return out

def pick(seed,items):return items[zlib.crc32(seed.encode())%len(items)]

# "Broche quadrado" não muda a cabeça: a forma precisa estar ligada ao corpo ou à pessoa.
QUADRADO=re.compile(r'\b(?:cabeca|corpo|rosto|cara|bonec[oa]|personagem|feit[oa]|tod[oa]|menin[oa]|garot[oa]|homem|mulher|'+'|'.join(v[0] for v in ESPECIES.values())
    +r')(?: (?:e|de|em|forma|'+'|'.join(p for p,_ in CORES)+r'))* (?:blocos?|cubos?|quadrad[oa]s?)\b|^(?:blocos?|cubo|quadrad[oa])\b')
QUATRO=re.compile(r'\b(?:quatro patas|quadrupede|de estimacao)\b')

def personagem(actor,usadas=()):
    look=norm(actor.get('look'));voice=norm(actor.get('voice'));name=norm(actor.get('name'))
    species=hits(look,{k:v[0] for k,v in ESPECIES.items()})
    kind=species[0][1] if species else 'humano'
    woman=re.search(r'\b(menina|garota|mulher|moca|senhora|feminina|princesa|rainha|bruxa|avo|vovo|mae|filha|esposa|irma|fada|gata|cadela|coelha|ursa|leoa|ela)\b',look+' '+voice)
    man=re.search(r'\b(menino|garoto|homem|rapaz|senhor|masculin[oa]|principe|rei|bruxo|pai|filho|marido|irmao|mago|ele)\b',look+' '+voice)
    female=woman.start()<man.start() if woman and man else bool(woman) if woman or man else name.endswith('a')
    hair=hits(look,CABELOS);clothes=hits(look,ROUPAS);extras=hits(look,ACESSORIOS)
    nouns=sorted([(p,'pele') for p,_ in species]+[(m.start(),'pele') for m in re.finditer(r'\b(pele|pelo|pelagem|corpo|penas|escamas)\b',look)]
        +[(m.start(),'cabelo') for m in re.finditer(r'\b(cabelos?|franja|juba|crina)\b',look)]+[(p,'cabelo') for p,_ in hair]
        +[(m.start(),'olhos') for m in re.finditer(r'\bolhos\b',look)]
        +[(m.start(),'calca') for m in re.finditer(r'\b(calcas?|bermuda|shorts?)\b',look)]
        +[(m.start(),'sapato') for m in re.finditer(r'\b(sapatos?|tenis|botas?)\b',look)]
        +[(p,'roupa') for p,_ in clothes]+extras)
    colors=paint(look,nouns)
    skin=colors.get('pele') or (ESPECIES[kind][1] if species else pick(name,['ffd0a6','e9a878','b97850','8a5638']))
    if kind=='humano':
        for pattern,color in PELES:
            if re.search(rf'\bpele (?:{pattern})\b',look) or re.search(rf'\b(?:menin[oa]|mulher|homem|garot[oa]) (?:{pattern})\b',look):skin=color;break
    haircolor=colors.get('cabelo')
    if m:=re.search(r'\b(?:(loir[oa])|(ruiv[oa])|(grisalh[oa]|idos[oa]|velh[oa]|avo|vovo))\b',look):
        haircolor=haircolor or ['f3cd63','d2562a','d9dbe0'][m.lastindex-1]
    if hair:style=hair[0][1]
    elif kind=='humano' or kind in FRUTAS and re.search(r'\bcabelos?\b',look):style='longo' if female else 'curto'
    else:style='nenhum'
    size=1.0
    for pattern,value in ((r'gigante|enorme','1.3'),(r'alt[oa]','1.13'),(r'bebe|minuscul[oa]','.62'),(r'crianca|menin[oa]|pequen[oa]|baixinh[oa]|baix[oa]|filhote','.82')):
        if re.search(rf'\b(?:{pattern})\b',look):size=float(value);break
    width=1.25 if re.search(r'\b(gord[oa]|gordinh[oa]|fofinh[oa]|robust[oa]|forte|musculos[oa])\b',look) else .85 if re.search(r'\b(magr[oa]|esguio|esbelt[oa])\b',look) else 1.0
    pitch=1.0
    if re.search(r'\b(grave|grossa|profunda|rouca)\b',voice) or size>1.2:pitch=.88
    elif re.search(r'\b(agud[oa]|fin[oa]|infantil|crianca|menin[oa]|estridente)\b',voice) or size<.9:pitch=1.1
    # M2 é do narrador. O tom só sobe para criança e bichinho; o resto é a própria voz.
    voices=(('F2','F4','F1','F3','F5') if pitch>1 else ('F5','F3','F1','F4','F2') if pitch<1 else ('F1','F3','F4','F2','F5')) if female else (
        ('M1','M4','M3','M5') if pitch>1 else ('M5','M3','M4','M1') if pitch<1 else ('M4','M1','M3','M5'))
    voz=min(voices,key=usadas.count)
    tom=1.1 if size<.9 or re.search(r'\b(infantil|crianca|menin[oa])\b',look+' '+voice) else 1
    # Há menos vozes que personagens: quem repete a voz muda de tom.
    if usadas.count(voz):tom=round(tom*(.92,1.08,.86,1.15)[(usadas.count(voz)-1)%4],3)
    outfit=clothes[0][1] if clothes else ('vestido' if female and kind in FRUTAS else 'terno' if kind in FRUTAS else 'nenhum' if kind in ('fantasma','esqueleto','robo',*BICHOS) else 'camisa')
    seen=[]
    for _,key in extras:
        if key not in seen:seen.append(key)
    return dict(nome=str(actor.get('name') or 'Personagem'),especie=kind,fruta=kind in FRUTAS,bloco=bool(QUADRADO.search(look)),quatro=kind in QUADRUPEDES and bool(QUATRO.search(look)),
        pele=skin,cabelo=style,cabelo_cor=haircolor or ('2f7a44' if kind in FRUTAS else pick(name+'c',['3a2430','5b3521','26222f','8a4b2a'])),
        olhos=colors.get('olhos','281935'),roupa=outfit,
        roupa_cor=colors.get('roupa') or ('1c2f66' if outfit=='terno' else pick(name+'r',['f37225','228ba1','7d3fc4','3aa454','dd2540','f0b92e'])),
        calca=colors.get('calca','2b2740'),sapato=colors.get('sapato') or (skin if outfit=='nenhum' and kind in BICHOS else 'fff5cf'),
        acessorios=[dict(tipo=k,cor=colors.get(k) or COR_PADRAO[k]) for k in seen],altura=size,largura=width,
        voz=voz,tom=tom)

ITENS={'arvore':'arvores?','pinheiro':'pinheiros?','palmeira':'palmeiras?|coqueiros?','predio':'predios?|arranha-ceus?','casa':'casas?|casinhas?|cabana|vila',
 'montanha':'montanhas?(?! de (?!neve|pedra|gelo|terra|dia|noite|tarde|manha))|colinas?|morros?','castelo':'castelos?|torres?','nuvem':'nuvens|nuvem','flor':'flor(?:es|ido|ida)?','pedra':'pedras?|rochas?',
 'cogumelo':'cogumelos?','cerca':'cercas?','mar':'mar|oceano|lago|rio','barco':'barcos?|navios?','foguete':'foguetes?|nave','planeta':'planetas?',
 'vulcao':'vulcao|vulcoes','cristal':'crista(?:l|is)','carro':'carros?','poste':'postes?','barraca':'barracas?|tendas?','bau':'baus?|tesouro',
 'cacto':'cactos?','arcoiris':'arco[ -]iris','tumulo':'tumulos?|lapides?','ponte':'pontes?',
 'mesa':'mesas?|bancada|escrivaninha','sofa':'sofas?|poltronas?','cama':'camas?','estante':'estantes?|livros|prateleiras?','janela':'janelas?|persianas?',
 'porta':'portas?','quadro':'quadros?|retratos?','luminaria':'luminarias?|abajur|lustre|lampadas?','fogao':'fogao','geladeira':'geladeira',
 'lousa':'lousa|quadro negro','computador':'computador|telas?|monitor','planta':'plantas?|vasos?'}
# nome: (palavras, interior, céu ou parede, chão, itens)
LUGARES={
 'cozinha':('cozinha',1,'e8c9a0','b98a66',['geladeira','fogao','janela','mesa']),
 'quarto':('quarto|dormitorio',1,'a9b7e6','9b7559',['cama','janela','quadro','luminaria']),
 'sala de aula':('sala de aula|escola|classe',1,'bfe0c8','b48a5e',['lousa','mesa','estante','janela']),
 'laboratorio':('laboratorio',1,'b9d3dd','6f7f8c',['computador','mesa','estante','cristal']),
 'escritorio':('escritorio|delegacia|empresa',1,'c4c9d2','6d6470',['computador','estante','janela','planta']),
 'hospital':('hospital|consultorio|clinica',1,'d8efef','a9c2c4',['cama','janela','computador','planta']),
 'restaurante':('restaurante|lanchonete|padaria|cafeteria|bar',1,'c96f4f','70463a',['mesa','luminaria','quadro','planta']),
 'sala':('salao|salas?|dentro d[ae] casa|casa d[aeo]',1,'d99a86','8d5f48',['sofa','quadro','janela','luminaria','planta']),
 'fundo do mar':('fundo do mar|submarin[oa]|debaixo d.? ?agua',0,'1c6fa8','d8c178',['pedra','cristal','planta']),
 'floresta':('florestas?|bosque|selva|mata',0,'9fdcc0','4f8a53',['arvore','pinheiro','cogumelo','flor']),
 'praia':('praia|litoral|ilha',0,'74d5ee','ecd28d',['mar','palmeira','nuvem','pedra']),
 'espaco':('espaco sideral|espaco|galaxia|lua|marte',0,'15132f','77718f',['planeta','foguete','pedra']),
 'deserto':('deserto',0,'ffcf8f','e3a75c',['montanha','cacto','pedra']),
 'castelo':('castelos?|reino',0,'9ed0f5','7bb36b',['castelo','arvore','nuvem','flor']),
 'fazenda':('fazenda|sitio|campo|roca',0,'9adcf7','83b957',['casa','cerca','arvore','nuvem']),
 'feira':('feira|mercado',0,'ffd9a0','9a6652',['barraca','nuvem']),
 'caverna':('caverna|gruta|mina',1,'4a4160','3a3448',['pedra','cristal','bau']),
 'cemiterio':('cemiterio',0,'56507c','4c5a4e',['tumulo','cerca','arvore']),
 'vulcao':('vulcao',0,'b5533c','4f3b3c',['vulcao','pedra']),
 'montanha':('montanhas?(?! de (?!neve|pedra|gelo|terra|dia|noite|tarde|manha))|colina|vale',0,'8fd4f2','79b36a',['montanha','pinheiro','nuvem','flor']),
 'cidade':('cidade|ruas?|avenida|bairro|praca|calcada',0,'9ecbea','757b88',['predio','poste','carro','nuvem']),
 'parque':('parque|jardim|quintal|parquinho',0,'8fdcff','74bb66',['arvore','flor','cerca','nuvem'])}
CLIMAS={'chuva':'chuva|chovendo|tempestade','neve':'neve|nevando|gelo|natal','bolhas':'bolhas|fundo do mar|submarin[oa]','vagalumes':'vagalumes?|magic[oa]|encantad[oa]|brilhos','folhas':'folhas|outono|vento'}
LUZES=(('noite','noite|noturn[oa]|madrugada|meia-noite|luar|estrelad[oa]'),('penumbra','penumbra|escur[oa]|sombri[oa]|assustador[a]?|velas?'),('tarde','por do sol|entardecer|fim de tarde|crepusculo|amanhecer'))

def lugar(text,colored=True):
    text=norm(text)
    base=hits(text,{k:v[0] for k,v in LUGARES.items()})
    # Só há recuo longo; "sala de aula" e "sala" começam na mesma posição e a expressão maior vale.
    kind=min(base,key=lambda x:(x[0],-len(x[1])))[1] if base else 'parque'
    _,inside,sky,floor,default=LUGARES[kind]
    items=[]
    for _,key in hits(text,ITENS):
        if key not in items:items.append(key)
    nouns=sorted([(m.start(),'ceu') for m in re.finditer(r'\b(ceu|paredes?|azulejos?)\b',text)]+[(p,'ceu') for p,_ in base]
        +[(m.start(),'chao') for m in re.finditer(r'\b(chao|piso|grama|areia|tapete)\b',text)]+[(p,k) for p,k in hits(text,ITENS) if not any(p==q for q,_ in base)])
    # A cor só é do céu (ou da parede) se vier junto dele ou do nome do lugar.
    colors=paint(text,nouns,strict={'ceu':'|'.join(['ceu|paredes?|azulejos?',*(v[0] for v in LUGARES.values())])}) if colored else {}
    light=next((name for name,pattern in LUZES if re.search(rf'\b(?:{pattern})\b',text)),'noite' if kind=='espaco' else 'penumbra' if kind in ('caverna','cemiterio') else 'dia')
    weather=[k for k in dict.fromkeys(k for _,k in hits(text,CLIMAS))]
    if (light=='noite' and not inside):weather.append('estrelas')
    if 'neve' in weather:floor='eef5fb'
    return dict(nome=kind,interior=bool(inside),ceu=colors.get('ceu',sky),chao=colors.get('chao',floor),luz=light,clima=weather,
        itens=[dict(tipo=k,cor=colors.get(k,'')) for k in (items+[k for k in default if k not in items])[:9]])

CAMERAS={'aberto':'plano aberto|plano geral|camera aberta','close':'close|plano fechado|camera parada no rosto','aproxima':'aproxima\\w*|zoom|mergulha\\w*|fecha\\w*',
 'afasta':'afasta\\w*|revela\\w*|recua','lateral':'lateral|travelling|panoramica|segue|acompanha\\w*','orbita':'orbita\\w*|gira\\w*|em volta','treme':'treme\\w*|tremendo'}
# Quem faz estas ações leva uma caixa da cor do objeto descrito.
SEGURAM=('segura','entrega','encaixa','morde')
CAIXA='c58a56'
ACOES={'corre':'corr(?:e|endo)|disparad[oa]','entra':'entra(?:ndo)?|chega(?:ndo)?|aparece|surge','sai':'sai|saindo|vai embora|(?<!olhar )foge|fugindo','pula':'pul(?:a|ando)|salt(?:a|ando)',
 'danca':'danca(?:ndo)?|rebola','comemora':'comemora(?:ndo)?|festeja|vibra de','treme':'trem(?:e|em|endo)|enrijece|estremece','acena':'acena(?:ndo)?|tchau',
 'cai':'cai|caindo|desmaia|tropeca','voa':'voa(?:ndo)?|flutua(?:ndo)?','nega':'nega|balanca a cabeca','aponta':'aponta(?:ndo)?|ergue|mostra',
 'rodopia':'rodopia(?:ndo)?|gira sobre si','anda':'anda(?:ndo|m)?|caminha(?:ndo|m)?|passeia|se aproxima|atravessa(?:ndo)?',
 'segura':'segur(?:a|ando)(?! (?:a mao|as maos|o choro|o riso))|carreg(?:a|ando)|traz(?:endo)?|leva(?:ndo)? (?:um|uma|o|a|os|as|seu|sua)(?! (?:susto|tombo))',
 'entrega':'entreg(?:a|ando)|oferece(?:ndo)?','encaixa':'encaix(?:a|ando)','martela':'martel(?:a|ando|o)','morde':'mord(?:e|endo)|mastig(?:a|ando)',
 'cheira':'cheir(?:a|ando)|farej(?:a|ando)','agacha':'agach(?:a|ando|ad[oa])|ajoelh(?:a|ando|ad[oa])|se abaixa'}
EMOCOES={'bravo':'brav[oa]|raiva|furios[oa]|irritad[oa]|grita(?:ndo)?|braco[s]? cruzad[oa]s|cruza os bracos','triste':'triste|chora(?:ndo)?|lagrimas?|olhos molhados|magoad[oa]',
 'medo':'medo|assustad[oa]|panico|apavorad[oa]|trem(?:e|em|endo)|enrijece','surpreso':'surpres[oa]|choque|espantad[oa]|boca (?:entreabre|aberta)|boquiabert[oa]|arregala',
 'feliz':'feliz|sorri(?:ndo|so)?|ri|rindo|alegre|content[e]|animad[oa]|comemora'}

def resolver(series_actors,scenes):
    """Preenche o que a pessoa deixou em automático, lendo a ação de cada cena."""
    names=[norm(a.get('name')).strip() for a in series_actors]
    places,out=[],[]
    place_text='';speaker=0;cast=[]
    for n,s in enumerate(scenes):
        action=str(s.get('action') or '');plain=norm(action)
        spots=sorted((m.start(),i) for i,name in enumerate(names) if name for m in re.finditer(rf'\b{re.escape(name)}\b',plain))
        previous=place_text
        if str(s.get('place') or '').strip():place_text=s['place'].strip()
        elif hits(plain,{k:v[0] for k,v in LUGARES.items()}):
            # Numa ação as cores costumam ser dos personagens, e repetir o lugar não é mudar de cena.
            found=lugar(action,False)
            if not places or found['nome']!=places[-1]['nome']:place_text=action;places.append(found)
        if not places or place_text!=previous and place_text!=action:places.append(lugar(place_text))
        who=s.get('who') or ''
        line=str(s.get('line') or '').strip()
        if who=='N':talker=-1
        elif norm(who).strip() in names and who:talker=names.index(norm(who).strip())
        else:
            starts=[i for pos,i in spots if re.search(r'(^|[.!?;:]\s*)$',plain[:pos])]
            talker=starts[-1] if starts else spots[-1][1] if spots else speaker
        chosen=[names.index(norm(c).strip()) for c in s.get('cast') or [] if norm(c).strip() in names]
        if chosen:present=chosen
        else:
            # No mesmo lugar ninguém some sozinho: só quem saiu de cena.
            present=(list(cast) if place_text==previous else [])+[i for _,i in spots]
            if not present and talker<0:present=list(range(min(2,len(names))))
        # Quem fala fora do elenco pedido, ou "narrando", só empresta a voz.
        off=talker>=0 and (bool(chosen) and talker not in chosen or bool(re.search(rf'\b{re.escape(names[talker])}\b[^.!?]*\b(?:narrando|em off)\b',plain)))
        if off:
            seen=[i for i in present if i!=talker]
            off=bool(seen);present=seen or present
        voice=talker
        if off:talker=-1
        if talker>=0 and talker not in list(dict.fromkeys(present))[:4]:present=[talker]+present
        present=list(dict.fromkeys(present))[:4]
        # Quem continua em cena guarda o lugar; os outros entram depois.
        present=[i for i in cast if i in present]+[i for i in present if i not in cast]
        def owner(at):
            before=[i for pos,i in spots if pos<=at]
            return before[-1] if before else talker if talker>=0 else present[0]
        moves,moods={},{}
        spoken=re.sub(r'[^.!?;,]*\b(camera|plano|zoom|close|travelling)\b[^.!?;,]*',lambda m:' '*len(m[0]),plain)
        items={}
        for at,key in hits(spoken,ACOES):
            one=owner(at)
            if one in moves:continue
            moves[one]=key
            after=re.split(r'[.!?;]',spoken[at:])[0]
            if key in SEGURAM and (key!='morde' or re.match(r'\w+ (?:um|uma|o|a|os|as|seu|sua)\b',after)):
                found=sorted((m.start(),color) for pattern,color in CORES for m in re.finditer(rf'\b(?:{pattern})\b',after))
                items[one]=found[0][1] if found else CAIXA
        for at,key in hits(spoken,EMOCOES):moods.setdefault(owner(at),key)
        main=talker if talker>=0 else present[0]
        if s.get('move') in ACOES or s.get('move')=='parado':
            moves[main]=s['move']
            if s['move'] in SEGURAM:items.setdefault(main,CAIXA)
            else:items.pop(main,None)
        if s.get('mood') in EMOCOES or s.get('mood')=='neutro':moods[main]=s['mood']
        shots=' '.join(re.findall(r'[^.!?;,]*\b(?:camera|plano|zoom|close|travelling)\b[^.!?;,]*',plain))
        found=hits(shots,CAMERAS)
        camera=s.get('camera')
        if camera not in CAMERAS:
            camera=found[0][1] if found else 'aberto' if n==0 or place_text!=previous or talker<0 else ('close','aproxima','lateral')[n%3]
        out.append(dict(acao=action,lugar=len(places)-1,who=talker,narra=voice if off else -1,audio=s.get('audio'),objetos={str(k):v for k,v in items.items()},line=line,cast=present,camera=camera,seconds=s.get('seconds') or 0,
            moves={str(k):v for k,v in moves.items()},moods={str(k):v for k,v in moods.items()}))
        if voice>=0:speaker=voice
        cast=[i for i in present if moves.get(i)!='sai']
    return places,out

def resumo_personagem(d):
    parts=[d['especie']]+(['cabelo '+d['cabelo']] if d['cabelo']!='nenhum' else [])+([d['roupa']] if d['roupa']!='nenhum' else [])
    parts+=['quatro patas']*d['quatro']+['corpo de blocos']*d['bloco']
    return ' · '.join(parts+[a['tipo'] for a in d['acessorios']]+['voz '+('feminina' if d['voz'][0]=='F' else 'masculina')])

def resumo_cena(places,scene,actors):
    p=places[scene['lugar']]
    name=lambda i:actors[i].get('name') or 'Personagem'
    voice='narrador' if scene['who']<0 else name(scene['who'])
    if scene['narra']>=0:voice=name(scene['narra'])+' (só a voz)'
    parts=[p['nome']+' · '+p['luz']+''.join(' · '+c for c in p['clima']),'câmera '+scene['camera'],
        'em cena: '+', '.join(map(name,scene['cast'])),'fala: '+voice if scene['line'] or scene['audio'] else 'sem fala']
    # O close enquadra quem fala e quem age.
    out=[name(i) for i in scene['cast'] if i!=scene['who'] and scene['moves'].get(str(i),'parado')=='parado']
    if scene['camera']=='close' and out and len(out)<len(scene['cast']):parts.append('fora do close: '+', '.join(out))
    parts+=[name(int(i))+' '+m for i,m in list(scene['moves'].items())+list(scene['moods'].items()) if int(i) in scene['cast']]
    return ' | '.join(parts)

SOLTAS='e com de do da dos das no na nos nas ao aos o a os as um uma uns umas seu sua seus suas pelo pela num numa ate contra sem sobre sob entre'.split()

def ignorado(text,names=(),acao=False):
    """O que a descrição pede e o palco não desenha, com as palavras da pessoa.

    shortcut: acha substantivos pela posição na frase, sem dicionário; trocar por um léxico se os avisos errados incomodarem."""
    text=unicodedata.normalize('NFC',str(text or ''));plain=norm(text)
    if len(plain)!=len(text):text=plain
    out=[]
    def say(v):
        if norm(v) not in map(norm,out):out.append(v)
    def blank(m):return ' '*len(m[0])
    for m in re.finditer(r'["“”«]([^"“”»]{2,80})["“”»]',plain):say('texto “'+text[m.start(1):m.end(1)]+'”')
    plain=re.sub(r'["“”«][^"“”»]{2,80}["“”»]',blank,plain)
    if acao:plain=re.sub(r'[^.!?;,]*\b(camera|plano|zoom|close|travelling)\b[^.!?;,]*',blank,plain)
    seen={};label={}
    def mark(table,kind):
        for key,pattern in table.items():
            for m in re.finditer(rf'\b(?:{pattern})\b',plain):
                for k in range(m.start(),m.end()):seen.setdefault(k,kind);label.setdefault(k,key)
    mark({n:re.escape(n) for n in map(norm,names) if n.strip()},'nome')
    if acao:mark(ACOES,'acao');mark(EMOCOES,'acao')
    else:
        mark({k:v[0] for k,v in ESPECIES.items()},'coisa')
        for table in (ROUPAS,ACESSORIOS):mark(table,'veste')
        mark(CABELOS,'coisa')
    for table in ({k:v[0] for k,v in LUGARES.items()},ITENS,CLIMAS,dict(LUZES)):mark(table,'coisa')
    wait=not acao;verb=False;held=False;last=-9
    end=0
    for m in re.finditer(r'\w+',plain):
        at,word=m.start(),m[0]
        if re.search(r'[,;.:!?()]',plain[end:at]):
            wait=not acao;verb=False
            if re.search(r'[.!?;]',plain[end:at]):held=False
        gap=plain[end:at];before=last;end=m.end()
        kind=seen.get(at)
        if kind=='nome':wait=False;verb=True;continue
        if kind:
            if label[at] in SEGURAM:held=True
            wait=kind=='veste' or word.split()[-1] in SOLTAS;verb=False
            if plain[at:].startswith('leva'):wait=True
            continue
        if word in SOLTAS:
            wait=word!='e' or not acao
            if word not in ('de','do','da'):last=-9
            continue
        if vazia(word):
            if word!='se':verb=False
            continue
        if verb and re.search(r'(?:a|e|am|em|ndo)$',word):say(text[at:end]);verb=False;continue
        verb=False
        if not wait or acao and len(word)>3 and re.search(r'[aei]r$',word):continue
        wait=False
        if before>=0 and out and re.fullmatch(r' d[eoa]s? ',plain[before:at]):out[-1]=out[-1].replace(' (vira uma caixa)','')+text[before:end]+(' (vira uma caixa)' if out[-1].endswith('caixa)') else '')
        else:say(text[at:end]+(' (vira uma caixa)' if held else ''))
        held=False
        last=end
    return out

def avisos(actors,scenes):
    """Tudo o que o episódio pede e não vai aparecer, sem repetir."""
    names=[a.get('name') for a in actors]
    found=[w for a in actors for w in ignorado(a.get('look'),names)]
    for s in scenes:found+=ignorado(s.get('place'))+ignorado(s.get('action'),names,True)
    return list({norm(w):w for w in reversed(found)}.values())[::-1]
