from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
import subprocess, sys, threading, json
from unittest.mock import patch
from flask import Flask
from waitress import create_server
from playwright.sync_api import sync_playwright
from backend import studio
from backend.biblioteca.catalog import Catalog
from backend.criacoes import diretor, gabarito

SCRIPT='''Título: Demo
Série: Noites da Lia
Estilo: 2D infantil
Personagens:
Lia: menina de tranças
Nico: robô azul, voz grave

[Cozinha azul à noite] Lia entra correndo. Câmera aproxima.
Lia (com medo): Tem alguém lá fora!
Nico: Deixa comigo.
[Floresta com vagalumes]
N: Ninguém dormiu naquela noite.
Zuri: Eu dormi.'''

# A interface só fala com o app pelo IPC do Tauri; aqui ele vira HTTP no servidor de teste.
BRIDGE='''window.__TAURI_INTERNALS__={convertFileSrc:p=>p,invoke:async(cmd,{payload}={})=>{
 if(cmd!=='studio')return null
 if(payload.route.startsWith('/video/'))return payload.route
 const r=await fetch(payload.route,{method:'body' in payload&&payload.body!==undefined?'POST':'GET',headers:{'Content-Type':'application/json',Accept:'application/json'},body:payload.body===undefined?undefined:JSON.stringify(payload.body)})
 const j=await r.json().catch(()=>({}))
 if(!r.ok)throw j.error||'Falha '+r.status+' '+payload.route
 return j}}'''

def fake_render(p):
    out=p/'saida/clips';out.mkdir(parents=True)
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=red:s=180x320:r=24','-t','1','-pix_fmt','yuv420p',str(out/'episodio.mp4')],check=True)
    (p/'estado').write_text('Pronto')

def legacy(client,base):
    """Séries antigas com MP4 importado continuam montáveis pela API."""
    clips=[]
    for i in range(2):
        cmd=['ffmpeg','-v','error','-f','lavfi','-i',f'color=c={"red" if i else "blue"}:s=180x320:r=24']
        if i:cmd+=['-f','lavfi','-i','sine=frequency=440']
        subprocess.run(cmd+['-t','1','-pix_fmt','yuv420p',str(base/f'{i}.mp4')],check=True)
        clips.append(client.post('/api/diretor/clipe',data={'file':(base/f'{i}.mp4').open('rb')}).get_json()['clip'])
    r=client.post('/api/diretor/montar',json=dict(titulo='Antigo',nicho='novelas',subs=True,scenes=[dict(clip=c,approved=True,seconds=4,line='Teste') for c in clips]))
    return r.get_json()['id']

