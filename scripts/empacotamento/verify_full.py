from pathlib import Path
import tempfile,subprocess as sp,os,json
with tempfile.TemporaryDirectory(prefix='chill-package-') as d:
    root=Path(d)
    sp.run(['tar.exe','-xf','Instalador/Studio.zip','-C',d],check=True)
    for v in ('.venv','motor/voz'):
        (root/v/'pyvenv.cfg').write_text(f'home = {root}/runtime\ninclude-system-site-packages = false\nversion = 3.12.6\n',encoding='utf8')
    env=dict(os.environ,PATH=os.environ['SystemRoot']+'\\System32',PYTHONUTF8='1')
    for v,cmd in [('.venv','import backend.studio,faster_whisper,yt_dlp;print("core OK")'),('motor/voz','import kokoro_onnx;print("voice OK")')]:
        sp.run([root/v/'Scripts/python.exe','-c',cmd],cwd=d,env=env,check=True)
    result=sp.run([root/'.venv/Scripts/python.exe','desktop_worker.py'],cwd=d,env=env,input='{"route":"/lista"}\n',text=True,capture_output=True)
    print(result.stdout,result.stderr)
    assert json.loads(result.stdout)['data']==[]
