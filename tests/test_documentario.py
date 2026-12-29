"""Documentário sem rede nem chave: capítulos, gráficos, gastos, cortes, envio manual, vínculo e desempenho."""
import json, os, shutil, subprocess, tempfile, unittest, urllib.error, zipfile
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from unittest import mock
from flask import Flask
from backend import studio
from backend.biblioteca.catalog import Catalog
from backend.cortes import capas
from backend.dark import cortes, custos, gemini, graficos, material, montagem, receitas, roteiro, rotas
from backend.publicacao import agenda, publicar

ID='b'*32
BARRAS=dict(tipo='barras',titulo='Alcance',unidade='km',itens=[dict(texto='Vela',valor=8),dict(texto='Lente',valor=44.5)])
FFMPEG=unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'precisa de FFmpeg')

def roteiro_de(capitulos,cenas,**k):
    return roteiro.ler(dict(titulo='Farol',capitulos=[dict(titulo=f'Parte {c}',cenas=[dict(fala=f'O capítulo {c} conta a cena {n} do farol.',tipo='gerada',imagem='sea') for n in range(cenas)]) for c in range(capitulos)],**k))

def fala_de(cenas,segundos):
    """Uma palavra por vez, com cada cena durando `segundos`."""
    out,t=[],0
    for c in cenas:
        ws=c['fala'].split();passo=segundos/len(ws)
        for w in ws:out.append((w,t,t+passo*.8));t+=passo
    return out,t

class Roteiro(unittest.TestCase):
    def test_capitulos_aninhados_viram_lista_e_voltam_iguais(self):
        x=roteiro_de(3,4)
        self.assertEqual(x['capitulos'],['Parte 0','Parte 1','Parte 2']);self.assertEqual([c['capitulo'] for c in x['cenas']],[0]*4+[1]*4+[2]*4)
        # A tela devolve o que recebeu: capítulos como texto e cenas marcadas.
        self.assertEqual(roteiro.ler(x,True),x)

    def test_capitulo_sem_as_tres_partes_so_passa_no_rascunho(self):
        x=roteiro_de(3,3);x['cenas'].pop()
        roteiro.ler(x)
        with self.assertRaisesRegex(ValueError,'Parte 2.*abertura'):roteiro.ler(x,True)
        x['cenas'][0]['capitulo']=9
        with self.assertRaises(ValueError):roteiro.ler(x)

    def test_grafico_incompleto_sai_com_aviso(self):
        x=roteiro_de(1,3);x['cenas'][1]['grafico']=dict(BARRAS,itens=[dict(texto='Vela',valor='oito'),dict(texto='Lente',valor=4)])
        lido=roteiro.ler(x);self.assertNotIn('grafico',lido['cenas'][1]);self.assertIn('cena 2',lido['conferir'][0])
        for ruim in (None,{},dict(BARRAS,itens=BARRAS['itens'][:1]),dict(BARRAS,itens=[dict(texto='a',valor=float('nan'))]*2),dict(BARRAS,itens=[dict(texto='a',valor=-1)]*2)):self.assertIsNone(graficos.ler(ruim))

    def test_item_do_grafico_entra_quando_a_fala_o_cita(self):
        ditas=[(w,float(n),n+.8) for n,w in enumerate('A vela alcança pouco e a lente alcança muito mais longe'.split())]
        self.assertEqual(graficos.tempos(BARRAS,ditas,0,12),[1,6])
        solto=graficos.tempos(BARRAS,[('nada',0,1)],0,6)
        self.assertTrue(0<=solto[0]<solto[1]<=5.1)

    def test_intervalo_real_de_cada_capitulo_cobre_o_video(self):
        rot=roteiro_de(3,3,cta='Siga o canal.');cenas=montagem.falas(rot);ditas,fim=fala_de(cenas,5)
        x=montagem.trechos_capitulos(rot,montagem.inicios(cenas,ditas),fim)
        self.assertEqual([round(c['inicio']) for c in x],[0,15,30]);self.assertEqual(x[-1]['fim'],fim)
        self.assertTrue(all(a['fim']==b['inicio'] for a,b in zip(x,x[1:])))

