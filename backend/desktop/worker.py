"""Private JSON lines transport. No network listener."""
import sys, os, tempfile, base64, re, json, shutil, traceback
from pathlib import Path
output=sys.stdout
sys.stdout=sys.stderr
from backend import ROOT as base
os.environ['PATH']=str(base/'bin')+os.pathsep+os.environ['PATH']
if (base/'hf').exists(): os.environ['HF_HOME']=str(base/'hf')
from flask import request
from werkzeug.datastructures import FileStorage,MultiDict
from backend.studio import app,pool,jobs,store
from backend.desktop import modulos as modules
pending=set()
submit=pool.submit
def tracked(*args,**kwargs):
    job=submit(*args,**kwargs)
    pending.add(job)
    job.add_done_callback(pending.discard)
    return job
pool.submit=tracked

def handle(q,tmp):
    route=q['route']
    if route=='idle':return not pending and not any(tmp.iterdir())
    if route=='/modules':return {'data':modules.status()}
    if route=='/modules/install':
        if pending:return {'error':'Aguarde o processamento terminar.'}
        return modules.install(q['body']['id'],q['body'].get('source',''))
    if modules.packs.exists() and (missing:=modules.missing(route)):
        return {'error':'Abra Módulos e instale: '+', '.join(missing)}
    token=q.get('token','')
    file=None
    if token:
        if not re.fullmatch('[a-f0-9-]{36}',token):raise ValueError()
        file=tmp/token
        if route=='cancel':
            file.unlink(missing_ok=True)
            return {}
        if route=='chunk':
            data=base64.b64decode(q['chunk'],validate=True)
            with file.open('ab') as f:
                if f.tell()+len(data)>3*1024**3:return {'error':'O limite é 3 GB.'}
                f.write(data)
            return {}
    if not route.startswith('/') or route.startswith('//'):raise ValueError()
    options=dict(environ_overrides={'chill.ipc':True},headers={'Accept':'application/json'})
    if 'form' in q:
        if route not in ('/criar','/api/diretor/clipe'):raise ValueError()
        options.update(method='POST',data=q['form'])
    elif 'body' in q:options.update(method='POST',json=q['body'])
    with app.test_request_context(route,**options):
        if file:
            if route!='/criar' and file.stat().st_size>150*1024**2:return {'error':'O limite é 150 MB.'}
            request.form
            request.environ['CONTENT_LENGTH']=str(file.stat().st_size)
            request.files=MultiDict([('file',FileStorage(file.open('rb'),filename=q['filename']))])
        resp=app.full_dispatch_request()
        try:
            if resp.status_code>=400:
                return {'error':(resp.get_json(silent=True) or {}).get('error','Confira os dados e tente novamente.')}
            if resp.is_json:return {'data':resp.get_json()}
            if route.startswith(('/video/','/previa/','/api/diretor/clipe/')):
                src=Path(resp.response.file.name).resolve(strict=True)
                if src.suffix.lower()!='.mp4' or not src.is_relative_to(base):raise ValueError()
                if q.get('download'):
                    dest=Path(q['destination'])
                    dest.mkdir(exist_ok=True,parents=True)
                    for i in range(10000):
                        target=dest/(src.name if not i else f'{src.stem} ({i}).mp4')
                        try:
                            with target.open('xb') as out:shutil.copyfileobj(resp.response.file,out)
                            return {'data':target.name}
                        except FileExistsError:continue
                return {'media':str(src)}
            raise ValueError()
        finally:resp.close()

def main():
    store.index()
    with tempfile.TemporaryDirectory(prefix='chill-') as temp:
        for line in sys.stdin:
            try:result=handle(json.loads(line),Path(temp))
            except Exception:
                traceback.print_exc()
                result={'error':'Falha no motor local. Confira os arquivos e tente novamente.'}
            print(json.dumps(result,ensure_ascii=True),file=output,flush=True)
    pool.shutdown(wait=True)
