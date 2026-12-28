import json, pathlib, shutil, subprocess, tempfile, unittest
from unittest.mock import patch
from flask import Flask
from backend.biblioteca.catalog import Catalog
from backend.cortes import revisao
from backend.cortes.ajustes import options

ID='a'*32

class Fila:
    def __init__(self):self.jobs=[]
    def submit(self,fn,*args):self.jobs.append((fn,args))

class RevisaoTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.base=pathlib.Path(tmp.name)
        self.p=self.base/'projetos'/ID
        (self.p/'saida').mkdir(parents=True)
        self.video=self.p/'video.mp4';self.video.write_bytes(b'x')
        self.write('saida/meta.json',{'video':str(self.video),'window':[0,600]})
        words=[{'start':i,'end':i+0.9,'word':'fim.' if i%10==9 else 'fala'} for i in range(600)]
        self.write('saida/transcript.json',{'segments':[{'words':words}]})
        self.write('saida/candidates.json',{'candidates':[
            {'id':i+1,'start':i*40,'end':i*40+30,'score':10-i*0.5,'fired':['question']} for i in range(10)]})
        self.write('clipper.yaml',{'chill_clips':3,'reframe':'face'})
        (self.p/'estado').write_text(revisao.ESPERA,encoding='utf8')

    def write(self,name,value):(self.p/name).write_text(json.dumps(value),encoding='utf8')

    def app(self):
        app=Flask(__name__);pool=Fila()
        revisao.install(app,self.base,pool,Catalog(self.base),__import__('threading').RLock())
        return app.test_client(),pool

    def test_aprova_dois_de_dez_e_so_renderiza(self):
        client,pool=self.app()
        itens=client.get('/api/revisao/'+ID).get_json()['itens']
        self.assertEqual(len(itens),10)
        for x in itens:x['selected']=x['id'] in (2,5)
        self.assertEqual(client.post('/api/revisao/'+ID+'/aprovar',json={'itens':itens}).status_code,200)
        moments=json.loads((self.p/'saida/moments.json').read_text(encoding='utf8'))
        self.assertEqual([m['start'] for m in moments],[40,160])
        self.assertEqual((self.p/'estado').read_text(encoding='utf8'),'Na fila')
        fn,args=pool.jobs[0]
        with patch.object(subprocess,'run') as run:fn(*args)
        self.assertEqual(run.call_count,1)
        self.assertIn('render',run.call_args[0][0])
        self.assertEqual((self.p/'estado').read_text(encoding='utf8'),'Sem cortes')
        self.assertEqual(client.post('/api/revisao/'+ID+'/aprovar',json={'itens':itens}).status_code,409)

    def test_zero_candidatos_aceita_trecho_manual(self):
        self.write('saida/candidates.json',{'candidates':[]})
        client,pool=self.app()
        self.assertEqual(client.get('/api/revisao/'+ID).get_json()['itens'],[])
        item={'id':101,'start':10,'end':40,'selected':True,'framing':[]}
        self.assertEqual(client.post('/api/revisao/'+ID+'/aprovar',json={'itens':[item]}).status_code,200)
        self.assertEqual(len(pool.jobs),1)

    def test_fonte_ausente(self):
        self.video.unlink()
        client,pool=self.app()
        view=client.get('/api/revisao/'+ID).get_json()
        self.assertFalse(view['fonte'])
        r=client.post('/api/revisao/'+ID+'/aprovar',json={'itens':view['itens']})
        self.assertEqual((r.status_code,r.get_json()['error']),(409,revisao.SEM_FONTE))
        self.assertEqual(pool.jobs,[])

    def test_retomada_mantem_as_escolhas(self):
        client,_=self.app()
        itens=client.get('/api/revisao/'+ID).get_json()['itens']
        itens[0].update(start=3,end=33,selected=False,framing=[{'start':3,'end':8,'mode':'dupla'}])
        client.post('/api/revisao/'+ID+'/salvar',json={'itens':itens})
        saved=self.app()[0].get('/api/revisao/'+ID).get_json()['itens'][0]
        self.assertEqual((saved['start'],saved['selected'],saved['framing'][0]['mode']),(3,False,'dupla'))
        self.assertIn('frase',saved['aviso'])

    def test_motor_que_caiu_volta_para_a_revisao(self):
        from backend import studio
        self.app()[0].get('/api/revisao/'+ID)
        estados={ID:'Processando','b'*32:'Renderizando em 3D','c'*32:'Pronto'}
        for i,estado in estados.items():
            (self.base/'projetos'/i).mkdir(exist_ok=True)
            (self.base/'projetos'/i/'estado').write_text(estado,encoding='utf8')
        with patch.object(studio,'jobs',self.base/'projetos'):studio.recover()
        lido=[(self.base/'projetos'/i/'estado').read_text(encoding='utf8') for i in estados]
        self.assertEqual(lido,[revisao.ESPERA,'Interrompido','Pronto'])

    def test_recusa_repetidos_limites_e_id(self):
        client,pool=self.app()
        itens=client.get('/api/revisao/'+ID).get_json()['itens']
        itens[1].update(start=5,end=35,selected=True)
        self.assertEqual(client.post('/api/revisao/'+ID+'/aprovar',json={'itens':itens}).status_code,400)
        itens[1].update(end=900)
        self.assertEqual(client.post('/api/revisao/'+ID+'/salvar',json={'itens':itens}).status_code,400)
        self.assertEqual(client.get('/api/revisao/..').status_code,404)
        self.assertEqual(pool.jobs,[])

    def test_opcao_desligada_por_padrao(self):
        self.assertNotIn('chill_review',options({})[0])
        self.assertTrue(options({'revisar':'true'})[0]['chill_review'])
        self.assertNotIn('chill_review',options({'revisar':'true','mode':'manual','end':'30'})[0])

    @unittest.skipUnless(shutil.which('ffmpeg'),'ffmpeg ausente')
    def test_previa_de_contexto_e_recriada(self):
        subprocess.run(['ffmpeg','-nostdin','-y','-v','error','-f','lavfi','-i','testsrc=s=320x180:d=50',str(self.video)],check=True)
        client,_=self.app()
        client.get('/api/revisao/'+ID)
        for _ in range(2):
            r=client.get('/midia/revisao/'+ID+'/1/contexto/x.mp4')
            self.assertEqual(r.status_code,200)
            r.close()
            shutil.rmtree(self.p/'cache')

if __name__=='__main__':unittest.main()
