import unittest
from backend.criacoes import gabarito, visual
from backend.criacoes.visual import lugar, personagem, resolver

CAST=[dict(name='Mia'),dict(name='Téo'),dict(name='Bento')]

class Visual(unittest.TestCase):
    def test_personagem(self):
        d=personagem(dict(name='Mia',look='Gata roxa de óculos amarelos, capa vermelha e cartola preta, pequena',voice='aguda'))
        self.assertEqual((d['especie'],d['pele'],d['voz']),('gato','7d3fc4','pf_dora'))
        self.assertEqual({a['tipo']:a['cor'] for a in d['acessorios']},{'oculos':'ffd034','capa':'dd2540','cartola':'26222f'})
        self.assertLess(d['altura'],1);self.assertGreater(d['tom'],1)
        d=personagem(dict(name='Amora',look='Cabeça de framboesa, pele rubi, cabelo verde ondulado, vestido vinho. Casada com Bento.'))
        self.assertEqual((d['especie'],d['cabelo'],d['cabelo_cor'],d['roupa'],d['roupa_cor']),('framboesa','ondulado','3aa454','vestido','7b1838'))
        self.assertEqual(personagem(dict(name='Lia',look='jaqueta laranja'))['especie'],'humano')
        self.assertEqual(personagem({}),personagem({}))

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

if __name__=='__main__':unittest.main()
