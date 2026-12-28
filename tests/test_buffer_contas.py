"""Várias contas do Buffer: cada canal sai pela chave da própria conta. Sem rede."""
import json, os, unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from flask import Flask
from backend.publicacao import agenda, publicar

DONOS={'k1':('b1','Loja','c1'),'k1nova':('b1','Loja','c1'),'k2':('b2','Clube','c2')}

class Contas(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name).resolve()
        (self.base/'fila').mkdir();(self.base/'fila/v.mp4').write_bytes(b'video')
        self.fora,self.usadas=set(),[]
        def request(url,data,headers,chave=None):
            corpo=data.decode()
            self.usadas.append(chave)
            if chave in self.fora:raise TimeoutError()
            buffer,nome,canal=DONOS[chave]
            if 'account' in corpo:return {'data':{'account':dict(id=buffer,name=nome,organizations=[dict(id='o',name='O')])}}
            if 'channels(' in corpo:return {'data':{'channels':[dict(id=canal,name=nome,service='tiktok')]}}
            return {'data':{'createPost':{'post':{'id':'ok'}}}}
        for p in (patch.dict(os.environ,{'BUFFER_API_KEY':''}),patch.object(publicar,'request',side_effect=request),
                  patch.object(publicar,'upload',return_value='asset'),
                  patch.object(agenda.win32crypt,'CryptProtectData',side_effect=lambda d,*a:b'cifra'+d),
                  patch.object(agenda.win32crypt,'CryptUnprotectData',side_effect=lambda d,*a:(None,d.removeprefix(b'cifra')))):
            p.start();self.addCleanup(p.stop)
        app=Flask(__name__);agenda.install(app,self.base,None,None)
        self.client=app.test_client()
    def conectar(self,**j):return self.client.post('/conectar',json=j)
    def agenda(self):return self.client.get('/api/agenda').get_json()

    def test_adicionar_trocar_e_remover(self):
        self.assertEqual(self.conectar(key='').status_code,400)
        for k in ('k1','k2','k1'):self.assertEqual(self.conectar(key=k).status_code,200)
        s=self.agenda();a,b=s['contas']
        self.assertEqual([a['nome'],b['nome']],['Loja','Clube'])
        self.assertEqual({c['id']:c['conta'] for c in s['channels']},{'c1':a['id'],'c2':b['id']})
        self.assertNotIn('k1',json.dumps(s)) # a tela nunca recebe chave
        self.assertEqual(self.client.post('/mapa',json={'chill-tiktok':'c2'}).status_code,200)
        self.conectar(key='k1nova') # outra chave da mesma conta não duplica
        self.assertEqual(len(self.agenda()['contas']),2)
        self.fora={'k2'} # sem resposta, a conta mantém os canais e o vínculo
        self.assertEqual(self.conectar(key='').get_json()['falhas'],['Clube'])
        s=self.agenda();self.assertEqual((len(s['channels']),s['map']),(2,{'chill-tiktok':'c2'}))
        self.assertEqual(self.client.post(f"/conta/{b['id']}/remover",json={}).status_code,200)
        s=self.agenda();self.assertEqual((s['contas'],[c['id'] for c in s['channels']],s['map']),([a],['c1'],{}))

    def test_envio_usa_a_chave_da_conta(self):
        for k in ('k1','k2'):self.conectar(key=k)
        self.client.post('/mapa',json={'chill-tiktok':'c2'})
        (self.base/'fila/p.json').write_text(json.dumps(dict(rede='tiktok',arquivo='v.mp4',nicho='chill',titulo='T',texto='x',quando='',ia=False,infantil=False,aprovado=False)))
        self.usadas.clear()
        r=self.client.post('/post/p',json=dict(nicho='chill',titulo='T',texto='x',ia=False,infantil=False,quando='2099-01-10T18:00',enviar=True,canal='c2'))
        self.assertEqual((r.status_code,set(self.usadas)),(200,{'k2'}))

    def test_chave_antiga_vira_primeira_conta(self):
        (self.base/'buffer.dpapi').write_bytes(b'cifrak1')
        (self.base/'canais.json').write_text(json.dumps(dict(channels=[dict(id='c1',org='o',name='Loja',service='tiktok')],map={'chill-tiktok':'c1'})))
        s=self.agenda();self.assertEqual((s['contas'],s['channels'][0]['conta']),([dict(id='principal',nome='Buffer')],'principal'))
        self.conectar(key='k2')
        s=self.agenda();self.assertEqual((len(s['contas']),len(s['channels']),s['map']),(2,2,{'chill-tiktok':'c1'}))

if __name__=='__main__':unittest.main()
