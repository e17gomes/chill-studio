"""Telas do documentário no Chrome, com o servidor de verdade e trabalhos pagos ou demorados simulados."""
import json, os, shutil, subprocess, sys, tempfile, threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from flask import Flask
from playwright.sync_api import sync_playwright
from waitress import create_server
from backend import studio
from backend.biblioteca.catalog import Catalog
from backend.cortes import capas
from backend.dark import cortes, custos, material, montagem, receitas, rotas
from backend.publicacao import agenda
from tests.test_diretor import BRIDGE as PONTE
from tests.test_documentario import BARRAS, ID, fala_de, roteiro_de

BRIDGE=PONTE.replace("if(payload.route.startsWith('/video/'))","if(/^\\/(video|midia)\\//.test(payload.route))")

def projeto(base):
    p=base/'projetos'/ID;(p/'cenas').mkdir(parents=True)
    rot=roteiro_de(6,8);rot['cenas'][2]['grafico']=BARRAS;ditas,fim=fala_de(rot['cenas'],10);n=len(rot['cenas'])
    ped=dict(receita=receitas.PRONTAS[0],roteiro=rot,tema='farol',voz='local',imagens='ia',segundos=480,trilha=False,tela='horizontal',visual={},limite=2,fontes=[],revisar=True)
    m=dict(ditas=ditas,fim=fim,cortes=[[i,i*300,300] for i in range(n)],avisos=[],anotado=True,imagens=[[dict(arquivo=f'c{i}_0.jpg',credito=None,gerada=i!=2,enquadro=dict(modo='recorte',foco=.5))] for i in range(n)])
    for nome,x in (('dark.json',ped),('montagem.json',m),('roteiro.json',dict(titulo='O farol',nicho='chill',script='',dark=True))):montagem.salvar(p,nome,x)
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=s=640x360','-frames:v','1',str(p/'cenas/c0_0.jpg')],check=True)
    for i in range(n):
        for nome in (f'c{i}_0.jpg',f'mini_c{i}_0.jpg'):
            if i or 'mini' in nome:shutil.copy(p/'cenas/c0_0.jpg',p/'cenas'/nome)
    custos.mudar(p,limite=2,estimativa=1.5)
    with custos.pagar(p,'gemini-teste','imagem',.0336):pass
    for nome,x in (('estado',montagem.ESPERA),('nome','O farol'),('log','Confira as cenas antes de montar.')):(p/nome).write_text(x,encoding='utf8')
    return p

def video(p,nome,tela):
    (p/'saida/clips').mkdir(parents=True,exist_ok=True)
    subprocess.run(['ffmpeg','-y','-v','error','-f','lavfi','-i',f'testsrc2=s={tela}:r=5','-t','3','-pix_fmt','yuv420p',str(p/'saida/clips'/nome)],check=True)

def montar(p,base,anotar,state):video(p,'video.mp4','640x360');montagem.salvar(p,'publicacoes.json',{'video.mp4':dict(titulo='O farol',texto='Texto')})

def cortar(p,lista,state):
    video(p,'corte_1.mp4','180x320');montagem.salvar(p,'cortes.json',{'corte_1.mp4':dict(lista[0],pai='video.mp4')})

def refazer(p,base,i,modo,state):pass

class Agora:
    """Fila que roda na hora."""
    def submit(self,f,*a):f(*a)

