import zipfile,json,hashlib,contextlib,shutil
from pathlib import Path
root=Path('Distribuicao')
packs=root/'Modulos'

def group(name):
    if name.startswith('bin/'):return 'video'
    if name.startswith('motor/') and name!='motor/roles.py':return 'animacao'
    if name.startswith(('hf/','clipsmith/')):return 'cortes'
    if name.startswith('.venv/Lib/site-packages/'):
        key=name.split('/')[3].lower().split('-')[0]
        if key in ('flask','jinja2','click','waitress','markupsafe','werkzeug','itsdangerous','blinker','colorama','win32','pywin32.pth','pywin32_system32','pywin32_bootstrap.py','pythoncom.py','win32com'):return 'base'
        # Voz online do Canal dark: pequena, funciona sem o módulo de cortes.
        if key.removesuffix('.py') in ('edge_tts','aiohttp','aiohappyeyeballs','aiosignal','attr','attrs','frozenlist','multidict','propcache','yarl','idna','certifi','tabulate','typing_extensions'):return 'base'
        if key in ('pythonwin','pywin32.chm','playwright','greenlet','pytest'):return None
        return 'cortes'
    return 'base'

def app_files():
    return [Path('desktop_worker.py'),*sorted(Path('backend').rglob('*.py'))]

if __name__=='__main__':
    packs.mkdir(parents=True,exist_ok=True)
    with contextlib.ExitStack() as stack:
        archives={k:stack.enter_context(zipfile.ZipFile(packs/(k+'.zip'),'w',zipfile.ZIP_DEFLATED,compresslevel=1)) for k in ('animacao','video','cortes')}
        with zipfile.ZipFile('Instalador/Studio.zip') as src:
            for info in src.infolist():
                kind=group(info.filename)
                if kind in archives:
                    with src.open(info) as f,archives[kind].open(info.filename,'w') as out:shutil.copyfileobj(f,out,1024*1024)
    manifest={}
    for k in archives:
        path=packs/(k+'.zip')
        with zipfile.ZipFile(path) as z,path.open('rb') as f:
            manifest[k]=dict(size=sum(i.file_size for i in z.infolist()),sha256=hashlib.file_digest(f,'sha256').hexdigest())
    print(manifest)
    (root/'modules.json').write_text(json.dumps(manifest))