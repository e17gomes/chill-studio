"""Canal dark sem rede, sem chave e sem FFmpeg: tempo das palavras, cortes, leitura da IA, licenças e rotas."""
import json, random, re, tempfile, unittest
from array import array
from pathlib import Path
from unittest import mock
from flask import Flask
from backend.dark import gemini, material, montagem, receitas, roteiro, rotas

CENAS=[dict(fala=f'Fala número {n} da história.',tipo='real',busca='Lighthouse',imagem='sea') for n in range(4)]
ROTEIRO=dict(titulo='Teste',descricao='D',hashtags=['#Um dois'],cenas=CENAS,conferir=[])

class Tempo(unittest.TestCase):
    def test_palavras_seguem_os_marcos_mesmo_com_divisao_diferente(self):
        x=montagem.palavras('Em 1900, sumiram três.'.split(),[('Em',0,.2),('1900',.3,1),('sumiram',1.2,1.6),('três',1.7,2)])
        self.assertEqual([p[0] for p in x],['Em','1900,','sumiram','três.'])
        self.assertAlmostEqual(x[2][1],1.2);self.assertAlmostEqual(x[-1][2],2)
        frase=montagem.palavras('uma frase inteira aqui'.split(),[('uma frase inteira aqui',1,3)])
        self.assertAlmostEqual(frase[0][1],1);self.assertAlmostEqual(frase[-1][2],3)
        self.assertTrue(all(a[2]<=b[1]+1e-6 for a,b in zip(frase,frase[1:])))

    def test_apertar_tira_o_silencio_e_corrige_o_tempo(self):
        r=1000;alto=array('h',[9000,-9000]*(r//2));mudo=array('h',[0]*(2*r))
        som,novo=montagem.apertar(alto+mudo+alto,r)
        self.assertAlmostEqual(len(som)/r,2+montagem.RESPIRO,delta=.05)
        self.assertAlmostEqual(novo(3),1+montagem.RESPIRO,delta=.05);self.assertAlmostEqual(novo(.5),.5)

    def test_planos_cobrem_o_video_sem_buraco(self):
        ditas,t=[],0
        for c in CENAS:
            for w in c['fala'].split():ditas.append((w,t,t+.8));t+=1
        for s in range(20):
            x=montagem.planos(CENAS,ditas,t,receitas.PRONTAS[0],random.Random(s))
            self.assertEqual(x[0][1],0);self.assertEqual(sum(n for _,_,n in x),round(t*montagem.FPS))
            self.assertTrue(all(n>0 for _,_,n in x));self.assertEqual({i for i,_,_ in x},{0,1,2,3})

    def test_legenda_nao_aceita_comando_do_roteiro(self):
        ass=montagem.legenda([('{\\fs900}oi',0,1),('fim.',1,2)],2,receitas.PRONTAS[0],[],1200)
        self.assertNotIn('fs900}',ass);self.assertEqual(ass.count('Dialogue: 1'),2)

    def test_letreiros_prometem_so_a_parte_que_existe(self):
        rot=dict(ROTEIRO,chamada='Três sumiram',cta='Siga para ver');ini={0:0,1:3,4:20}
        fala=lambda parte,total,**k:[x[2] for x in montagem.tarjas(dict(roteiro=dict(rot,**k),parte=parte,total=total),[],ini,24)]
        self.assertEqual(fala(1,2),['Três sumiram','Parte 1 de 2','Parte 2 no perfil']);self.assertEqual(fala(2,2)[-1],'Siga o canal')
        self.assertEqual([montagem.quebra(s) for s in ('3 sumiram. 1 pista ficou.','Ele quebrou a única regra','{x}Oi')],['3 SUMIRAM.\\N1 PISTA FICOU.','ELE QUEBROU A\\NÚNICA REGRA','XOI'])
        self.assertEqual(fala(1,1,cta='Foi a onda?'),['Três sumiram','Qual a sua opinião?']);self.assertEqual(fala(1,1,cta='',chamada=''),[])

class Leitura(unittest.TestCase):
    def test_resposta_com_conversa_em_volta(self):
        x=roteiro.ler(roteiro.json_de('Claro!\n```json\n'+json.dumps(ROTEIRO)+'\n```'))
        self.assertEqual(x['hashtags'],['#Umdois']);self.assertEqual(len(x['cenas']),4)
        for ruim in ('sem json','{"titulo":',json.dumps(dict(ROTEIRO,cenas=CENAS[:2])),json.dumps(dict(ROTEIRO,titulo=''))):
            with self.assertRaises(ValueError):roteiro.ler(roteiro.json_de(ruim))

    def test_receitas_prontas_e_de_fora(self):
        self.assertEqual(len({x['id'] for x in receitas.PRONTAS}),len(receitas.PRONTAS))
        for x in receitas.PRONTAS:self.assertNotIn('id',receitas.validar(x))
        for k,v in dict(cor='red',fonte='../x',estruturas=['uma'],corte=.1,fatos='sim',voz='a b',nome='').items():
            with self.assertRaises(ValueError,msg=k):receitas.validar(dict(receitas.PRONTAS[0],**{k:v}))

    def test_so_licenca_que_permite_vender_e_editar(self):
        for n in ('CC BY-SA 4.0','CC BY-NC 2.0','CC BY-ND 3.0','GFDL','Fair use',''):self.assertIsNone(material.livre(n),n)
        for n in ('CC BY 4.0','CC0','Public domain','CC BY 3.0 us'):self.assertTrue(material.livre(n),n)

    def test_cena_sem_foto_usa_a_do_tema_e_nunca_repete(self):
        foto=lambda n:dict(id=n,titulo=n,fala=n,lado=900,autor='a',pagina='',licenca='CC0',exige=False,arquivo='https://x/'+n)
        with mock.patch.object(material,'paginas',return_value={'Farol':('f1.jpg',['f2.jpg','f3.jpg']),'Poema':('p.jpg',[])}),\
             mock.patch.object(material,'fichas',side_effect=lambda nomes:{n:foto(n) for n in nomes}),mock.patch.object(material,'openverse',return_value=[]),\
             mock.patch.object(material,'baixar',return_value=b'x'),mock.patch.object(material,'tamanho'):
            a=material.Acervo([],['Farol','Poema','Nada'])
            self.assertEqual([a.foto(b)[1]['titulo'] for b in ('Farol','Poema','Nada','Nada')],['f1.jpg','p.jpg','f2.jpg','f3.jpg']);self.assertIsNone(a.foto('Nada'))

    def test_artigo_parecido_nao_vira_fonte(self):
        with mock.patch.object(roteiro,'artigos',return_value=[dict(title='Lista de ilhas da Escócia',index=1)]):
            self.assertEqual(roteiro.fatos('Ilhas Flannan'),[])
        with mock.patch.object(roteiro,'artigos',side_effect=OSError),self.assertRaises(ValueError):roteiro.fatos('Ilhas Flannan')

class Rotas(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name);(self.base/'projetos').mkdir()
        self.pool=mock.Mock();app=Flask('dark');rotas.install(app,self.base,self.pool);self.c=app.test_client()
        env=mock.patch.dict('os.environ');env.start();self.addCleanup(env.stop)
        import os;os.environ.pop('GEMINI_API_KEY',None)
        self.op=dict(receita='misterios',voz='antonio',imagens='aberto',segundos=60,trilha=True)

    def test_gerar_cria_projeto_que_a_biblioteca_le(self):
        r=self.c.post('/api/dark/gerar',json=dict(self.op,tema='Farol',partes=[ROTEIRO]))
        self.assertEqual(r.status_code,200,r.json)
        p=self.base/'projetos'/r.json['ids'][0];self.assertEqual((p/'estado').read_text(encoding='utf8'),'Na fila')
        self.assertEqual(json.loads((p/'roteiro.json').read_text(encoding='utf8'))['titulo'],'Teste');self.pool.submit.assert_called_once()

    def test_serie_vira_um_projeto_por_parte_na_ordem(self):
        for lote in (False,True):
            self.pool.reset_mock();antes=set((self.base/'projetos').iterdir())
            if not lote:self.assertEqual(self.c.post('/api/dark/gerar',json=dict(self.op,tema='Farol',partes=[ROTEIRO]*2)).status_code,200)
            else:
                with mock.patch.object(gemini,'chave',return_value='k'),mock.patch.object(roteiro,'fatos',return_value=[('A','https://pt.wikipedia.org/wiki/A','fato')]),\
                     mock.patch.object(gemini,'escrever',return_value=json.dumps(dict(partes=[ROTEIRO]*2))):
                    self.assertEqual(self.c.post('/api/dark/lote',json=dict(self.op,partes=2,temas=[dict(tema='x',pesquisa='A')])).status_code,200)
                    _,p,_,escrever,_=self.pool.submit.call_args.args
                    um=escrever(json.loads((p/'dark.json').read_text(encoding='utf8')));self.assertEqual((um['parte'],um['total'],um['roteiro']['titulo']),(1,2,'Teste | Parte 1'))
            nomes=sorted((x/'nome').read_text(encoding='utf8') for x in set((self.base/'projetos').iterdir())-antes)
            self.assertEqual(nomes,['Teste | Parte 2','x'] if lote else ['Teste | Parte 1','Teste | Parte 2'])

    def test_sem_chave_explica_e_nao_enfileira(self):
        for rota,extra in (('gerar',dict(imagens='ia',tema='x',partes=[ROTEIRO])),('gerar',dict(voz='gemini',tema='x',partes=[ROTEIRO])),('lote',dict(temas=[dict(tema='x')])),('temas',{})):
            r=self.c.post('/api/dark/'+rota,json=dict(self.op,**extra));self.assertEqual(r.status_code,400);self.assertIn('Gemini',r.json['error'])
        for ruim in (dict(voz='../x'),dict(segundos=999),dict(receita='nada'),dict(trilha='sim')):
            self.assertGreaterEqual(self.c.post('/api/dark/gerar',json=dict(self.op,tema='x',partes=[ROTEIRO],**{**ruim}) if not set(ruim)&set(self.op) else {**self.op,'tema':'x','partes':[ROTEIRO],**ruim}).status_code,400)
        self.pool.submit.assert_not_called()

    def test_estrutura_nao_repete_e_historico_entra_no_pedido(self):
        rec=receitas.PRONTAS[0];usadas=rec['estruturas'][:-1]
        (self.base/'dark.json').write_text(json.dumps(dict(receitas=[],historico=dict(misterios=[dict(tema='T',titulo='Já feito',estrutura=e) for e in usadas]))),encoding='utf8')
        with mock.patch.object(roteiro,'fatos',return_value=[('A','https://pt.wikipedia.org/wiki/A','fato')]):
            r=self.c.post('/api/dark/roteiro',json=dict(receita='misterios',modo='pedido',tema='Novo',segundos=60)).json
        self.assertEqual(r['estrutura'],rec['estruturas'][-1]);self.assertIn('Já feito',r['pedido'])

    def test_skill_de_fora_entra_e_sai(self):
        nova=json.dumps({k:v for k,v in dict(receitas.PRONTAS[0],nome='Minha').items() if k!='id'})
        id=self.c.post('/api/dark/skill',json=dict(skill=nova)).json['id']
        self.assertIn('Minha',[x['nome'] for x in self.c.get('/api/dark').json['receitas']])
        self.assertEqual(self.c.post(f'/api/dark/skill/{id}/apagar',json={}).status_code,200)
        self.assertEqual(self.c.post('/api/dark/skill/misterios/apagar',json={}).status_code,400)

    def test_chave_so_fica_se_o_google_aceitar_e_nunca_volta(self):
        with mock.patch.object(gemini,'chamar',side_effect=gemini.Recusa('não')):self.assertEqual(self.c.post('/api/dark/chave',json=dict(key='abc')).status_code,400)
        self.assertFalse(gemini.arquivo(self.base).exists())
        with mock.patch.object(gemini,'chamar',return_value={}):r=self.c.post('/api/dark/chave',json=dict(key='segredo123'))
        self.assertTrue(r.json['gemini']);self.assertNotIn('segredo123',r.text);self.assertNotIn(b'segredo123',gemini.arquivo(self.base).read_bytes());self.assertEqual(gemini.chave(self.base),'segredo123')

if __name__=='__main__':unittest.main()