class Gastos(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.p=Path(tmp.name)/'p'

    def test_limite_barra_antes_da_chamada(self):
        custos.mudar(self.p,limite=.05)
        with custos.pagar(self.p,'x','imagem',.03):pass
        with self.assertRaises(custos.Limite):
            with custos.pagar(self.p,'x','imagem',.03):self.fail('chamou acima do limite')
        with custos.pagar(self.p,'x','corte',0):pass # o que não custa continua
        d=custos.ler(self.p);self.assertEqual(d['total'],.03);self.assertEqual(len(d['itens']),2)

    def test_falha_cobrada_conta_e_recusa_nao(self):
        def tentar(e,aceito=False):
            with self.assertRaises(type(e)):
                with custos.pagar(self.p,'x','imagem',.03) as c:
                    c.aceito=aceito
                    raise e
        tentar(urllib.error.HTTPError('u',429,'','',None));self.assertEqual(custos.ler(self.p)['total'],0)
        tentar(TimeoutError());tentar(urllib.error.HTTPError('u',500,'','',None),True)
        d=custos.ler(self.p);self.assertEqual(d['total'],.06);self.assertEqual({i['resultado'] for i in d['itens']},{'falha'})

    def test_queda_no_meio_fica_anotada_como_gasto(self):
        c=custos.pagar(self.p,'x','imagem',.03);c.__enter__()
        d=custos.ler(self.p);self.assertEqual((d['total'],d['itens'][0]['resultado']),(.03,'sem resposta'))

    def test_texto_cobra_o_uso_e_cada_tentativa(self):
        uso=dict(promptTokenCount=1000,candidatesTokenCount=1000)
        def chamar(key,modelo,body,espera,u):
            u.update(uso)
            if modelo==gemini.TEXTO[0]:raise gemini.Recusa('vazio')
            return [dict(text='ok')]
        with mock.patch.object(gemini,'chamar',chamar):self.assertEqual(gemini.escrever('k','p',self.p),'ok')
        d=custos.ler(self.p);self.assertEqual([i['resultado'] for i in d['itens']],['falha','ok'])
        self.assertAlmostEqual(d['total'],sum(gemini.custo(m,uso,9) for m in gemini.TEXTO),places=5)

class Trechos(unittest.TestCase):
    def test_sugere_capitulos_inteiros_sem_repetir(self):
        rot=roteiro_de(6,8);ditas,fim=fala_de(rot['cenas'],10) # 80 s por capítulo
        x,aviso=cortes.sugerir(rot['cenas'],ditas,fim,rot['capitulos'])
        self.assertEqual((len(x),aviso),(5,''));self.assertTrue(all(65<=c['fim']-c['inicio']<=90 for c in x))
        self.assertTrue(all(a['fim']<=b['inicio'] for a,b in zip(x,x[1:])));self.assertTrue(all('completa' in c['motivo'] for c in x))
        self.assertEqual(cortes.conferir(x,rot['cenas'],ditas,fim),[{k:c[k] for k in ('inicio','fim','titulo')} for c in x])

    def test_avisa_quando_faltam_trechos_e_recusa_frase_cortada(self):
        rot=roteiro_de(2,4);ditas,fim=fala_de(rot['cenas'],10) # 40 s por capítulo: só juntando os dois
        x,aviso=cortes.sugerir(rot['cenas'],ditas,fim,rot['capitulos']);self.assertEqual(len(x),1);self.assertIn('Só 1 trecho',aviso)
        self.assertIn('Nenhum',cortes.sugerir(rot['cenas'][:4],*fala_de(rot['cenas'][:4],10),rot['capitulos'])[1])
        ok=dict(x[0]);conferir=lambda *l:cortes.conferir(list(l),rot['cenas'],ditas,fim)
        for ruim in ([dict(ok,inicio=ok['inicio']+1)],[dict(ok,titulo=' ')],[ok,ok],[]):
            with self.assertRaises(ValueError):conferir(*ruim)

    def test_enquadra_o_rosto_e_deixa_inteiro_o_que_nao_cabe(self):
        self.assertEqual(montagem.enquadrar(b'',1920,1080,[[1500,200,200,200]])['modo'],'recorte')
        self.assertGreater(montagem.enquadrar(b'',1920,1080,[[1500,200,200,200]])['foco'],.9)
        self.assertEqual(montagem.enquadrar(b'',1920,1080,[[100,200,200,200],[1500,200,200,200]])['modo'],'inteiro')

    @FFMPEG
    def test_sem_rosto_centraliza_o_que_tem_detalhe(self):
        img=subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=black:s=1920x1080','-vf','drawbox=x=1300:y=300:w=200:h=500:c=white:t=fill','-frames:v','1','-f','mjpeg','-'],capture_output=True,check=True).stdout
        x=montagem.enquadrar(img,1920,1080,None);centro=x['foco']*(1920-607.5)+607.5/2
        self.assertEqual(x['modo'],'recorte');self.assertAlmostEqual(centro,1400,delta=60)

class Projeto(unittest.TestCase):
    """Projeto deitado já narrado, com imagens e vídeo de verdade e cenas de 5 s."""
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name).resolve();self.p=self.base/'projetos'/ID;(self.p/'cenas').mkdir(parents=True);(self.p/'saida/clips').mkdir(parents=True)
        self.rot=roteiro_de(1,4);self.rot['cenas'][1]['grafico']=BARRAS;ditas,fim=fala_de(self.rot['cenas'],5)
        ped=dict(receita=receitas.PRONTAS[0],roteiro=self.rot,tema='farol',voz='local',imagens='ia',segundos=480,trilha=False,tela='horizontal',visual={},limite=None,fontes=[])
        enq=[dict(modo='recorte',foco=.9),dict(modo='recorte',foco=.5),dict(modo='inteiro',foco=.5),dict(modo='recorte',foco=0)]
        m=dict(ditas=ditas,fim=fim,cortes=[[i,i*150,150] for i in range(4)],avisos=[],sujo=False,anotado=True,imagens=[[dict(arquivo=f'c{i}_0.jpg',credito=None,gerada=i!=1,enquadro=enq[i])] for i in range(4)])
        for nome,x in (('dark.json',ped),('montagem.json',m)):montagem.salvar(self.p,nome,x)
        (self.p/'estado').write_text('Pronto',encoding='utf8');(self.p/'nome').write_text('Farol',encoding='utf8')
        self.pool=mock.Mock();self.pool.submit.side_effect=lambda f,*a:f(*a)
        app=Flask('doc');rotas.install(app,self.base,self.pool);self.c=app.test_client()
        env=mock.patch.dict(os.environ);env.start();self.addCleanup(env.stop);os.environ.pop('GEMINI_API_KEY',None)

    def imagens(self):
        cmd=[]
        for i in range(4):cmd+=['-map',f'{i}:v','-frames:v','1',str(self.p/f'cenas/c{i}_0.jpg')]
        subprocess.run(['ffmpeg','-y','-v','error',*[x for c in ('red','green','blue','white') for x in ('-f','lavfi','-i',f'color={c}:s=960x540')],*cmd],check=True)
        for i in range(4):shutil.copy(self.p/f'cenas/c{i}_0.jpg',self.p/f'cenas/mini_c{i}_0.jpg')

    @FFMPEG
    def test_corte_sai_em_pe_com_o_tempo_certo_e_ligado_ao_video(self):
        self.imagens()
        subprocess.run(['ffmpeg','-y','-v','error','-f','lavfi','-i','color=black:s=320x180:r=30','-f','lavfi','-i','sine=440','-t','20','-shortest',str(self.p/'saida/clips/video.mp4')],check=True)
        fs=self.c.get('/api/dark/projeto/'+ID).json;self.assertEqual(fs['frases'],[]) # 20 s não rendem corte
        lista=[f for f in cortes.frases(self.rot['cenas'],*[json.loads((self.p/'montagem.json').read_text(encoding='utf8'))[k] for k in ('ditas','fim')])]
        r=self.c.post(f'/api/dark/projeto/{ID}/cortes',json=dict(trechos=[dict(inicio=lista[0]['inicio'],fim=lista[2]['fim'],titulo='A luz')]))
        self.assertEqual(r.status_code,200,r.json);self.assertEqual((self.p/'estado').read_text(encoding='utf8'),'Pronto',(self.p/'log').read_text(encoding='utf8'))
        self.assertFalse((self.p/'motor.log').exists())
        (nome,x),=json.loads((self.p/'cortes.json').read_text(encoding='utf8')).items();self.assertEqual((x['pai'],x['titulo']),('video.mp4','A luz'))
        s=json.loads(subprocess.run(['ffprobe','-v','error','-show_entries','stream=width,height,sample_aspect_ratio,duration','-of','json',str(self.p/'saida/clips'/nome)],capture_output=True,check=True).stdout)['streams']
        self.assertEqual((s[0]['width'],s[0]['height'],s[0]['sample_aspect_ratio']),(1080,1920,'1:1'))
        for f in s:self.assertAlmostEqual(float(f['duration']),lista[2]['fim']-lista[0]['inicio'],delta=.1)
        self.assertEqual(list(self.p.glob('pe_*')),[]);self.assertIn(nome,json.loads((self.p/'publicacoes.json').read_text(encoding='utf8')))

    @FFMPEG
    def test_refazer_uma_cena_nao_toca_nas_outras(self):
        self.imagens();antes={f.name:f.read_bytes() for f in (self.p/'cenas').glob('*.jpg')}
        nova=subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=yellow:s=1280x720','-frames:v','1','-f','mjpeg','-'],capture_output=True,check=True).stdout
        with mock.patch.object(material,'preco',return_value=.03),mock.patch.object(material,'gerar',return_value=nova),mock.patch.object(montagem,'rostos',return_value={}):
            r=self.c.post(f'/api/dark/projeto/{ID}/cena',json=dict(i=2,modo='ia',imagem='yellow sea',busca=''))
        self.assertEqual(r.status_code,200,r.json);self.assertEqual((self.p/'log').read_text(encoding='utf8'),'')
        depois={f.name:f.read_bytes() for f in (self.p/'cenas').glob('*.jpg')};m=json.loads((self.p/'montagem.json').read_text(encoding='utf8'))
        for n in antes:self.assertEqual(depois.get(n),None if 'c2_' in n else antes[n],n)
        self.assertTrue(m['sujo']);self.assertIn(m['imagens'][2][0]['arquivo'],depois);self.assertTrue(m['imagens'][2][0]['enquadro'])
        self.assertIn('Monte o vídeo',self.c.post(f'/api/dark/projeto/{ID}/cortes',json=dict(trechos=[])).json['error'])
        # Falha não perde a imagem que havia nem trava o projeto.
        with mock.patch.object(material,'preco',return_value=.03),mock.patch.object(material,'gerar',side_effect=gemini.Recusa('sem cota')):
            self.c.post(f'/api/dark/projeto/{ID}/cena',json=dict(i=0,modo='ia',imagem='x',busca=''))
        self.assertEqual((self.p/'estado').read_text(encoding='utf8'),'Pronto');self.assertIn('sem cota',(self.p/'log').read_text(encoding='utf8'));self.assertTrue((self.p/'cenas/c0_0.jpg').is_file())

    def test_enquadro_corrigido_fica_guardado(self):
        r=lambda **k:self.c.post(f'/api/dark/projeto/{ID}/enquadro',json=dict(dict(arquivo='c0_0.jpg',modo='inteiro',foco=.25),**k)).status_code
        self.assertEqual([r(),r(foco=2),r(arquivo='../x')],[200,400,404])
        self.assertEqual(self.c.get('/api/dark/projeto/'+ID).json['cenas'][0]['imagens'][0]['enquadro'],dict(modo='inteiro',foco=.25))

    def test_rascunho_guarda_ate_capitulo_incompleto(self):
        x=dict(self.rot,cenas=self.rot['cenas'][:3],capitulos=['A','B']);x['cenas'][2]=dict(x['cenas'][2],capitulo=1)
        r=self.c.post('/api/dark/rascunho',json=dict(dados=dict(partes=[x],tela='horizontal')));self.assertEqual(r.status_code,200,r.json);id=r.json['id']
        self.assertEqual(self.c.get('/api/dark/rascunho/'+id).json['partes'][0]['capitulos'],['A','B']);self.assertEqual(self.c.get('/api/dark').json['rascunhos'][0]['id'],id)
        self.assertEqual(self.c.post(f'/api/dark/rascunho/{id}/apagar').status_code,200);self.assertEqual(self.c.get('/api/dark/rascunho/'+id).status_code,404)

    def test_estimativa_acima_do_limite_nao_cria_projeto(self):
        op=dict(receita='misterios',voz='antonio',imagens='ia',segundos=480,trilha=False,tela='horizontal',tema='Farol',partes=[roteiro_de(2,5)])
        with mock.patch.object(material,'preco',return_value=.0336):
            r=self.c.post('/api/dark/gerar',json=dict(op,limite=.1));self.assertEqual(r.status_code,400);self.assertIn('passa do limite',r.json['error'])
        self.assertEqual(len(list((self.base/'projetos').iterdir())),1)

