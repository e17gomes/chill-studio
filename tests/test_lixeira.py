import json, tempfile, threading, unittest
from pathlib import Path
from flask import Flask
from backend.biblioteca import lixeira

class TrashTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base=Path(temp.name).resolve()
        self.q=base/'fila'
        self.q.mkdir()
        self.project=base/'projetos'/('a'*32)
        self.project.mkdir(parents=True)
        (self.project/'nome').write_text('Teste')
        (self.project/'estado').write_text('Processando')
        app=Flask(__name__)
        lixeira.install(app,base,threading.Lock())
        self.client=app.test_client()

    def test_locked_and_shared(self):
        video=self.q/'same.mp4'
        video.write_bytes(b'video')
        for network,status in [('youtube','Rascunho'),('tiktok','Agendado')]:
            (self.q/(network+'.json')).write_text(json.dumps(dict(arquivo=video.name,titulo='Teste',rede=network,status=status)))
        self.assertEqual(self.client.post('/excluir/rascunho/tiktok').status_code,409)
        key=self.client.post('/excluir/rascunho/youtube').json['id']
        self.assertEqual(self.client.post('/apagar/'+key,json={'confirmar':'wrong'}).status_code,400)
        self.assertTrue(self.client.post('/apagar/'+key,json={'confirmar':key}).json['ok'])
        self.assertEqual(video.read_bytes(),b'video')
        self.assertTrue((self.q/'tiktok.json').exists())

    def test_boundaries(self):
        self.assertEqual(self.client.post('/excluir/projeto/'+self.project.name).status_code,409)
        self.assertEqual(self.client.post('/excluir/projeto/..').status_code,404)
        self.assertEqual(self.client.post('/excluir/rascunho/..%5Csecret').status_code,400)
        self.assertEqual(self.client.post('/apagar/..',json={'confirmar':'..'}).status_code,404)
        self.assertTrue(self.project.exists())

    def test_arquivo_ainda_sendo_lido(self):
        # O player do cartão pode estar lendo o vídeo na hora de excluir.
        (self.project/'estado').write_text('Pronto')
        video=self.project/'saida/clips/a.mp4';video.parent.mkdir(parents=True);video.write_bytes(b'video')
        leitor=video.open('rb');solta=threading.Timer(.4,leitor.close);solta.start();self.addCleanup(solta.join)
        self.assertEqual(self.client.post('/excluir/video/'+self.project.name+'/a.mp4').status_code,200)
        self.assertFalse(video.exists())

if __name__=='__main__':unittest.main()
