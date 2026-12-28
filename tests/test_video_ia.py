"""Cenas com IA: a fal é simulada; ffmpeg é real."""
import io, json, subprocess, tempfile, unittest, urllib.error
from pathlib import Path
from unittest.mock import patch
from flask import Flask
from backend.criacoes import ia, palco

def cor(video,t):
    raw=subprocess.run(['ffmpeg','-v','error','-ss',str(t),'-i',str(video),'-frames:v','1','-vf','scale=1:1','-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True,check=True).stdout
    return 'vermelho' if raw[0]>raw[2] else 'azul'
def erro(code):return urllib.error.HTTPError('x',code,'x',{},io.BytesIO(b'{}'))
def linha(a,b,**k):return dict(dict(inicio=a,fim=b,line='Oi',who=0,camera='close',acao='Lia corre'),**k)

class VideoIA(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.p=Path(self.tmp.name)
        def cria(nome,c,t,*x):subprocess.run(['ffmpeg','-y','-v','error','-f','lavfi','-i',f'color=c={c}:s=360x640:r=24','-t',str(t),*x,nome],cwd=self.p,check=True)
        cria('render.avi','red',6,'-c:v','mjpeg');cria('ia.mp4','blue',3,'-pix_fmt','yuv420p')
        self.data=dict(visual='2d',lines=[linha(0,2),linha(2,4),linha(4,6)]);self.pedidos=[]
    def fal(self,falha={}):
        def chamar(url,key,body=None,method=None):
            if body:
                n=len(self.pedidos);self.pedidos.append((url,body))
                if n in falha:raise falha[n]
                return dict(status_url='https://queue.fal.run/s',response_url='https://queue.fal.run/r')
            return dict(status='COMPLETED') if url.endswith('/s') else dict(video=dict(url='https://cdn/x.mp4'))
        return patch.object(ia,'chamar',chamar),patch.object(ia.urllib.request,'urlopen',lambda *a,**k:io.BytesIO((self.p/'ia.mp4').read_bytes()))
    def animar(self,falha={},**cfg):
        a,b=self.fal(falha)
        with a,b:return ia.animar(self.p,self.data,dict(dict(modelo='standard',cenas='todas',limite=5),**cfg),'k',lambda s:None)

    def test_troca_so_o_trecho_da_cena(self):
        prontos,recado=self.animar({1:erro(422)})
        self.assertEqual([(a,b) for _,a,b in prontos],[(0,2),(4,6)])
        self.assertIn('IA em 2 de 3 cenas, cerca de US$ 0,50',recado);self.assertIn('recusou a imagem',recado)
        url,body=self.pedidos[0]
        self.assertTrue(url.endswith('/v3/standard/image-to-video'))
        self.assertEqual((body['duration'],body['generate_audio']),('3',False))
        self.assertTrue(body['start_image_url'].startswith('data:image/jpeg;base64,') and 'Lia corre.' in body['prompt'])
        (self.p/'legenda.ass').write_text(palco.captions([]),encoding='utf8')
        subprocess.run(['ffmpeg','-y','-v','error','-i','render.avi','-f','lavfi','-t','6','-i','anullsrc',*[x for f,_,_ in prontos for x in ('-i',str(f))],
            '-filter_complex',ia.filtro(prontos),'-map','[v]','-pix_fmt','yuv420p','fim.mp4'],cwd=self.p,check=True)
        self.assertEqual([cor(self.p/'fim.mp4',t) for t in (.5,1.8,2.1,3.8,4.2,5.8)],['azul','azul','vermelho','vermelho','azul','azul'])

    def test_nunca_passa_do_limite(self):
        prontos,recado=self.animar(limite=.51)
        self.assertEqual((len(self.pedidos),len(prontos)),(2,2));self.assertIn('limite de gasto',recado)
    def test_so_a_abertura(self):
        self.animar(cenas='abertura');self.assertEqual(len(self.pedidos),1)
    def test_chave_recusada_para_na_primeira(self):
        prontos,recado=self.animar({0:erro(401)})
        self.assertEqual((prontos,len(self.pedidos)),([],1));self.assertIn('nada foi cobrado',recado);self.assertIn('recusou a chave',recado)
    def test_chave_nao_sai_da_fal(self):
        with patch.object(ia.urllib.request,'urlopen') as net,self.assertRaises(ia.Recusa):ia.chamar('https://queue.fal.run.evil.com/x','k')
        net.assert_not_called()

    def test_guardar_chave(self):
        app=Flask('t');ia.install(app,self.p);c=app.test_client();rota='/api/diretor/video-ia'
        with patch.object(ia,'chamar',side_effect=erro(401)):self.assertEqual(c.post(rota,json=dict(key='ruim')).status_code,400)
        self.assertFalse(c.get(rota).json['chave'])
        with self.assertRaises(ia.Recusa):ia.ler(dict(ia=dict(modelo='pro',cenas='todas',limite=1)),self.p,3)
        with patch.object(ia,'chamar',side_effect=erro(404)):r=c.post(rota,json=dict(key=' boa '))
        self.assertTrue(r.json['chave']);self.assertNotIn('boa',r.text);self.assertEqual(ia.chave(self.p),'boa')
        self.assertNotIn(b'boa',ia.arquivo(self.p).read_bytes())
        self.assertEqual(ia.ler(dict(ia=dict(modelo='pro',cenas='todas',limite=1)),self.p,3)['limite'],1)
        c.post(rota,json=dict(key=''));self.assertFalse(c.get(rota).json['chave'])

if __name__=='__main__':unittest.main()