class Publicar(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name).resolve();(self.base/'fila').mkdir();self.p=self.base/'projetos'/ID;clips=self.p/'saida/clips';clips.mkdir(parents=True)
        for n in ('video.mp4','corte_1.mp4'):(clips/n).write_bytes(b'video')
        (self.p/'nome').write_text('Farol',encoding='utf8');(self.p/'dark.json').write_text('{}');montagem.salvar(self.p,'cortes.json',{'corte_1.mp4':dict(pai='video.mp4')})
        for x in (mock.patch.object(studio,'base',self.base),mock.patch.object(studio,'jobs',self.base/'projetos'),mock.patch.object(studio,'store',Catalog(self.base)),mock.patch.dict(os.environ,{'BUFFER_API_KEY':'simulada'}),
                  mock.patch.object(capas,'duration',side_effect=lambda p:720 if p.name=='video.mp4' else 75),mock.patch.object(capas,'screen',side_effect=lambda p:capas.LARGA if p.name=='video.mp4' else (1080,1920))):
            x.start();self.addCleanup(x.stop)
        app=Flask('pub');agenda.install(app,self.base,None,studio.clip);app.add_url_rule('/fila/<i>/<name>',view_func=studio.queue,methods=['POST']);self.c=app.test_client()
        for n in ('video.mp4','corte_1.mp4'):self.c.post(f'/fila/{ID}/{n}')

    def itens(self):return {('longo' if i.get('formato') else i['rede']):i for i in self.c.get('/api/agenda').json['items']}
    def post(self,rota,**k):return self.c.post('/api/agenda/'+rota,json=k)
    def forcar(self,id,**k):
        f=self.base/'fila'/(id+'.json');s=Catalog(self.base);s.save(f,dict(s.load(f),**k))

    def test_longo_so_vai_ao_youtube_e_nunca_ao_buffer(self):
        x=self.itens();self.assertEqual(set(x),{'longo','youtube','tiktok'});self.assertEqual(x['longo']['rede'],'youtube')
        self.assertEqual((x['youtube']['pai'],x['youtube']['vinculo'],x['tiktok'].get('pai')),(ID,'Pendente',None))
        corpo=dict(nicho='chill',titulo='T',texto='x'*4000,ia=True,infantil=False,quando='2099-01-10T18:00',enviar=True,canal='c')
        with mock.patch.object(publicar,'request') as r,mock.patch.object(publicar,'upload') as u:
            resposta=self.c.post('/post/'+x['longo']['id'],json=corpo)
            self.assertEqual((resposta.status_code,'Shorts' in resposta.json['error']),(400,True));r.assert_not_called();u.assert_not_called()

    def test_pacote_leva_video_e_texto(self):
        r=self.c.get('/midia/pacote/'+self.itens()['longo']['id']);self.assertEqual(r.status_code,200)
        with zipfile.ZipFile(BytesIO(r.data)) as z:
            self.assertEqual(set(z.namelist()),{'video.mp4','publicacao.txt'});self.assertEqual(z.read('video.mp4'),b'video');self.assertIn('Programar',z.read('publicacao.txt').decode('utf-8-sig'))

    def test_publicacao_manual_liga_o_corte_e_nao_duplica(self):
        x=self.itens();video='abcdefghijk';manda=lambda id,url:self.post('publicado',id=id,url=url,quando='2026-01-10T18:00').status_code
        self.assertEqual([manda(x['longo']['id'],'https://exemplo.com/abcdefghijk'),manda(x['youtube']['id'],video)],[400,400])
        self.assertEqual(self.post('vinculo',id=x['youtube']['id'],confirmado=True).status_code,400) # ainda sem o vídeo completo
        self.assertEqual(manda(x['longo']['id'],f'https://www.youtube.com/watch?v={video}&t=3'),200)
        y=self.itens();self.assertEqual((y['longo']['status'],y['longo']['utc'],y['youtube']['paiId'],y['youtube']['vinculo']),('Publicado','2026-01-10T21:00:00Z',video,'Pendente'))
        self.assertEqual(self.post('vinculo',id=x['youtube']['id'],confirmado=True).status_code,200);self.assertEqual(self.itens()['youtube']['vinculo'],'Confirmado')
        # Preparar de novo não troca nem repete o que já saiu.
        self.c.post(f'/fila/{ID}/video.mp4');self.assertEqual(len(self.c.get('/api/agenda').json['items']),3);self.assertEqual(self.itens()['longo']['youtubeId'],video)
        self.assertEqual(self.c.post('/post/'+x['longo']['id'],json=dict(nicho='chill',titulo='T',texto='',ia=True,infantil=False,quando='',enviar=False)).status_code,409)

    def test_desempenho_separa_zero_de_sem_dado_e_respeita_a_janela(self):
        id=self.itens()['tiktok']['id'];v=dict(views=0,duracao=None,retencao=41.5,conversoes=None)
        self.assertEqual(self.post('metricas',id=id,janela='24h',valores=v).status_code,400) # nada publicado
        ha=lambda h:(datetime.now(timezone.utc)-timedelta(hours=h)).isoformat().replace('+00:00','Z')
        self.forcar(id,status='Agendado',utc=ha(30),bufferId='p1')
        self.assertEqual([self.post('metricas',id=id,janela=j,valores=v).status_code for j in ('24h','7d')],[200,400])
        m=self.itens()['tiktok']['metricas']['24h'];self.assertEqual((m['views'],m['duracao'],m['fonte']),(0,None,'manual'))
        self.assertEqual(self.post('metricas',id=id,janela='24h',valores=dict(views=-1)).status_code,400)

if __name__=='__main__':unittest.main()
