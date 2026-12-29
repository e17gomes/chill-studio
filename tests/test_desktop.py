"""Exercise startup, Host guard, and shutdown without touching the production port."""
import http.client
import subprocess
import sys
from pathlib import Path

child_code = """
import time
from backend.web import servidor as desktop
from waitress import create_server
def isolated(app, **options):
    options["port"]=0
    server=create_server(app, **options)
    print(server.effective_port, flush=True)
    return server
desktop.create_server=isolated
@desktop.app.get('/test-work')
def work():
    def complete():
        time.sleep(1.5)
        print('complete',flush=True)
    desktop.pool.submit(complete)
    return 'queued'
desktop.main()
"""

def test():
    proc=subprocess.Popen([sys.executable,'-c',child_code],cwd=Path(__file__).resolve().parent.parent,
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,creationflags=0x08000000)
    try:
        port=int(proc.stdout.readline())
        conn=http.client.HTTPConnection('127.0.0.1',port,timeout=10)
        def fetch(route,host='localhost:8787'):
            conn.request('GET',route,headers={'Host':host})
            response=conn.getresponse()
            return response.status,response.read()
        assert fetch('/','untrusted.invalid')[0]==403
        for route in ['/','/agenda','/criacoes','/dark','/contas','/lixeira']:
            status,body=fetch(route)
            assert status==200 and b'<title>Chill Studio</title>' in body
        assert fetch('/test-work')[0]==200
        proc.stdin.close()
        assert proc.wait(timeout=15)==0
        assert proc.stdout.read().strip()==b'complete'
        conn.close()
        print('OK: six routes, Host guard, queued work and clean EOF shutdown')
    finally:
        if proc.poll() is None:proc.terminate()

if __name__=='__main__':
    test()

