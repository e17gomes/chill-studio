"""Receitas de canal (skills): o que muda de um nicho para o outro. São só dados, para criar, trocar e vender sem mexer no programa."""
import re

FONTES=('Arial Black','Impact','Bahnschrift','Georgia','Segoe UI')
CORES=('frio','quente','vivo','sombrio','suave')
TEXTOS=dict(nome=60,publico=300,promessa=300,tom=500,cuidado=600,imagem=500,trilha=60,narracao=300)

def r(id,nome,publico,promessa,tom,estruturas,cuidado,imagem,trilha,narracao,cor,fonte,voz,tratamento,corte=3.2,fatos=True):
    return dict(id=id,nome=nome,publico=publico,promessa=promessa,tom=tom,estruturas=estruturas,cuidado=cuidado,imagem=imagem,trilha=trilha,
        narracao=narracao,cor=cor,fonte=fonte,voz=voz,tratamento=tratamento,corte=corte,fatos=fatos)

PRONTAS=[
 r('misterios','Mistérios reais','Quem gosta de caso sem resposta e fica até o fim para tirar a própria conclusão.',
   'Um caso verdadeiro e estranho, contado com as pistas na ordem certa.',
   'Contido e curioso. Mostra a pista e deixa a pessoa desconfiar. Nunca grita.',
   ['Abra no momento em que alguém percebe que algo está errado; volte ao começo; três pistas que não combinam; a explicação oficial; o que ela não explica.',
    'Abra por um objeto encontrado; de quem era; o que aconteceu até ali; a teoria mais aceita; a pergunta que sobra.',
    'Abra com o que todo mundo acredita; mostre o registro que contradiz; reconstrua a noite; termine no detalhe mais incômodo.',
    'Conte pelos olhos de quem investigou: o que recebeu, o que achou, o que escreveu no relatório e o que deixou de fora.'],
   'Separe fato, hipótese e lenda na própria fala ("o relatório diz", "uma teoria é"). Não acuse pessoas.',
   'cinematic moody photograph, cold blue and amber light, film grain, deep shadows, fog','dark ambient','calm, low and intriguing storytelling, slightly slow','ffd34d','Arial Black','Charon','frio'),
 r('historia','História que não te contaram','Curiosos de 18 a 45 anos que acharam história chata na escola.',
   'Um episódio histórico com consequência, contado como cena e não como aula.',
   'Conversa direta, concreta, com números e nomes. Ironia leve quando couber.',
   ['Abra com uma decisão absurda; quem decidiu e por quê; o efeito em cadeia; o que mudou até hoje.',
    'Abra comparando com algo de hoje; volte à época; mostre como era de verdade; feche com a herança que ficou.',
    'Abra com um erro pequeno; acompanhe o erro crescer; o dia do desastre; a lição que alguém escreveu.',
    'Siga uma pessoa comum dentro do grande acontecimento: manhã, meio e fim do mesmo dia.'],
   'Datas, nomes e números só se estiverem nos fatos. Sem frase famosa atribuída sem fonte. Sem exaltar violência.',
   'historically accurate painterly realism, period clothing and architecture, warm natural light, rich texture','cinematic orchestral','confident documentary narrator, warm','ffb84d','Bahnschrift','Orus','quente'),
 r('ciencia','Ciência e espaço','Gente curiosa que compartilha o que a fez pensar.',
   'Uma ideia difícil explicada com uma imagem que ninguém esquece.',
   'Encantado e simples. Uma ideia por frase. Compara com coisas do dia a dia.',
   ['Abra com um número impossível de imaginar; traduza em algo de casa; explique o porquê; aumente a escala mais uma vez.',
    'Abra com "e se"; siga o que aconteceria em 1 segundo, 1 hora e 1 ano; volte ao que é real hoje.',
    'Abra com um mito comum; derrube com um experimento; mostre o que acontece de verdade; deixe uma dúvida aberta da ciência.',
    'Abra com a descoberta por acidente; o que o cientista esperava; o que viu; para que serve hoje.'],
   'Diga quando algo é estimativa ou hipótese. Nada de cura, dieta ou conselho de saúde.',
   'breathtaking scientific visualization, photoreal, high contrast, crisp detail, dark background with vivid accent light','space ambient','curious and amazed, clear diction','5fd7ff','Bahnschrift','Puck','vivo',2.8),
 r('mente','Mente e comportamento','Adultos que querem entender por que agem como agem.',
   'Um estudo ou efeito psicológico que a pessoa reconhece na própria vida.',
   'Próximo, calmo, fala com "você". Sem autoajuda e sem diagnóstico.',
   ['Abra com uma situação que todo mundo já viveu; dê o nome do efeito; conte o experimento; mostre onde ele aparece hoje.',
    'Abra com o resultado estranho de um experimento; como foi feito; o que se achava antes; o limite do estudo.',
    'Abra com uma pergunta para a pessoa responder agora; explique a resposta mais comum; mostre o truque do cérebro.',
    'Conte a história de um caso clássico; o que ele mudou; o que os pesquisadores discutem até hoje.'],
   'Sem diagnóstico, tratamento ou promessa. Cite o estudo só se estiver nos fatos e avise se foi contestado.',
   'surreal minimalist conceptual photography, single subject, soft directional light, muted palette with one strong color','calm piano ambient','intimate, soft and thoughtful','c6a6ff','Segoe UI','Kore','suave'),
 r('dinheiro','Histórias do dinheiro','Quem se interessa por riqueza, golpes e quedas, mas foge de aula de economia.',
   'Como uma fortuna, uma bolha ou um golpe nasceu e desabou.',
   'Ágil, com tensão de suspense e números redondos. Mostra a ganância sem julgar.',
   ['Abra com o valor perdido; quem perdeu; como parecia genial no começo; o primeiro sinal ignorado; a queda.',
    'Abra no auge; mostre o truque por trás; quem desconfiou; o dia em que acabou.',
    'Abra com um objeto barato que virou fortuna; por que as pessoas pagaram; quando pararam; quem ficou com ele.',
    'Compare duas pessoas com a mesma chance: a decisão de cada uma e onde terminaram.'],
   'É história, não conselho: nada de dica de investimento, promessa de ganho ou recomendação. Não acuse empresa ou pessoa viva além dos fatos.',
   'dramatic editorial photography, green and gold accents, glass and marble reflections, high contrast','tense electronic','brisk, confident and suspenseful','7dff9a','Arial Black','Fenrir','frio',2.8),
 r('empresas','Bastidores das marcas','Quem gosta de negócios, tecnologia e histórias de fracasso e virada.',
   'A decisão de bastidor que fez ou quebrou uma empresa conhecida.',
   'Esperto e rápido, como quem conta uma fofoca bem apurada.',
   ['Abra com a recusa que custou bilhões; a reunião; o motivo que parecia bom; o que o rival fez.',
    'Abra com um produto que ninguém queria; a mudança improvável; o ponto de virada; o preço disso.',
    'Abra com o detalhe do logotipo, nome ou embalagem; de onde veio; o que ele esconde.',
    'Conte a queda de trás para a frente: do último dia até a primeira decisão errada.'],
   'Só fatos com fonte. Sem insinuar crime. Não use logotipo gerado.',
   'cinematic corporate still life, neon and daylight mix, shallow depth of field, no logos','minimal electronic','energetic, witty and clear','ff8f5a','Bahnschrift','Puck','vivo',2.6),
 r('natureza','Natureza brutal','Público amplo, de criança a avó: o nicho mais fácil de compartilhar.',
   'Um animal ou lugar com um truque que parece mentira.',
   'Espanto honesto, humor seco. Mostra o animal como personagem.',
   ['Abra com o golpe final; quem é o bicho; a vida difícil que explica o truque; como funciona; quem consegue vencê-lo.',
    'Abra com um lugar onde nada deveria viver; quem vive; como consegue; o que aconteceria com você ali.',
    'Coloque dois animais frente a frente; a vantagem de cada um; o que acontece de verdade.',
    'Siga um único dia do animal, hora por hora, até a hora mais perigosa.'],
   'Sem sofrimento gratuito. Comportamento e números só se estiverem nos fatos.',
   'award-winning wildlife photography, dramatic natural light, extreme detail, telephoto','nature cinematic','lively, amazed and warm','b6f25c','Arial Black','Aoede','vivo',2.8),
 r('terror','Contos de terror','Quem ouve história de medo antes de dormir.',
   'Uma ficção curta com um final que muda tudo o que foi dito.',
   'Primeira pessoa, frases simples, detalhes banais que vão ficando errados.',
   ['Comece numa rotina banal; um detalhe fora do lugar; a pessoa explica o detalhe; o detalhe volta pior; a última frase inverte a história.',
    'Comece com uma regra que não pode ser quebrada; o motivo bobo para quebrar; a primeira consequência; a regra era para proteger outra pessoa.',
    'Conte por mensagens, recados ou gravações achadas em ordem; o último recado foi escrito por outra mão.',
    'Comece pelo fim, com calma demais; volte uma noite; mostre por que o narrador está calmo.'],
   'É ficção: diga "conto" na descrição. Sem sangue explícito, crianças feridas, suicídio ou crime real.',
   'unsettling analog horror photograph, dim practical light, empty rooms, 35mm grain, subtle wrongness','horror ambient','whispered, slow and uneasy','ff5a5a','Georgia','Charon','sombrio',3.8,False),
]

