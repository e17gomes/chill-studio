"""Livro de gastos de cada projeto: anota antes de chamar, então uma queda no meio não esconde a cobrança."""
import json, threading, urllib.error
from contextlib import contextmanager
from datetime import datetime, timezone
from types import SimpleNamespace

trava=threading.Lock()

class Limite(ValueError):
    """O limite de gasto do projeto não deixa fazer a chamada."""

def _ler(p):
    f=p/'custos.json'
    # Arquivo ilegível para tudo: zerar o livro liberaria gasto acima do limite.
    return json.loads(f.read_text(encoding='utf8')) if f.exists() else dict(limite=None,estimativa=0,itens=[])

def _gravar(p,d):
    p.mkdir(parents=True,exist_ok=True)
    tmp=p/'custos.novo.json';tmp.write_text(json.dumps(d,ensure_ascii=False,indent=1),encoding='utf8');tmp.replace(p/'custos.json')

def total(d):return round(sum(x['custo'] for x in d['itens']),6)

def ler(p):
    with trava:d=_ler(p)
    return dict(d,total=total(d))

def mudar(p,**k):
    """Troca limite ou estimativa, ou soma `itens` vindos de outro livro."""
    with trava:
        d=_ler(p);d['itens']+=k.pop('itens',[]);d.update(k);_gravar(p,d)

def cobrada(e):
    """Recusa por HTTP e falta de conexão não geram cobrança. Na dúvida, conta como gasto."""
    while e:
        if isinstance(e,urllib.error.HTTPError):return False
        if isinstance(e,urllib.error.URLError):return isinstance(e.reason,TimeoutError)
        e=e.__cause__
    return True

@contextmanager
def pagar(p,servico,etapa,custo,quantidade=1,unidade='imagem'):
    """Reserva `custo` em dólares. Quem chama pode corrigir `x.custo` e marcar `x.aceito` quando o serviço já começou."""
    x=SimpleNamespace(custo=custo,aceito=False)
    if p is None:
        yield x
        return
    with trava:
        d=_ler(p)
        if custo and d['limite'] is not None and total(d)+custo>d['limite']+1e-9:
            raise Limite(f"O limite de US$ {d['limite']:.2f} deste vídeo não deixa pagar por mais: já foram US$ {total(d):.2f}.")
        n=len(d['itens'])
        d['itens'].append(dict(em=datetime.now(timezone.utc).isoformat(timespec='seconds'),servico=servico,etapa=etapa,quantidade=quantidade,unidade=unidade,resultado='sem resposta',custo=custo))
        _gravar(p,d)
    def fechar(resultado,valor):
        with trava:
            d=_ler(p);d['itens'][n].update(resultado=resultado,custo=round(valor,6));_gravar(p,d)
    try:yield x
    except Exception as e:
        fechar('falha',x.custo if x.aceito or cobrada(e) else 0)
        raise
    fechar('ok',x.custo)
