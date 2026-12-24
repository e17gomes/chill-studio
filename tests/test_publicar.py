from backend.publicacao import publicar as pub
from tempfile import TemporaryDirectory
from pathlib import Path
import json
from unittest.mock import Mock
with TemporaryDirectory() as tmp:
    pub.root=Path(tmp)
    (pub.root/'contas.json').write_text(json.dumps({'org':'org','animacoes':{'tiktok':'a','youtube':'b'}}))
    (pub.root/'a.mp4').write_bytes(b'test')
    j=dict(nicho='animacoes',arquivo='a.mp4',titulo='Teste',texto='Texto',quando='2099-01-10T18:00:00-03:00',ia=True,infantil=True)
    for i,net in enumerate(['youtube','tiktok','youtube','tiktok']):
        (pub.root/f'{i}.json').write_text(json.dumps(dict(j,rede=net,aprovado=i!=3)))
    pub.request=Mock(side_effect=[{'id':'asset'},{'data':{'createPost':{'post':{'id':'ok'}}}}]*2)
    pub.run(pub.root,True)
    pub.run(pub.root,True)
    assert pub.request.call_count==4
    q=pub.request.call_args_list[1].args[1]
    assert b'madeForKids:true' in q and b'21:00:00Z' in q and b'isAiGenerated:true' in q
    print('OK')
