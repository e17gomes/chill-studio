"""Enquadramento Entrevista com amostras de rostos sintéticas (sem vídeo nem modelo)."""
import importlib.util, pathlib, shutil, subprocess, sys, unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'clipsmith/scripts'))
PRONTO=bool(importlib.util.find_spec('numpy'))
if PRONTO:
    from clipper import faces, render
    from clipper.select import parse_llm_json

def amostras(energia,seconds=20,rostos=True):
    """energia(t) -> (boca da pessoa A, boca da pessoa B)."""
    out=[]
    for i in range(seconds*2):
        t=i/2
        dets=[{'box':[x,300,200,200],'score':1.0,'energy':e} for x,e in zip((200,1400),energia(t))] if rostos else []
        out.append({'t':t,'dets':dets})
    return out

def plano(samples,framing=None,seconds=20):
    words=[{'start':i,'end':i+0.95,'word':'fala'} for i in range(seconds)]
    return faces.interview_plan(samples,words,1920,1080,608,seconds,1080,1920,{},framing)

def modo(plan,t):
    return next(m for a,b,m in plan['runs'] if a<=t<b)

@unittest.skipUnless(PRONTO,'numpy ausente')
class EntrevistaTest(unittest.TestCase):
    def test_duas_pessoas_alternando(self):
        p=plano(amostras(lambda t:(10,0) if t<10 else (0,10)))
        self.assertEqual((modo(p,3),modo(p,17)),('a','b'))
        self.assertLessEqual(len(p['runs']),3)

    def test_ruido_curto_nao_troca(self):
        p=plano(amostras(lambda t:(0,10) if t==5 or t>=12 else (10,0)))
        self.assertEqual(modo(p,5),'a')

    def test_fala_simultanea_empilha_com_legenda_entre_os_rostos(self):
        p=plano(amostras(lambda t:(10,10) if t<10 else (0,0)))
        self.assertEqual(modo(p,3),'dupla')
        top,bottom=p['gaps'][0]
        y=faces.caption_y(p['gaps'],0.9,0.05)
        self.assertTrue(top<y-0.05 and y<=bottom)
        self.assertEqual(faces.caption_y([],0.9,0.05),0.9)

    def test_cena_sem_rostos(self):
        p=plano(amostras(lambda t:(0,0),rostos=False))
        self.assertEqual([m for _,_,m in p['runs']],['inteiro'])
        self.assertTrue(p['full'])

    def test_escolha_manual_vale_no_intervalo_exato(self):
        p=plano(amostras(lambda t:(10,0) if t<10 else (0,10)),[(2.25,4,'inteiro'),(12,14,'a')])
        self.assertEqual((modo(p,2.3),modo(p,2),modo(p,13),modo(p,15)),('inteiro','a','a','b'))
        self.assertEqual(faces.clip_framing([{'start':12,'end':15,'mode':'b'}],[(10,20)]),[(2,5,'b')])

    def test_framing_chega_ao_render_e_muda_o_cache(self):
        moment={'start':1,'end':9,'framing':[{'start':2,'end':3,'mode':'dupla'}]}
        self.assertEqual(parse_llm_json(__import__('json').dumps([moment]))[0]['framing'],moment['framing'])
        cfg={'reframe':'interview'}
        args=({},[(1,9)],cfg,1.0,None)
        self.assertNotEqual(render.render_fingerprint(*args,framing=[[0,8,'a']]),
                            render.render_fingerprint(*args,framing=[[0,8,'b']]))

    @unittest.skipUnless(shutil.which('ffmpeg'),'ffmpeg ausente')
    def test_filtro_roda_no_ffmpeg(self):
        p=plano(amostras(lambda t:(10,10) if t<10 else (0,0)),[(12,15,'inteiro')])
        fg=render.build_filter('interview',1920,1080,{},1.0,p['expr'],None,10,out_w=360,out_h=640,
                               two_shot=p['two_shot'],full=p['full'])
        subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i','testsrc=s=1920x1080:d=1',
                        '-filter_complex',fg,'-map','[v]','-f','null','-'],check=True)

if __name__=='__main__':unittest.main()
