import tempfile,unittest,uuid,base64
from unittest.mock import patch
from pathlib import Path
from backend import studio
from backend.desktop import worker as w

class Transport(unittest.TestCase):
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
