"""Redes do Buffer: canais, rascunhos, limites e formato do envio, sem rede."""
import json, os, unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from flask import Flask
from backend import studio
from backend.biblioteca.catalog import Catalog
from backend.publicacao import agenda, publicar

ID='a'*32

class Redes(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name).resolve()
        (self.base/'fila').mkdir()
        clips=self.base/'projetos'/ID/'saida/clips';clips.mkdir(parents=True)
        (clips/'v.mp4').write_bytes(b'video')
        (self.base/'projetos'/ID/'nome').write_text('Um título comum.mp4',encoding='utf8')
        for p in (patch.object(studio,'base',self.base),patch.object(studio,'jobs',self.base/'projetos'),
                  patch.object(studio,'store',Catalog(self.base)),patch.dict(os.environ,{'BUFFER_API_KEY':'simulada'})):
            p.start();self.addCleanup(p.stop)
        app=Flask(__name__)
        agenda.install(app,self.base,None,studio.clip)
        app.add_url_rule('/fila/<i>/<name>',view_func=studio.queue,methods=['POST'])
        self.client=app.test_client()

    def test_canais_rascunhos_e_envio(self):
        found=[dict(id='c-'+n,name=n,service=n) for n in (*publicar.redes,'googlebusiness','startPage')]
        for c in found:
            if c['service']=='pinterest':c['metadata']={'boards':[dict(serviceId='b1',name='Cortes'),dict(serviceId='b2',name='Outros')]}
        replies=[{'data':{'account':{'organizations':[{'id':'o'}]}}},{'data':{'channels':found}}]
        with patch.object(publicar,'request',side_effect=replies),patch.object(agenda.win32crypt,'CryptProtectData',return_value=b'x'),\
             patch.object(agenda.win32crypt,'CryptUnprotectData',return_value=(None,b'simulada')):
            self.assertEqual(self.client.post('/conectar',json={'key':'simulada'}).status_code,200)
            channels=self.client.get('/api/agenda').get_json()['channels']
            self.assertEqual({c['service'] for c in channels},set(publicar.redes))
            self.assertEqual([c['id'] for c in channels if c['service']=='pinterest'],['c-pinterest/b1','c-pinterest/b2'])

            self.client.post(f'/fila/{ID}/v.mp4')
            nets=lambda:{x['rede'] for x in self.client.get('/api/agenda').get_json()['items']}
            self.assertEqual(nets(),{'tiktok','youtube'})
            mapping={'chill-'+n:'c-'+n for n in publicar.redes}
            self.assertEqual(self.client.post('/mapa',json=mapping).status_code,400) # Pinterest sem board
            mapping['chill-pinterest']+='/b2'
            self.assertEqual(self.client.post('/mapa',json=mapping).status_code,200)
            self.client.post(f'/fila/{ID}/v.mp4')
            self.assertEqual(nets(),set(publicar.redes))

            def send(net,texto='Texto'):
                item=next(x for x in self.client.get('/api/agenda').get_json()['items'] if x['rede']==net)
                return self.client.post('/post/'+item['id'],json=dict(nicho='chill',titulo='Título',texto=texto,ia=True,infantil=False,
                                        quando='2099-01-10T18:00',enviar=True,canal=mapping['chill-'+net]))
            with patch.object(publicar,'upload',return_value='asset') as upload,patch.object(publicar,'request') as request:
                self.assertIn('passa 28',send('twitter','x'*300).get_json()['error'])
                upload.assert_not_called()
                request.return_value={'data':{'createPost':{'message':'Vídeo longo demais'}}}
                self.assertEqual(send('threads').get_json()['error'],'O Buffer recusou: Vídeo longo demais')
                request.return_value={'data':{'createPost':{'post':{'id':'ok'}}}}
                for net in publicar.redes:self.assertEqual(send(net).status_code,200,net)
                sent=json.loads(next(c.args[1] for c in request.call_args_list if b'boardServiceId' in c.args[1]))['query']
            self.assertIn('channelId:"c-pinterest"',sent)
            self.assertIn('boardServiceId:"b2"',sent)

if __name__=='__main__':unittest.main()
