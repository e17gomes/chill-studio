"""Diálogo rápido: só as falas, com duplas prontas no mesmo palco de Com roteiro."""
import re
from backend.criacoes import visual

# dupla: (nome, descrição) de A e de B
DUPLAS={
 'amigos':(('Bia','menina, cabelo longo castanho, vestido amarelo, laço vermelho'),('Leo','menino, cabelo cacheado preto, camisa azul, calça bege, mochila verde')),
 'bichos':(('Mel','gata laranja, vestido roxo, laço amarelo'),('Tobi','cachorro marrom, jaqueta vermelha, boné azul')),
 'floresta':(('Nina','coelha branca, vestido rosa, óculos'),('Rui','raposa laranja, camisa verde, cachecol amarelo')),
 'espaco':(('Zuri','alien verde, robe roxo'),('Pino','robô azul, antenas amarelas, gravata vermelha')),
}
VISUAIS=('2d','roblox','minecraft')
LUGARES={'dia':'parque de dia','floresta':'floresta','noite':'cidade à noite','praia':'praia','cidade':'cidade de dia'}
PISTAS=(('praia',r'praia|mar|oceano|areia|ondas?|litoral'),('floresta',r'florestas?|selva|arvores?|bosque'),
 ('noite',r'noites?|escuro|lua|madrugada'),('cidade',r'cidades?|ruas?|predios?|avenida|bairro|praca'),('dia',r'dia|manha|sol|amanhecer'))

def montar(falas,dupla,cenario='auto',plano=None):
    """[(quem, texto, voz)], com quem 0, 1 ou 2 (narrador), vira elenco, lugares e cenas do palco."""
    actors=[dict(name=n,look=l) for n,l in DUPLAS[dupla]]
    names=[a['name'] for a in actors]
    where='dia' if cenario=='auto' else cenario
    scenes=[]
    for i,(who,text,_) in enumerate(falas):
        plain=visual.norm(text)
        if cenario=='auto':
            where=plano[i] if plano else next((k for k,p in PISTAS if re.search(rf'\b(?:{p})\b',plain)),where)
        mood=visual.hits(plain,visual.EMOCOES)
        scenes.append(dict(line=text,place=LUGARES[where],who='N' if who==2 else names[who],cast=names,
            mood=mood[0][1] if mood else 'surpreso' if '!' in text else ''))
    places,scenes=visual.resolver(actors,scenes)
    for s,(_,_,voice) in zip(scenes,falas):s.update(voz=voice,tom=1)
    return [visual.personagem(a) for a in actors],places,scenes
