import json, os, unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from flask import Flask
from backend.publicacao import agenda, publicar

class Variantes(unittest.TestCase):
    def test_uma_aceita_e_outra_incerta(self):
        with TemporaryDirectory() as tmp,patch.dict(os.environ,{'BUFFER_API_KEY':'simulada'}):
            base=Path(tmp).resolve()
            (base/'fila').mkdir()
            (base/'fila/v.mp4').write_bytes(b'video')
            nets=('tiktok','youtube')
            (base/'canais.json').write_text(json.dumps(dict(
                channels=[dict(id=n,org='o',name=n,service=n) for n in nets],map={'chill-'+n:n for n in nets})))
            for n in nets:
                (base/'fila'/(n+'.json')).write_text(json.dumps(dict(rede=n,arquivo='v.mp4',nicho='chill',titulo='T',texto='x',quando='',ia=False,infantil=False,aprovado=False)))
            app=Flask(__name__)
            agenda.install(app,base,None,None)
            client=app.test_client()
            def send(n):
                return client.post('/post/'+n,json=dict(nicho='chill',titulo='T',texto='x',ia=False,infantil=False,
                                                         quando='2099-01-10T18:00',enviar=True,canal=n))
            def review():
                return client.post('/api/agenda/conferir',json={'itens':[dict(id=n,canal=n) for n in nets]}).get_json()['duplicados']
            replies=[{'id':'a1'},{'data':{'createPost':{'post':{'id':'ok'}}}},{'id':'a2'},TimeoutError()]
            with patch.object(publicar,'request',side_effect=replies) as mock:
                self.assertEqual(review(),[])
                self.assertEqual(send('tiktok').status_code,200)
                self.assertEqual(send('youtube').status_code,409)
                self.assertEqual(send('youtube').status_code,409)
                self.assertEqual(send('tiktok').status_code,409)
                self.assertEqual(mock.call_count,4)
            status={x['id']:x['status'] for x in client.get('/api/agenda').get_json()['items']}
            self.assertEqual(status,{'tiktok':'Agendado','youtube':'Conferir'})
            self.assertEqual(review(),['tiktok','youtube'])

if __name__=='__main__':unittest.main()
