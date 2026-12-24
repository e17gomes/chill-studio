from zipfile import ZipFile,ZIP_DEFLATED
from split_runtime import app_files
with ZipFile('Instalador/Studio.zip','a',compression=ZIP_DEFLATED) as z:
    if 'fila/' not in z.namelist():raise RuntimeError('Pacote incompleto')
    if 'Chill Studio.exe' in z.namelist():raise RuntimeError('Pacote já finalizado')
    for f in app_files():z.write(f)
    z.write('frontend/src-tauri/target/release/chill-studio.exe','Chill Studio.exe')
    z.write('docs/DESKTOP.md','DESKTOP.md')
    assert not any(f.startswith(('projetos/','lixeira/','direcao/','fila/')) and not f.endswith('/') or f.endswith(('.dpapi','.sqlite3','.env')) for f in z.namelist())
