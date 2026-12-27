import os, threading, unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from flask import Flask
from backend.biblioteca import armazenamento
from backend.publicacao import agenda

PID='a'*32
BUSY='b'*32

def junction(target,link):
    if os.name=='nt':
        import _winapi
        _winapi.CreateJunction(str(target),str(link))
    else:os.symlink(target,link,target_is_directory=True)

class Armazenamento(unittest.TestCase):
    def setUp(self):
        tmp,outside=TemporaryDirectory(),TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(outside.cleanup)
        self.base=Path(tmp.name).resolve()
        self.outside=self.write(Path(outside.name)/'meu.txt',b'fora')
        p=self.base/'projetos'/PID
        self.write(p/'estado',b'Pronto')
        self.write(p/'video.mp4',b'fonte')
        self.cache=self.write(p/'cache/previa.mp4',b'x'*100)
        self.work=self.write(p/'saida/work/a.ass',b'y'*10)
        self.clip=self.write(p/'saida/clips/a.mp4',b'z'*50)
        os.link(self.clip,p/'cache/copia.mp4')
        junction(outside.name,p/'cache/fora')
        busy=self.base/'projetos'/BUSY
        self.write(busy/'estado',b'Aguardando revis\xc3\xa3o')
        self.busy=self.write(busy/'cache/c.bin',b'1')
        self.queue=self.write(self.base/'fila/v.mp4',b'mp4')
        self.write(self.base/'fila/v.json',b'{"arquivo":"v.mp4","rede":"tiktok"}')
        self.trash=self.write(self.base/'lixeira/k/0',b'lixo')
        self.running=False
        app=Flask(__name__)
        lock=threading.Lock()
        agenda.install(app,self.base,None,None)
        armazenamento.install(app,self.base,lock,lambda:self.running)
        self.client=app.test_client()

    def write(self,path,data):
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
        return path

    def clean(self,*ids):
        return self.client.post('/api/armazenamento/limpar',json={'ids':list(ids)})

    def everything(self):
        data=self.client.get('/api/armazenamento').get_json()
        return [x['id'] for x in data['itens']],data

    def test_previa_nao_apaga_e_nao_conta_duas_vezes(self):
        ids,data=self.everything()
        self.assertEqual(sorted(ids),[PID+':cache',PID+':work'])
        self.assertEqual(data['recuperavel'],110)
        self.assertEqual(next(x for x in data['projetos'] if x['id']==PID)['bytes'],100+10+50+5+len('Pronto'))
        self.assertEqual(self.clean().status_code,400)
        self.assertTrue(self.cache.is_file() and self.work.is_file())

    def test_limpa_so_regeneraveis(self):
        result=self.clean(*self.everything()[0],BUSY+':cache','../fila:cache').get_json()
        self.assertEqual((result['liberado'],result['falhas']),(110,[]))
        self.assertFalse(self.cache.exists() or self.work.exists())
        for kept in (self.clip,self.outside,self.busy,self.queue,self.trash):self.assertTrue(kept.is_file(),kept)
        with self.client.get('/previa/v') as preview:self.assertEqual(preview.status_code,200)
        self.assertEqual(len(self.client.get('/api/agenda').get_json()['items']),1)

    def test_arquivo_bloqueado(self):
        real=os.unlink
        def unlink(path,*a,**k):
            if Path(path)==self.cache:raise PermissionError()
            real(path,*a,**k)
        ids=self.everything()[0]
        with patch.object(armazenamento.os,'unlink',unlink):result=self.clean(*ids).get_json()
        self.assertEqual(result['liberado'],10)
        self.assertEqual(result['falhas'],[f'projetos/{PID}/cache/previa.mp4'])
        self.assertTrue(self.cache.is_file())
        self.assertFalse(self.work.exists())

    def test_tarefa_em_andamento(self):
        self.running=True
        self.assertEqual(self.clean(PID+':cache').status_code,409)
        self.assertTrue(self.cache.is_file())

if __name__=='__main__':unittest.main()
