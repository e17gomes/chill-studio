"""Filtro de linguagem para a linha do tempo final dos cortes."""
import re
import unicodedata
import json

WORDS = re.compile(r"(?:porras?|caralhos?|merdas?|bostas?|putas?|putos?|putaria|putaquepariu|putaco|cacetes?|bucetas?|bocetas?|pirocas?|cus?|cuzoes|cuzao|arrombad[oa]s?|desgracad[oa]s?|babacas?|escrot[oa]s?|otari[oa]s?|viados?|vadias?|vagabund[oa]s?|corno[s]?|foder|foda(?:se|s)?|fod[ei]u|fod[ei]r|fodid[oa]s?|fodendo|fud[ei]u|fud[ei]r|fudid[oa]s?|fudendo|fode|fodo|fodem|fud[ae]|fodase|filhadaputa|fdp|vsf|vtmnc|pqp|krl|punheta[s]?|sacanagem)")
def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFD',s.lower()) if not unicodedata.combining(c))
def clean(words,dur):
    spans=[]
    previous=''
    for w in words:
        def sub(m):
            nonlocal previous
            term=norm(m[0])
            bad=WORDS.fullmatch(term) or (term in ('rola','rolas','pau') and previous in ('a','as','minha','sua','na','da','essa','meu','o','no','do'))
            previous=term
            if not bad:return m[0]
            a=round(max(0,w['start']-.090),3)
            b=round(min(dur,w['end']+.100),3)
            if spans and a<=spans[-1][1]:spans[-1][1]=max(spans[-1][1],b)
            else:spans.append([a,b])
            return m[0][0]+'*'*max(2,len(term)-1)
        w['word']=re.sub(r'[^\W\d_]+',sub,w['word'])
    return spans
def masked(text):
    tmp=[dict(word=text,start=0,end=1)]
    clean(tmp,1)
    return tmp[0]['word']
def mute(spans):
    expr='+'.join(f'between(t,{a:.3f},{b:.3f})' for a,b in spans)
    return "asetnsamples=n=240:p=0,volume=0:enable='"+expr+"'"

