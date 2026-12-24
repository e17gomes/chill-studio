"""Sugestões locais de título e descrição para o painel."""
import json
import re
import textwrap
from collections import Counter
from pathlib import Path

def shorten(s,limit):
    return textwrap.shorten(s,width=limit,placeholder='…')

def suggest(text,source=''):
    text=' '.join(text.split())
    source=shorten(source,72)
    sentences=[]
    for part in re.split(r'(?<=[?!.])\s+',text):
        part=re.sub(r'^(?:(?:tipo|então|assim|aí|e aí|né|bom|olha só|cara|pô|tá ligado)[, ]+)+','',part,flags=re.I).strip()
        if len(part)<12 or re.search(r'\b(link na descrição|se inscrev\w*|deixa o like|patrocínio|valeu galera)\b',part,re.I):
            continue
        sentences.append(part[:1].upper()+part[1:])
    def terms(s):
        return set(re.findall(r'\b[a-zÀ-ÿ]{4,}|\d+',s.lower()))-set('você para como isso aquilo quando porque gente muito mais mesmo está esse essa aqui sobre tudo fazer coisa então também acho agora pelo pela'.split())
    counts=Counter(w for s in sentences for w in terms(s))
    def score(s):
        words=terms(s)
        return (min(len(words),7)+sum(min(counts[w]-1,2) for w in words)+
                4*bool(re.search(r'\d|quanto|como |por que|mil |dinheiro|nunca|erro|segredo',s,re.I))+
                4*s.endswith('?')-abs(len(s)-55)/12-5*bool(re.match('^(Ele |Ela |Isso |Mas |E aí)',s)))
    ranked=sorted(sentences,key=score,reverse=True)
    if not ranked:
        return dict(titulo=source or shorten(text,74) or 'Novo corte',texto=shorten(text,150))
    hook=next((s for s in ranked if len(s)<=80),ranked[0])
    idx=sentences.index(hook)
    rest=[s for s in ranked if s!=hook and len(s)>20]
    def related(s):
        distance=sentences.index(s)-idx
        return score(s)+3*len(terms(s)&terms(hook))+6*(distance==1)-abs(distance)
    desc=max(rest,key=related) if rest else (hook if len(hook)>80 else '')
    title=shorten(hook.rstrip('.'),78)
    if not desc and source and source.casefold()!=title.casefold():
        title,desc=source,hook
    return dict(titulo=title,texto=shorten(desc,155))

def copy_for(p):
    project=p.parents[2]
    custom=project/'publicacoes.json'
    if custom.exists():
        item=json.loads(custom.read_text(encoding='utf8')).get(p.name)
        if item:return item
    script=project/'roteiro.json'
    if script.exists():
        j=json.loads(script.read_text(encoding='utf8'))
        from motor.roles import parts
        return dict(titulo=j['titulo'],texto=shorten(' '.join([s for _,s,_ in parts(j)][:2]),150))
    subs=p.with_suffix('.srt')
    text=''
    if subs.exists():
        text=' '.join(line.strip() for line in subs.read_text(encoding='utf-8-sig',errors='replace').splitlines()
                      if '-->' not in line and not line.strip().isdigit())
    name=(project/'nome').read_text(encoding='utf8')
    if name.startswith('https://'):
        meta=project/'saida/meta.json'
        name=json.loads(meta.read_text(encoding='utf8')).get('title','') if meta.exists() else ''
    else:
        name=Path(name).stem.replace('_',' ')
    return suggest(text,name)

