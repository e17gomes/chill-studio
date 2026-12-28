import tempfile,unittest,uuid,base64
from unittest.mock import patch
from pathlib import Path
from flask import send_file
from backend import studio
from backend.desktop import worker as w

class Transport(unittest.TestCase):
    def test_desktop_token(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            staging=root/'importacoes'
            staging.mkdir()
            token=uuid.uuid4().hex
            (staging/token).write_bytes(b'video')
            request=dict(route='/criar',token=token,form=dict(n='1',lo='5',hi='10'),filename='Gravação ção.mp4')
            with patch.object(w,'base',root),patch.object(studio,'jobs',root),patch.object(studio.pool,'submit'),patch.object(studio,'options',return_value={}):
                (root/'tmp').mkdir()
                self.assertFalse(w.handle(dict(route='idle'),root/'tmp'))
                key=w.handle(request,root)['data']['id']
                self.assertEqual((root/key/'video.mp4').read_bytes(),b'video')
                self.assertEqual((root/key/'nome').read_text(encoding='utf8'),'Gravação ção.mp4')
                self.assertFalse((staging/token).exists())
                self.assertIn('error',w.handle(request,root))
                for bad in ['../x','a'*31,'A'*32]:
                    with self.assertRaises(ValueError):w.handle(dict(request,token=bad),root)
                with self.assertRaises(ValueError):w.handle(dict(request,route='/lista'),root)
                with (staging/token).open('wb') as f:f.truncate(150*1024**2+1)
                self.assertEqual(w.handle(dict(request,route='/api/diretor/clipe',form={}),root),{'error':'O limite é 150 MB.'})

    def test_claim(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'motor.lock'
            with path.open('a+b') as other:
                with path.open('a+b') as first:
                    self.assertTrue(w.claim(first))
                    self.assertFalse(w.claim(other))
                self.assertTrue(w.claim(other))

    def test_cancel(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            token=str(uuid.uuid4())
            w.handle(dict(route='chunk',token=token,chunk=base64.b64encode(b'x').decode()),root)
            self.assertTrue((root/token).exists())
            w.handle(dict(route='cancel',token=token),root)
            self.assertFalse((root/token).exists())

    def test_midia(self):
        with tempfile.TemporaryDirectory(dir=w.base) as d:
            root=Path(d).resolve()
            for name in ['capa.jpg','capa.png','legenda.srt','texto.txt']:(root/name).write_bytes(b'x')
            def serve(name,route='/midia/x',**extra):
                with patch.object(w.app,'full_dispatch_request',lambda:send_file(root/name)):
                    return w.handle(dict(route=route,**extra),root)
            for name in ['capa.jpg','capa.png','legenda.srt']:
                self.assertEqual(serve(name)['media'],str(root/name))
            out=root/'baixados'
            for name in ['capa.jpg','capa (1).jpg']:
                self.assertEqual(serve('capa.jpg',download=True,destination=str(out))['data'],name)
            with self.assertRaises(ValueError):serve('texto.txt')
            with self.assertRaises(ValueError):serve('capa.jpg','/video/x')

    def test_local(self):
        with tempfile.TemporaryDirectory(dir=w.base) as d:
            root=Path(d).resolve()
            token=str(uuid.uuid4())
            content=b'video-test'
            w.handle(dict(route='chunk',token=token,chunk=base64.b64encode(content).decode()),root)
            with patch.object(studio,'jobs',root),patch.object(studio.pool,'submit'),patch.object(studio,'options',return_value={}):
                result=w.handle(dict(route='/criar',token=token,form=dict(n='1',lo='5',hi='10'),filename='teste.mp4'),root)
                key=result['data']['id']
                self.assertEqual((root/key/'video.mp4').read_bytes(),content)
                folder=root/key/'saida/clips'
                folder.mkdir(parents=True)
                src=folder/'teste.mp4'
                src.write_bytes(content)
                route='/video/'+key+'/teste.mp4'
                self.assertEqual(w.handle(dict(route=route),root)['media'],str(src))
                for name in ['teste.mp4','teste (1).mp4']:
                    self.assertEqual(w.handle(dict(route=route,download=True,destination=d),root)['data'],name)
                    self.assertEqual((root/name).read_bytes(),content)
                self.assertIn('error',w.handle(dict(route='/video/'+key+'/ausente.mp4'),root))
                w.handle(dict(route='cancel',token=token),root)
                self.assertFalse((root/token).exists())
