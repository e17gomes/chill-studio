"""Texto que a pessoa copia e manda para qualquer IA devolver uma série pronta para importar."""
import json
from backend.criacoes import visual

# Palavras que o Studio só reconhece dentro de uma expressão.
FRASES={'laranja':'cabeça de laranja','manga':'cabeça de manga','longo':'cabelo longo','curto':'cabelo curto','rabo':'rabo de cavalo',
        'nenhum':'careca','arcoiris':'arco-íris','bone':'boné','limao':'limão','maca':'maçã','leao':'leão','passaro':'pássaro',
        'dragao':'dragão','unicornio':'unicórnio','robo':'robô','trancas':'tranças','macacao':'macacão','oculos':'óculos',
        'chapeu':'chapéu','laco':'laço','arvore':'árvore','predio':'prédio','vulcao':'vulcão','tumulo':'túmulo','sofa':'sofá',
        'luminaria':'luminária','fogao':'fogão','bau':'baú','laboratorio':'laboratório','escritorio':'escritório','espaco':'espaço',
        'cemiterio':'cemitério'}

EXEMPLO=dict(series='A Lua de Lia',visual='2d',kind='animacoes',
    actors=[dict(name='Lia',look='Coelha branca pequena, vestido amarelo, laço rosa e óculos',voice='feminina e aguda'),
            dict(name='Nico',look='Robô azul com capa vermelha',voice='masculina e grave')],
    episodes=[dict(title='A lua sumiu',memory='A lua desapareceu e havia um bilhete na janela. Falta saber quem escreveu.',scenes=[
        dict(place='Cozinha azul à noite, com janela e mesa',action='Lia entra correndo e aponta para a janela.',who='Lia',
             line='Nico, a lua sumiu!',cast=['Lia','Nico'],camera='aproxima',move='corre',mood='medo',seconds=0),
        dict(place='',action='Nico olha para Lia, surpreso.',who='Nico',line='Então alguém roubou a noite.',cast=['Lia','Nico'],
             camera='close',move='',mood='surpreso',seconds=0),
        dict(place='Floresta escura com vagalumes',action='Lia e Nico andam entre as árvores.',who='N',
             line='E eles seguiram a única luz que restava.',cast=['Lia','Nico'],camera='lateral',move='anda',mood='',seconds=0)])])

def lista(*tabelas):return ', '.join(FRASES.get(k,k) for t in tabelas for k in t)

def texto():
    return f"""MINHA IDEIA (escreva aqui antes de enviar para a IA)
História:
Visual (2D, 3D, Roblox ou Minecraft):
Público (infantil ou novela):
Quantos episódios:

==================================================
INSTRUÇÕES PARA A IA
==================================================
Você vai escrever uma série de vídeos verticais curtos para o Chill Studio a partir da ideia acima.
Se a história estiver em branco, pergunte antes de escrever. O que mais faltar, decida você.
Responda SOMENTE com um JSON válido, sem comentários e sem texto antes ou depois. Entregue tudo em um único bloco de código, fácil de copiar.

COMO ESCREVER
- De 6 a 10 cenas por episódio: gancho na primeira fala, conflito, virada e suspense no fim.
- Falas curtas, em português do Brasil. Mude de lugar quando a história pedir.
- Use os mesmos nomes de personagem em actors, who, cast e action.

CAMPOS DA SÉRIE
- series: nome da série, até 60 caracteres.
- visual: "2d" (desenho com contorno), "3d", "roblox" (bonecos de blocos de plástico) ou "minecraft" (mundo de cubos em pixels).
- kind: "animacoes" (infantil) ou "novelas" (adulto).
- actors: de 1 a 20 personagens.
  - name: até 40 caracteres.
  - look: espécie, cores, cabelo, roupa e acessórios. Só aparência, sem personalidade. Para um bicho andar em quatro patas, escreva "de quatro patas".
  - voice: feminina ou masculina, e grave ou aguda.
- episodes: um ou mais episódios.

CAMPOS DO EPISÓDIO
- title: até 80 caracteres.
- memory: até 600 caracteres. O que aconteceu e o que ficou em aberto.
- scenes: de 1 a 100 cenas.

CAMPOS DA CENA
- place: o lugar, com objetos, cores, hora e clima. Use "" para continuar no lugar da cena anterior.
- action: o que se vê, em uma frase com o nome do personagem. Até 1000 caracteres.
- who: nome de quem fala, ou "N" para narrador.
- line: só a fala, sem o nome na frente. Até 300 caracteres. Use "" para silêncio.
- cast: nomes de quem aparece, até 4. Se who não estiver em cast, só a voz dele é ouvida (narração).
- camera: {', '.join(visual.CAMERAS)} ou "".
- move: parado, {', '.join(visual.ACOES)} ou "".
- mood: neutro, {', '.join(visual.EMOCOES)} ou "".
- seconds: duração da cena sem fala: 4, 6 ou 8. Com fala use 0, a cena dura o tempo da fala.
segura, entrega, encaixa e morde mostram o objeto como uma caixa, na cor escrita em action ("segura uma peça azul"). anda atravessa a cena.
Em camera, move e mood, "" deixa o Studio escolher.

O QUE O STUDIO SABE DESENHAR
Use estas palavras em look, place e action. O que estiver fora da lista é ignorado no desenho.
- Espécies: humano (menina, menino, mulher, homem), {lista(visual.ESPECIES)}.
- Cabelo: {lista(visual.CABELOS)}.
- Roupas: {lista(visual.ROUPAS)}.
- Acessórios: {lista(visual.ACESSORIOS)}.
- Tamanho: gigante, alto, pequeno, bebê, gordinho, magro.
- Cores: vermelho, azul, azul-marinho, azul-petróleo, azul-claro, turquesa, verde, verde-sálvia, verde-escuro, verde-claro, mostarda, amarelo, laranja, roxo, lilás, rosa, vinho, marrom, bege, preto, branco, cinza, dourado, prateado, loiro, ruivo.
- Lugares: {lista(visual.LUGARES)}.
- Objetos do lugar: {lista(visual.ITENS)}.
- Clima: {lista(visual.CLIMAS)}.
- Hora: dia, noite, penumbra, entardecer.

MODELO (troque o conteúdo e mantenha o formato)
{json.dumps(EXEMPLO,ensure_ascii=False,indent=2)}
"""
