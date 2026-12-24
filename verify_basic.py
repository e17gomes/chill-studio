from pathlib import Path
import os,subprocess as sp,tempfile,json,sys
with tempfile.TemporaryDirectory(prefix='Chill basic ') as tmp:
    p=Path(tmp)
    sp.run(['tar.exe','-xf','Distribuicao/Basico/Studio.zip','-C',tmp],check=True)
    (p/'.venv/pyvenv.cfg').write_text(f'home = {p}/runtime\ninclude-system-site-packages = false\nversion = 3.12.6\n',encoding='utf8')
    env=dict(os.environ,PATH=os.environ['SystemRoot']+'\\System32',PYTHONUTF8='1')
    python=p/'.venv/Scripts/python.exe'
    app=sp.Popen([python,'-u','desktop_worker.py'],cwd=p,env=env,stdin=sp.PIPE,stdout=sp.PIPE,text=True)
    def run(route,**args):
        app.stdin.write(json.dumps(dict(route=route,**args))+'\n')
        app.stdin.flush()
        res=json.loads(app.stdout.readline())
        print(route,str(res)[:135],flush=True)
        return res
    try:
        for route in ['/modules','/lista','/api/agenda','/api/lixeira','/api/diretor']:assert 'data' in run(route)
        assert 'error' in run('/criar',form={})
        assert run('idle')==True
        if '--full' in sys.argv:
            for key in ['video','cortes','animacao']:
                assert run('/modules/install',body=dict(id=key,source=str(Path('Distribuicao/Modulos').resolve())))['data']
            assert all(m['ready'] for m in run('/modules')['data'])
            sp.run([python,'-c','import faster_whisper,yt_dlp,cv2'],env=env,cwd=p,check=True)
            sp.run([p/'motor/voz/Scripts/python.exe','-c','import kokoro_onnx'],env=env,cwd=p,check=True)
    finally:
        app.stdin.close()
        app.wait()
print('PASS')