def test():
    shots=sys.argv[1] if len(sys.argv)>1 else None
    jpg=subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=teal:s=432x768','-frames:v','1','-f','mjpeg','-'],capture_output=True,check=True).stdout
    with TemporaryDirectory() as d, ThreadPoolExecutor(1) as pool, patch.object(studio,'jobs',Path(d)/'projetos'), patch.object(studio,'store',Catalog(Path(d))), \
         patch.object(diretor.palco,'quadro',return_value=jpg) as frame, patch.object(diretor.palco,'render',fake_render):
        base=Path(d)
        studio.jobs.mkdir()
        app=Flask('test')
        diretor.install(app,base,pool)
        for route,func in [('/criacoes',studio.home),('/assets/<path:name>',studio.asset),('/lista',studio.listing),('/video/<i>/<name>',studio.video)]:
            app.add_url_rule(route,view_func=func)
        client=app.test_client()
        actor=dict(name='Mia',look='gata')
        for bad in (dict(actors=[]),dict(scenes=[]),dict(scenes=[{}]*101),dict(scenes=[dict(seconds=5)]),dict(scenes=[dict(line='x'*301)]),dict(titulo=''),dict(visual='4d'),dict(nicho='chill'),dict(scenes=[dict(line='...')]),dict(actors=[dict(name='x',look='y'*2001)])):
            assert client.post('/api/diretor/gerar',json=dict(dict(titulo='T',nicho='animacoes',actors=[actor],scenes=[{}]),**bad)).status_code==400,bad
        assert client.post('/api/diretor/previa',json=dict(actors=[actor],scenes=[{}],index=1)).status_code==400
        full=dict(titulo='Longo',nicho='animacoes',actors=[dict(actor,look='gata roxa '*200)]*20,scenes=[dict(line='Oi')]*100)
        with patch.object(pool,'submit'):assert client.post('/api/diretor/gerar',json=full).status_code==200
        old=legacy(client,base)
        server=create_server(app,host='127.0.0.1',port=0)
        threading.Thread(target=server.run,daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch(channel='chrome',headless=True)
                p=browser.new_page(viewport={'width':390,'height':820})
                p.set_default_timeout(12000)
                errors=[]
                p.add_init_script(BRIDGE)
                p.on('pageerror',lambda e:errors.append(str(e)))
                p.goto(f'http://127.0.0.1:{server.effective_port}/criacoes')
                def click(t):p.get_by_role('button',name=t,exact=True).first.click()
                def shot(n):
                    if shots:p.locator('.director').screenshot(path=f'{shots}/{n}.png')
                p.locator('.seriesPicker summary').click()
                click('Nova série')
                assert not p.get_by_text('Amora').count() and not p.get_by_text('Bento').count(),'série nova não traz elenco pronto'
                # Roteiro em texto vira série, elenco, visual e cenas
                p.get_by_label('Roteiro',exact=True).last.fill(SCRIPT)
                shot('roteiro')
                click('Transformar em cenas')
                p.get_by_text('Entendi: 2D · infantil · novos no elenco: Lia, Nico, Zuri').wait_for()
                p.locator('.director .scenes button').filter(has_text='Cena 4').wait_for()
                assert p.locator('.director .scenes button').count()==5
                # Personagem descrito e criado dentro do app
                p.locator('[data-step=elenco]').click()
                assert p.get_by_label('Nome da série').input_value()=='Noites da Lia'
                p.locator('.director details:not(.seriesPicker) summary').filter(has_text='Lia').click()
                p.get_by_label('Como é este personagem?').first.fill('Coelha branca de vestido amarelo')
                click('Criar personagem')
                p.get_by_text('Entendi: coelho').wait_for()
                assert frame.call_args.args[0]['elenco'][0]['roupa_cor']=='ffd034' and frame.call_args.args[0]['visual']=='2d'
                shot('elenco')
                p.locator('[data-step=cenas]').click()
                click('Ver esta cena')
                p.get_by_text('fala: Lia').wait_for()
                shot('cenas')
                p.get_by_role('combobox',name='Movimento').click()
                p.get_by_role('option',name='Pula').click()
                assert p.locator('.shot').count()==0,'prévia antiga deveria sumir'
                assert p.evaluate('document.documentElement.scrollWidth')<=390
                # Renomear leva junto as cenas
                p.locator('[data-step=elenco]').click()
                p.locator('.director details:not(.seriesPicker) summary').filter(has_text='Lia').click()
                name=p.get_by_label('Personagem',exact=True).first
                name.fill('Luna');name.blur()
                p.locator('[data-step=montar]').click()
                shot('gerar')
                # Gerar avisa no clique; se falhar, o aviso sai e o erro aparece
                p.route('**/api/diretor/gerar',lambda r:(p.wait_for_timeout(500),r.fulfill(status=500,json=dict(error='Fila cheia.'))))
                click('Gerar episódio')
                p.get_by_text('Enviando para a fila…').wait_for()
                p.get_by_text('Fila cheia.').wait_for()
                p.get_by_text('Enviando para a fila…').wait_for(state='detached')
                p.unroute('**/api/diretor/gerar')
                click('Gerar episódio')
                p.get_by_text('Começou! Acompanhe o progresso na biblioteca.').wait_for()
                if shots:p.screenshot(path=f'{shots}/aviso.png')
                p.get_by_role('button',name='Abrir projeto Demo').click(timeout=75000)
                p.locator('.clip video').wait_for(timeout=75000)
                job=next(json.loads(f.read_text(encoding='utf8')) for f in studio.jobs.glob('*/roteiro.json') if '"Demo"' in f.read_text(encoding='utf8'))
                assert [a['nome'] for a in job['elenco']]==['Luna','Nico','Zuri']
                assert [l['nome'] for l in job['lugares']]==['cozinha','floresta']
                assert job['visual']=='2d' and job['elenco'][1]['especie']=='robo'
                c=job['cenas']
                assert [x['who'] for x in c]==[0,1,-1,2] and [x['lugar'] for x in c]==[0,0,1,1]
                assert c[0]['moves']['0']=='pula' and c[0]['moods']['0']=='medo' and c[0]['camera']=='aproxima'
                p.reload()
                p.locator('.director').wait_for()
                saved=json.loads((base/'direcao/series.json').read_text(encoding='utf8'))['series']
                assert len(saved)==2 and saved[1]['actors'][0]['name']=='Luna'
                # JSON com a série inteira entra colado: ocupa a série em branco ou vira outra; JSON ruim explica e não muda nada
                p.locator('.seriesPicker summary').click()
                click('Importar JSON')
                p.context.grant_permissions(['clipboard-read','clipboard-write'])
                click('Copiar gabarito para IA')
                p.get_by_text('Copiado.').wait_for()
                assert p.evaluate('navigator.clipboard.readText()').replace('\r','')==gabarito.texto()
                shot('importar')
                whole=dict(gabarito.EXEMPLO,episodes=[dict(gabarito.EXEMPLO['episodes'][0],title=t) for t in ('Um','Dois')])
                def send(j):
                    p.get_by_label('Resposta JSON').fill(json.dumps(j))
                    p.locator('.director .step').get_by_role('button',name='Importar JSON',exact=True).click()
                send(dict(whole,episodes=[dict(title='x',scenes=[])]))
                p.get_by_text('Confira o JSON: episódio 1, campo "scenes" está vazio.').wait_for()
                send(whole)
                p.get_by_text('Série importada: 2 episódios e 2 no elenco').wait_for()
                assert p.locator('.director .scenes button').count()==4
                click('Salvar série')
                p.get_by_text('Salvo neste PC').wait_for()
                saved=json.loads((base/'direcao/series.json').read_text(encoding='utf8'))['series']
                assert [x['name'] for x in saved]==['A Lua de Lia','Noites da Lia'] and saved[0]['style']=='2D'
                assert [x['title'] for x in saved[0]['episodes']]==['Um','Dois']
                p.locator('[data-step=roteiro]').click()
                send(whole)
                p.locator('.seriesPicker').get_by_role('combobox',name='Série').filter(has_text='3 · A Lua de Lia').wait_for()
                p.locator('.seriesPicker').get_by_role('button',name='Excluir série',exact=True).click()
                p.get_by_role('alertdialog').get_by_role('button',name='Excluir série',exact=True).click()
                p.get_by_text('Noites da Lia / Demo').wait_for()
                p.reload()
                # Excluir: cancelar mantém; confirmar grava na hora; sem séries, volta a em branco
                read=lambda:json.loads((base/'direcao/series.json').read_text(encoding='utf8'))['series']
                def drop(what,ok=True):
                    if not p.locator('.seriesPicker[open]').count():p.locator('.seriesPicker summary').click()
                    p.locator('.seriesPicker').get_by_role('button',name=what,exact=True).click()
                    d=p.get_by_role('alertdialog');d.get_by_role('button',name=what if ok else 'Cancelar',exact=True).click();d.wait_for(state='hidden')
                    p.locator('.director:not([disabled])').wait_for()
                drop('Excluir série',False);assert len(read())==2
                drop('Excluir série');assert [x['actors'] and x['actors'][0]['name'] for x in read()]==['Luna']
                shot('excluir')
                drop('Excluir episódio');assert read()[0]['episodes']==[dict(title='',idea='',memory='',scenes=[])]
                drop('Excluir série');assert read()==[]
                p.get_by_label('Roteiro',exact=True).last.wait_for()
                assert studio.jobs.joinpath(old).exists() and len(list(studio.jobs.glob('*')))==3,'vídeos gerados ficam'
                assert not errors,errors
                browser.close()
            pool.submit(lambda:None).result()
            duration,audio=diretor.probe(studio.jobs/old/'saida/clips/episodio.mp4')
            assert audio and 1.9<duration<2.2
            print('OK')
        finally:
            server.close()
if __name__=='__main__':test()
