import importlib.util, json, re, shutil, subprocess, sys, tempfile, threading, unittest
from pathlib import Path
from flask import Flask
from backend.biblioteca.catalog import Catalog
from backend.cortes import editor_legendas

# "joao" mal transcrito, um palavrão e uma pausa de 2 s que o corte remove.
WORDS=[{'word':w,'start':a,'end':b} for w,a,b in
       [(' Oi',0.2,0.6),(' joao,',0.7,1.1),(' que',3.2,3.5),(' porra',3.6,4.0),(' é',4.1,4.3),(' essa?',4.4,4.9)]]
CFG={'filtro_pt':'mute','reframe':'blur','variation':{'enabled':False},'tighten':{'enabled':True,'max_pause':0.45},
     'captions':{'burn':True},'video':{'encoder':'libx264','preset':'ultrafast','normalize_audio':False}}

def project_in(base):
    p=base/'projetos'/('a'*32)
    (p/'saida/clips').mkdir(parents=True)
    (p/'saida/clips/01_oi.mp4').write_bytes(b'video')
    (p/'clipper.yaml').write_text(json.dumps(CFG),encoding='utf8')
    (p/'saida/transcript.json').write_text(json.dumps({'segments':[{'words':WORDS}]}),encoding='utf8')
    moment={'start':0.0,'end':5.0,'title':'Oi','file':'clips/01_oi.mp4'}
    (p/'saida/clips.json').write_text(json.dumps({'clips':[moment]}),encoding='utf8')
    return p

def seconds(stamp):
    h,m,s=stamp.replace(',','.').split(':')
    return int(h)*3600+int(m)*60+float(s)

class CaptionTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base=Path(temp.name).resolve()
        self.project=project_in(self.base)
        app=Flask(__name__)
        editor_legendas.install(app,self.base,None,Catalog(self.base),threading.Lock())
        self.client=app.test_client()
        self.url='/api/legendas/'+'a'*32+'/01_oi.mp4'

    def test_correct_save_reopen_and_srt(self):
        before=self.client.get(self.url).json['palavras']
        self.assertEqual(self.client.post(self.url,json={'texto':{'1':'João,'}}).status_code,200)
        after=self.client.get(self.url).json['palavras']
        self.assertEqual(after[1]['texto'],'João,')
        self.assertEqual([(w['inicio'],w['fim']) for w in after],[(w['inicio'],w['fim']) for w in before])
        # a pausa saiu: "que" começa bem antes dos 3,2 s da fonte
        self.assertLess(after[2]['inicio'],2.0)
        response=self.client.get(self.url.replace('/api/','/midia/'))
        text=response.get_data(as_text=True)
        response.close()
        self.assertIn('João',text)
        self.assertNotIn('porra',text)
        self.assertIn('p****',text)
        self.assertLess(max(map(seconds,re.findall(r'\d\d:\d\d:\d\d,\d{3}',text))),4.0)

    def test_recovery_and_boundaries(self):
        self.assertEqual(self.client.post(self.url,json={'texto':{'99':'x'}}).status_code,400)
        self.assertEqual(self.client.get(self.url.replace('01_oi','nada')).status_code,404)
        self.assertEqual(self.client.post(self.url+'/gerar',json={}).status_code,409)  # sem fonte
        (self.project/'saida/transcript.json').unlink()
        response=self.client.get(self.url)
        self.assertEqual(response.status_code,409)
        self.assertIn('Gere o corte novamente',response.json['error'])

@unittest.skipUnless(shutil.which('ffmpeg') and all(importlib.util.find_spec(m) for m in ('numpy','yaml')),
                     'precisa de FFmpeg e do ambiente do Clipsmith')
class RenderTests(unittest.TestCase):
    def test_text_changes_but_cuts_and_silence_do_not(self):
        sys.path.append(str(Path(__file__).resolve().parents[1]/'clipsmith/scripts'))
        from clipper.render import render_clips
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp).resolve()
            source=base/'fonte.mp4'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc=s=640x360:r=30:d=5','-f','lavfi','-i',
                            'sine=d=5','-shortest','-pix_fmt','yuv420p',str(source)],check=True)
            meta={'video':str(source),'width':640,'height':360,'title':'t'}
            moment={'start':0.0,'end':5.0,'title':'Oi'}
            fixed=[{**w,'word':' João,' if i==1 else w['word']} for i,w in enumerate(WORDS)]
            old=render_clips(meta,[moment],WORDS,base/'antes',CFG)[0]
            new=render_clips(meta,[{**moment,'caption_words':fixed}],WORDS,base/'depois',CFG)[0]
            self.assertEqual(old['duration'],new['duration'])
            self.assertGreater(new['tightened_seconds'],1)
            self.assertNotIn('caption_words',new)
            srt=(base/'depois'/new['srt']).read_text(encoding='utf8')
            self.assertIn('João',srt)
            self.assertIn('p****',srt)
            times=lambda t:re.findall(r'\d\d:\d\d:\d\d,\d{3}',t)
            self.assertEqual(times(srt),times((base/'antes'/old['srt']).read_text(encoding='utf8')))
            spans=json.loads(next((base/'depois/work').glob('*.filtro.json')).read_text(encoding='utf8'))
            a,b=spans[0]
            log=subprocess.run(['ffmpeg','-ss',str(a+.05),'-t',str(b-a-.1),'-i',str(base/'depois'/new['file']),
                                '-vn','-af','volumedetect','-f','null','-'],capture_output=True,check=True).stderr.decode()
            self.assertLess(float(re.search(r'max_volume: (-?[\d.]+)',log)[1]),-60)

if __name__=='__main__':unittest.main()