def validar(x):
    """Receita vinda de fora: só os campos conhecidos, com tamanho e formato certos. Erro explica o campo."""
    if not isinstance(x,dict):raise ValueError('A skill precisa ser um objeto JSON.')
    out={}
    for k,limite in TEXTOS.items():
        v=x.get(k)
        if not isinstance(v,str) or not 0<len(v.strip())<=limite:raise ValueError(f'Confira o campo "{k}": texto de até {limite} letras.')
        out[k]=v.strip()
    e=x.get('estruturas')
    if not isinstance(e,list) or not 2<=len(e)<=12 or any(not isinstance(v,str) or not 0<len(v.strip())<=600 for v in e):
        raise ValueError('Confira "estruturas": de 2 a 12 textos. Com uma só, todo vídeo sai igual.')
    if not re.fullmatch('[0-9a-fA-F]{6}',str(x.get('cor'))):raise ValueError('Confira "cor": seis letras ou números, como ffd34d.')
    if x.get('fonte') not in FONTES:raise ValueError('Confira "fonte": '+', '.join(FONTES)+'.')
    if x.get('tratamento') not in CORES:raise ValueError('Confira "tratamento": '+', '.join(CORES)+'.')
    if not re.fullmatch('[A-Za-z]{2,20}',str(x.get('voz'))):raise ValueError('Confira "voz": o nome de uma voz do Gemini, como Charon.')
    if type(x.get('corte')) not in (int,float) or not 1.5<=x['corte']<=8:raise ValueError('Confira "corte": segundos por imagem, de 1.5 a 8.')
    if type(x.get('fatos')) is not bool:raise ValueError('Confira "fatos": true para temas reais, false para ficção.')
    return dict(out,estruturas=[v.strip() for v in e],cor=x['cor'].lower(),fonte=x['fonte'],voz=x['voz'],tratamento=x['tratamento'],corte=x['corte'],fatos=x['fatos'])
