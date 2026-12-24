from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
files='studio agenda ajustes cenas diretor legendas_post lixeira palco publicar catalog desktop_worker'.split()
with ZipFile('Instalador/Studio.zip','a',compression=ZIP_DEFLATED) as z:
    if 'fila/' not in z.namelist():raise RuntimeError('Pacote incompleto')
    if 'Chill Studio.exe' in z.namelist():raise RuntimeError('Pacote já finalizado')
    for name in files:z.write(name+'.py')
    z.write('frontend/src-tauri/target/release/chill-studio.exe','Chill Studio.exe')
    z.write('DESKTOP.md')
    assert not any(f.startswith(('projetos/','lixeira/','direcao/','fila/')) and not f.endswith('/') or f.endswith(('.dpapi','.sqlite3','.env')) for f in z.namelist())