def test(fotos=None):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        base=Path(d).resolve();(base/'fila').mkdir();p=projeto(base);app=Flask('ui');pool=Agora()
        duracao=capas.duration
        with patch.object(studio,'base',base),patch.object(studio,'store',Catalog(base)),patch.object(studio,'jobs',base/'projetos'),patch.dict(os.environ,{'BUFFER_API_KEY':'','GEMINI_API_KEY':''}), \
             patch.object(montagem,'montar',montar),patch.object(cortes,'cortar',cortar),patch.object(montagem,'refazer',side_effect=refazer) as refeita,patch.object(material,'preco',return_value=.0336), \
             patch.object(capas,'duration',lambda v:720 if v.name.endswith('video.mp4') else duracao(v)):
            agenda.install(app,base,pool,studio.clip);rotas.install(app,base,pool);capas.install(app,base,pool,studio.store,agenda.lock)
            for rota,f in (('/lista',studio.listing),('/video/<i>/<name>',studio.video),('/',studio.home),('/agenda',studio.home),('/criacoes',studio.home),('/dark',studio.home),('/assets/<path:name>',studio.asset)):app.add_url_rule(rota,view_func=f)
            app.add_url_rule('/fila/<i>/<name>',view_func=studio.queue,methods=['POST'])
            server=create_server(app,host='127.0.0.1',port=0);threading.Thread(target=server.run,daemon=True).start();url=f'http://127.0.0.1:{server.effective_port}'
            try:
                with sync_playwright() as pw:
                    b=pw.chromium.launch(channel='chrome',headless=True);t=b.new_page(viewport=dict(width=1280,height=900));t.set_default_timeout(8000)
                    erros=[];t.on('pageerror',lambda e:erros.append(str(e)));t.add_init_script(BRIDGE)
                    def foto(nome):
                        if fotos:t.screenshot(path=f'{fotos}/{nome}.png')
                    botao=lambda nome:t.get_by_role('button',name=nome,exact=True);aba=lambda nome:t.get_by_role('tab',name=nome,exact=True).click()
                    try:
                        t.goto(f'{url}/#{ID}')
                        # Revisão das cenas antes de montar: refazer uma, corrigir o quadro e mudar o limite.
                        t.get_by_text('Montar não gasta com IA.',exact=False).wait_for();t.locator('ol li:has(img)').nth(7).wait_for()
                        foto('1-cenas')
                        botao('Ajustar cena 2').click();foto('2-cena');botao('Gerar outra imagem').click();t.get_by_role('alertdialog').get_by_role('button',name='Gerar imagem').click()
                        t.wait_for_function('()=>document.querySelector("[role=alertdialog]")===null');t.wait_for_timeout(400);assert refeita.call_args.args[2:4]==(1,'ia')
                        t.get_by_role('combobox',name='Quadro nos cortes').click();t.get_by_role('option',name='Imagem inteira',exact=False).click();botao('Salvar quadro').click()
                        t.wait_for_function('()=>[...document.querySelectorAll("button")].some(x=>x.textContent==="Salvar quadro"&&x.disabled)')
                        assert json.loads((p/'montagem.json').read_text(encoding='utf8'))['imagens'][1][0]['enquadro']['modo']=='inteiro'
                        aba('Gastos');t.get_by_label('Limite de gasto em dólares').fill('3');botao('Salvar limite').click();t.get_by_text('Limite salvo.').wait_for();foto('3-gastos');assert custos.ler(p)['limite']==3
                        botao('Montar vídeo').click()
                        # Cortes sugeridos, capítulos com tempo e miniatura deitada.
                        aba('Fazer cortes');t.get_by_text('Cortes para Shorts e TikTok').wait_for();t.get_by_label('Título').nth(4).wait_for()
                        foto('4-cortes')
                        t.get_by_text('Capítulos com os tempos reais').click();t.get_by_text('1:20 a 2:40',exact=False).wait_for()
                        botao('Gerar 5 cortes').click();t.get_by_text('· 1 pronto',exact=False).wait_for();aba('Vídeos')
                        botao('Editar capa').first.click();t.get_by_label('Título da capa').fill('O farol apagou');botao('Salvar e atualizar prévia').click();t.locator('.coverPreview[data-wide=true] img').wait_for(timeout=40000)
                        t.get_by_text('Tamanho da lista do YouTube no celular').wait_for();t.wait_for_timeout(500);foto('5-miniatura');t.keyboard.press('Escape')
                        # Vídeo completo por envio manual; o corte fica ligado a ele.
                        for n in ('video.mp4','corte_1.mp4'):t.evaluate('n=>fetch("/fila/'+ID+'/"+n,{method:"POST"})',n)
                        t.goto(url+'/agenda');t.locator('.agenda .abrir').nth(1).wait_for()
                        def abrir(cartao): # só um vídeo fica aberto por vez
                            g=t.locator('.grupo').filter(has=cartao)
                            if g.get_attribute('data-aberto')=='false':g.locator('.abrir').click()
                        longo=t.locator('article').filter(has_text='YouTube · vídeo longo');abrir(longo);longo.wait_for();foto('6-agenda')
                        assert longo.get_by_role('button',name='Agendar no Buffer').count()==0 and '#Shorts' not in longo.locator('textarea').input_value()
                        s=studio.store;f=next(x for x in (base/'fila').glob('*.json') if s.load(x).get('formato'));ontem=datetime.now(timezone(timedelta(hours=-3)))-timedelta(hours=30)
                        s.save(f,dict(s.load(f),quando=ontem.strftime('%Y-%m-%dT%H:%M')));t.reload();t.locator('.agenda .abrir').nth(1).wait_for();abrir(longo)
                        longo.get_by_label('Link do vídeo no YouTube').fill('https://youtu.be/abcdefghijk');longo.get_by_role('button',name='Registrar publicação').click();longo.get_by_text('Publicado',exact=False).first.wait_for()
                        curto=t.locator('article.youtube').filter(has_text='Vídeo completo · vínculo pendente');abrir(curto);curto.locator('summary',has_text='vínculo').click();curto.get_by_role('button',name='Já associei no Studio').click();t.locator('summary',has_text='vínculo confirmado').wait_for()
                        abrir(longo);longo.locator('summary',has_text='Desempenho').click();longo.get_by_label('Visualizações').fill('0');longo.get_by_role('button',name='Salvar números').click();t.get_by_text('Desempenho salvo.').wait_for()
                        t.get_by_text('Comparar documentários e cortes').click();linha=t.locator('tr',has_text='Vídeo completo');linha.wait_for();numeros=linha.locator('td').all_inner_texts()[2:];assert numeros==['0','sem dado','sem dado','sem dado'],numeros
                        foto('7-acompanhar')
                        # Roteiro com capítulos na criação.
                        t.goto(url+'/criacoes');t.get_by_role('link',name='Canal dark').click();t.get_by_role('combobox',name='Duração').click();t.get_by_role('option',name='8 minutos',exact=False).click()
                        t.locator('[data-step=roteiro]').click();t.get_by_label('Resposta da outra IA').fill(json.dumps(roteiro_de(3,4)));t.get_by_role('button',name='Usar resposta',exact=False).click()
                        t.get_by_role('button',name='Subir capítulo 3').click();t.get_by_label('Capítulo 2',exact=True).get_by_text('Parte 2',exact=False).first.wait_for();foto('8-criar')
                        t.get_by_role('button',name='Salvar roteiro',exact=False).click();t.get_by_text('Roteiro salvo',exact=False).first.wait_for()
                        t.get_by_role('link',name='Meus vídeos').click();t.get_by_role('heading',name='Meus vídeos').wait_for();t.get_by_role('link',name='Canal dark').click()
                        t.get_by_label('Capítulo 2',exact=True).get_by_text('Parte 2',exact=False).first.wait_for() # trocar de tela não perde o roteiro
                        t.reload();t.get_by_text('Roteiros salvos',exact=False).click();t.get_by_role('button',name='Abrir roteiro Farol').click()
                        t.get_by_label('Capítulo 2',exact=True).get_by_text('Parte 2',exact=False).first.wait_for();foto('9-reaberto')
                        assert not erros,erros
                    except Exception:
                        if fotos:t.screenshot(path=f'{fotos}/erro.png',full_page=True)
                        raise
                    b.close()
            finally:server.close()
    print('OK')

if __name__=='__main__':test(*sys.argv[1:2])
