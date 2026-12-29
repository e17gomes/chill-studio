import unittest, wave
from array import array
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from backend.criacoes import gabarito, palco, visual
from backend.criacoes.visual import lugar, personagem, resolver
from motor import roles

CAST=[dict(name='Mia'),dict(name='Téo'),dict(name='Bento')]

class Visual(unittest.TestCase):
    def test_personagem(self):
        d=personagem(dict(name='Mia',look='Gata roxa de óculos amarelos, capa vermelha e cartola preta, pequena',voice='aguda'))
        self.assertEqual((d['especie'],d['pele'],d['voz']),('gato','7d3fc4','F2'))
        self.assertEqual({a['tipo']:a['cor'] for a in d['acessorios']},{'oculos':'ffd034','capa':'dd2540','cartola':'26222f'})
        self.assertLess(d['altura'],1);self.assertGreater(d['tom'],1)
        d=personagem(dict(name='Amora',look='Cabeça de framboesa, pele rubi, cabelo verde ondulado, vestido vinho. Casada com Bento.'))
        self.assertEqual((d['especie'],d['cabelo'],d['cabelo_cor'],d['roupa'],d['roupa_cor']),('framboesa','ondulado','3aa454','vestido','7b1838'))
        self.assertEqual(personagem(dict(name='Lia',look='jaqueta laranja'))['especie'],'humano')
        self.assertEqual(personagem({}),personagem({}))

    def test_cada_um_com_a_sua_voz(self):
        cast=[]
        for look in ('menina','mulher','moça','senhora','homem','rapaz','rei'):
            cast.append(personagem(dict(look=look),[c['voz'] for c in cast]))
        voices=[c['voz'] for c in cast]
        self.assertEqual(len(set(voices)),7)
        self.assertEqual([v[0] for v in voices],list('FFFFMMM'))
        self.assertNotIn('M2',voices,'M2 é do narrador')
        self.assertEqual([c['tom'] for c in cast][:2],[1.1,1])

    def test_dialogo_rapido(self):
        """As duplas prontas saem como descritas, em qualquer cenário, com as vozes escolhidas."""
        from backend.criacoes import rapido
        want=dict(amigos=('humano','humano'),bichos=('gato','cachorro'),floresta=('coelho','raposa'),espaco=('alien','robo'))
        self.assertEqual(set(want),set(rapido.DUPLAS))
        falas=[(2,'Era uma vez.','M2'),(0,'Vamos para a praia?','F3'),(1,'Que medo!','M5'),(0,'Olha!','F3')]
        for pair,kinds in want.items():
            cast,places,scenes=rapido.montar(falas,pair)
            self.assertEqual(tuple(c['especie'] for c in cast),kinds)
            self.assertEqual([places[s['lugar']]['nome'] for s in scenes],['parque','praia','praia','praia'])
            self.assertEqual([(s['who'],s['voz'],len(s['cast'])) for s in scenes],[(-1,'M2',2),(0,'F3',2),(1,'M5',2),(0,'F3',2)])
            self.assertEqual((scenes[2]['moods'],scenes[3]['moods']),({'1':'medo'},{'0':'surpreso'}))
        for key,kind,light in (('dia','parque','dia'),('floresta','floresta','dia'),('noite','cidade','noite'),('praia','praia','dia'),('cidade','cidade','dia')):
            place=rapido.montar(falas,'amigos',key)[1]
            self.assertEqual([(p['nome'],p['luz']) for p in place],[(kind,light)])
        self.assertEqual([p['nome'] for p in rapido.montar(falas,'amigos','auto',['dia','cidade','cidade','dia'])[1]],['parque','cidade','parque'])

    def test_gabarito(self):
        """Tudo o que o gabarito manda a IA escrever precisa ser reconhecido pelo palco."""
        first=lambda t:{k:v[0] for k,v in t.items()}
        for table in (first(visual.ESPECIES),visual.CABELOS,visual.ROUPAS,visual.ACESSORIOS,first(visual.LUGARES),visual.ITENS,visual.CLIMAS):
            for key in table:
                self.assertIn(key,[k for _,k in visual.hits(visual.norm(gabarito.FRASES.get(key,key)),table)])

    def test_lugar(self):
        d=lugar('Cozinha com paredes azuis e porta vermelha, noite de chuva')
        self.assertEqual((d['nome'],d['interior'],d['ceu'],d['luz'],d['clima']),('cozinha',True,'2f74dd','noite',['chuva']))
        self.assertIn(dict(tipo='porta',cor='dd2540'),d['itens'])
        self.assertEqual(lugar('sala de aula')['nome'],'sala de aula')

    def test_cenas(self):
        places,s=resolver(CAST,[
            dict(place='Floresta',action='Mia entra correndo. Câmera aproxima.',line='Oi'),
            dict(action='Téo pula, plano aberto',line='Olá',who='Téo'),
            dict(action='Mia foge.',line='Tchau',who='Mia'),
            dict(line='Acabou.',who='N'),
            dict(place='Praia',cast=['Bento'],who='Bento',line='E eu?',camera='orbita',move='danca',mood='triste')])
        self.assertEqual([p['nome'] for p in places],['floresta','praia'])
        self.assertEqual([x['lugar'] for x in s],[0,0,0,0,1])
        self.assertEqual([x['cast'] for x in s],[[0],[0,1],[0,1],[1],[2]])
        self.assertEqual([x['who'] for x in s],[0,1,0,-1,2])
        self.assertEqual((s[0]['camera'],s[1]['camera'],s[1]['moves'],s[2]['moves']),('aproxima','aberto',{'1':'pula'},{'0':'sai'}))
        self.assertEqual((s[4]['camera'],s[4]['moves'],s[4]['moods']),('orbita',{'2':'danca'},{'2':'triste'}))

    def test_lugar_lido_da_acao_nao_reinicia(self):
        places,s=resolver(CAST,[dict(action='Cozinha escura. Mia fala.'),dict(action='Bento entra na cozinha.'),dict(action='Mia aponta.')])
        self.assertEqual((len(places),places[0]['luz']),(1,'penumbra'))

    def test_palavras_que_enganavam(self):
        # #19, #20, #25: "bloco" no cenário ou na profissão não é corpo; céu e cor só do que foi dito.
        self.assertFalse(personagem(dict(name='Eli',look='menino que monta blocos'))['bloco'])
        self.assertTrue(personagem(dict(name='Eli',look='homem de cabeça quadrada'))['bloco'])
        p=personagem(dict(name='Ana',look='mulher, cardigã verde-sálvia, calça mostarda'))
        self.assertEqual((p['roupa'],p['roupa_cor']),('jaqueta','9caf88'))

    def test_quatro_patas(self):
        self.assertTrue(personagem(dict(name='Ben',look='cachorro caramelo de quatro patas'))['quatro'])
        self.assertFalse(personagem(dict(name='Ben',look='cachorro caramelo'))['quatro'])

    def test_vozes_dividem_o_elenco(self):
        cast=[]
        for i in range(7):cast.append(personagem(dict(name=f'H{i}',look='homem'),[c['voz'] for c in cast]))
        self.assertEqual(len({(c['voz'],c['tom']) for c in cast}),7)

    def test_so_a_voz(self):
        s=resolver(CAST,[dict(who='Mia',line='Oi',cast=['Téo']),dict(who='Mia',line='Oi',cast=['Mia'])])[1]
        self.assertEqual([(x['who'],x['narra'],x['cast']) for x in s],[(-1,0,[1]),(0,-1,[0])])

    def test_objetos_e_avisos(self):
        s=resolver(CAST,[dict(action='Mia segura uma peça azul. Téo martela.',line='Oi')])[1][0]
        self.assertEqual((s['moves'],list(s['objetos'])),({'0':'segura','1':'martela'},['0']))
        fora=visual.avisos(CAST,[dict(place='Floresta',action='Mia pilota um helicóptero.',line='Oi')])
        self.assertTrue(any('helicóptero' in x for x in fora),fora)
        self.assertEqual(visual.avisos(CAST,[dict(place='Floresta',action='Mia e Téo andam.',line='Oi')]),[])

    def test_legenda_nao_atravessa_frase(self):
        fala=dict(line='Precisou de seis. E eu só pego céu.',start=0,end=4)
        self.assertEqual([t[2] for t in palco.trechos(fala)],['Precisou de seis.','E eu só pego céu.'])
        fala['frases']=[dict(texto='Precisou de seis.',start=0,end=1),dict(texto='E eu só pego céu.',start=1.5,end=4)]
        self.assertEqual([t[:2] for t in palco.trechos(fala)],[(0,1),(1.5,4)])
        self.assertEqual(roles.frases('O Sr. João foi... mas voltou! E agora?'),['O Sr. João foi... mas voltou!','E agora?'])

    def test_frases_no_audio(self):
        # Um segundo de som, meio de silêncio, dois de som: o corte cai no silêncio.
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'a.wav'
            som=lambda n:array('h',[8000 if k//50%2 else -8000 for k in range(n)])
            with wave.open(str(path),'wb') as w:
                w.setparams((1,2,8000,0,'NONE',''));w.writeframes((som(8000)+array('h',[0]*4000)+som(16000)).tobytes())
            a,b=roles.no_audio(path,'Fala curta. Fala bem mais comprida.')
        self.assertAlmostEqual(a[2],1,delta=.05);self.assertAlmostEqual(b[1],1.5,delta=.05);self.assertAlmostEqual(b[2],3.5,delta=.05)

    @unittest.skipUnless(list(palco.base.glob('Godot*console.exe')),'sem o Godot')
    def test_vocabulario_desenhado(self):
        # O palco desenha todo o vocabulário em cada estilo; quadro() acusa qualquer erro do Godot.
        roda=lambda items,i:list(items)[i%len(items)]
        elenco=[dict(personagem(dict(name=f'P{i}',look='')),especie=e,fruta=e in visual.FRUTAS,cabelo=roda(visual.CABELOS,i),roupa=roda([*visual.ROUPAS,'nenhum'],i),
            bloco=i%9==8,quatro=i%2==1,acessorios=[dict(tipo=roda(visual.ACESSORIOS,k),cor='dd2540') for k in (i,i+9)]) for i,e in enumerate(['humano',*visual.ESPECIES])]
        def cena(estilo,i,onde='sala'):
            fala=dict(lugar=0,who=0,line='Oi',cast=[0,1,2,3],camera='',inicio=0,fim=4,start=0,end=4,cues=[dict(start=0,end=4,value='XABCDEFG'[i//4%8])],
                moves={str(k):roda(visual.ACOES,i+k) for k in range(4)},objetos={str(k):'dd2540' for k in range(4)},moods={str(k):roda(visual.EMOCOES,i+k) for k in range(4)})
            return palco.quadro(dict(visual=estilo,elenco=[roda(elenco,i+k) for k in range(4)],lugares=[lugar(onde)],quadro=1.1,lines=[fala]))
        with ThreadPoolExecutor(3) as ex:
            provas=[(e,i) for e in ('2d','roblox','minecraft') for i in range(0,len(elenco),4)]
            provas+=[(e,0,onde) for e in ('roblox','minecraft') for onde in visual.LUGARES]
            for foto in ex.map(lambda p:cena(*p),provas):self.assertEqual(foto[:2],b'\xff\xd8')

if __name__=='__main__':unittest.main()
