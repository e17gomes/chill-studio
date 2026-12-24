"""Refresh the desktop executable while preserving the compressed offline runtime."""
from pathlib import Path
import zipfile,shutil
exe=Path('frontend/src-tauri/target/release/chill-studio.exe')
archive=Path('Instalador/Studio.zip')
tmp=archive.with_suffix('.new.zip')
with zipfile.ZipFile(archive) as z:
    assert z.namelist()[-2:]==['Chill Studio.exe','DESKTOP.md']
shutil.copyfile(archive,tmp)
with zipfile.ZipFile(tmp,'a',zipfile.ZIP_DEFLATED) as z:
    z.start_dir=z.getinfo('Chill Studio.exe').header_offset
    for removed in z.filelist[-2:]:del z.NameToInfo[removed.filename]
    del z.filelist[-2:]
    z.write(exe,'Chill Studio.exe')
    z.write('docs/DESKTOP.md','DESKTOP.md')
with zipfile.ZipFile(tmp) as z:
    assert z.read('Chill Studio.exe')==exe.read_bytes()
    assert z.testzip() is None
    print(sum(i.file_size for i in z.infolist()),tmp.stat().st_size,exe.stat().st_size)
tmp.replace(archive)
