import shutil, subprocess, tempfile, threading, unittest
from pathlib import Path
from flask import Flask
from backend.biblioteca import lixeira
from backend.biblioteca.catalog import Catalog
from backend.cortes import capas

DOC={'titulo':"Olá: 100% {\\ 'teste'}",'nicho':'chill','tempo':0.5,'fonte':'Arial','cor':'#ffffff',
     'contorno':'#000000','posicao':50,'tamanho':90}

class CoverTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base=Path(temp.name).resolve()
        self.project=self.base/'projetos'/('a'*32)
        (self.project/'saida/clips').mkdir(parents=True)
        (self.project/'estado').write_text('Pronto',encoding='utf8')
        self.video=self.project/'saida/clips/01_oi.mp4'
        self.video.write_bytes(b'video')
        app=Flask(__name__)
        lock=threading.Lock()
        capas.install(app,self.base,None,Catalog(self.base),lock)
        lixeira.install(app,self.base,lock)
        self.client=app.test_client()
        self.url='/api/capas/'+'a'*32+'/01_oi.mp4'

    def test_presets_validation_and_alerts(self):
        preset={k:DOC[k] for k in capas.STYLE}
        self.assertEqual(self.client.post('/api/capas/predefinicoes/novelas',json=preset).status_code,200)
        self.assertEqual(Catalog(self.base).load(self.base/'identidade.json')['novelas']['fonte'],'Arial')
        self.assertEqual(self.client.post(self.url,json={**DOC,'fonte':'x,y'}).status_code,400)
        self.assertNotIn('{\\ ',capas.ass(DOC,'#ffffff','#000000'))
        self.assertTrue(capas.alerts((0,800,1079,900),None))
        self.assertEqual(capas.alerts((300,800,700,900),[[0,0,100,100]]),[])
        self.assertIn('rosto',capas.alerts((300,800,700,900),[[400,850,100,100]])[0])

    def test_trash_takes_cover_and_edits(self):
        (self.project/'capas/01_oi').mkdir(parents=True)
        (self.project/'edicoes').mkdir()
        (self.project/'edicoes/01_oi.json').write_text('{}')
        key=self.client.post('/excluir/video/'+'a'*32+'/01_oi.mp4').json['id']
        self.assertFalse((self.project/'capas/01_oi').exists())
        self.assertTrue(self.client.post('/restaurar/'+key,json={}).json['ok'])
        self.assertTrue((self.project/'capas/01_oi').is_dir())
        self.assertTrue((self.project/'edicoes/01_oi.json').is_file())

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'precisa de FFmpeg')
    def test_preview_export_and_cache_rebuild(self):
        subprocess.run(['ffmpeg','-y','-v','error','-f','lavfi','-i','testsrc=s=540x960:d=2','-pix_fmt','yuv420p',str(self.video)],check=True)
        first=self.client.post(self.url,json=DOC)
        self.assertEqual(first.status_code,200)
        self.assertEqual(first.json['alertas'],[])
        self.assertEqual(self.client.post(self.url+'/exportar',json={'formato':'png'}).status_code,200)
        self.assertTrue((self.project/'capas/01_oi/01_oi-capa.png').read_bytes().startswith(b'\x89PNG'))
        shutil.rmtree(self.project/'cache')
        for route in ('/previa','/quadro/0'):
            response=self.client.get(self.url.replace('/api/','/midia/')+route)
            self.assertEqual(response.status_code,200)
            response.close()
        self.assertEqual(self.client.get(self.url).json['capa']['titulo'],DOC['titulo'])

if __name__=='__main__':unittest.main()
