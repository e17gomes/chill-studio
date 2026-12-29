from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
import io, subprocess, sys, threading, json
from unittest.mock import patch
from flask import Flask
from waitress import create_server
from playwright.sync_api import sync_playwright
from backend import studio
from backend.biblioteca.catalog import Catalog
from backend.criacoes import diretor, gabarito, ia, narracao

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

def narration(client,base):
    """Narração pronta: entra em WAV ou MP3, toca na prévia, vai com o projeto e o erro da voz online é claro."""
    mp3=subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=frequency=300:duration=2','-f','mp3','-'],capture_output=True,check=True).stdout
    send=lambda data,name:client.post('/api/diretor/narracao',data={'file':(io.BytesIO(data),name)})
    assert send(mp3,'fala.ogg').status_code==400 and send(b'nada','fala.mp3').status_code==400
    clip=send(mp3,'fala.mp3').get_json()
    assert 1.8<clip['duration']<2.3 and client.get('/api/diretor/narracao/'+clip['clip']).data[:4]==b'RIFF'
    parts=client.post('/api/diretor/legenda',json=dict(clip=clip['clip'],line='Oi. Tudo bem?')).get_json()['trechos']
    assert [x['texto'] for x in parts]==['Oi.','Tudo bem?']
    with patch.object(narracao,'sintetizar',return_value=mp3):assert client.post('/api/diretor/antonio',json=dict(line='Oi')).status_code==200
    with patch.object(narracao,'sintetizar',side_effect=TimeoutError()):assert 'internet' in client.post('/api/diretor/antonio',json=dict(line='Oi')).get_json()['error']
    body=lambda audio:dict(titulo='Narrado',nicho='animacoes',actors=[dict(name='Mia',look='gata')],scenes=[dict(line='Oi',audio=audio)])
    for bad in ('x',dict(clip='../a.wav'),dict(clip=clip['clip'],antes=99)):assert client.post('/api/diretor/gerar',json=body(bad)).status_code==400,bad
    assert client.post('/api/diretor/gerar',json=body(dict(clip='0'*32+'.wav'))).status_code==400
    p=studio.jobs/client.post('/api/diretor/gerar',json=body(dict(clip=clip['clip'],antes=1,depois=0))).get_json()['id']
    assert (p/'narracao0.wav').is_file() and json.loads((p/'roteiro.json').read_text(encoding='utf8'))['cenas'][0]['audio']['arquivo']=='narracao0.wav'
    said=client.post('/api/diretor/avisos',json=dict(actors=[dict(name='Mia',look='gata')],scenes=[dict(action='Mia pilota um helicóptero.',line='Oi')])).get_json()
    assert any('helicóptero' in x for x in said['ignorado'])

def test():
    shots=sys.argv[1] if len(sys.argv)>1 else None
    jpg=subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=teal:s=432x768','-frames:v','1','-f','mjpeg','-'],capture_output=True,check=True).stdout
    with TemporaryDirectory() as d, ThreadPoolExecutor(1) as pool, patch.object(studio,'jobs',Path(d)/'projetos'), patch.object(studio,'store',Catalog(Path(d))), \
         patch.object(diretor.palco,'quadro',return_value=jpg) as frame, patch.object(diretor.palco,'render',fake_render):
        base=Path(d)
        studio.jobs.mkdir()
        app=Flask('test')
        diretor.install(app,base,pool)
        for route,func in [('/',studio.home),('/criacoes',studio.home),('/assets/<path:name>',studio.asset),('/lista',studio.listing),('/video/<i>/<name>',studio.video)]:
            app.add_url_rule(route,view_func=func)
        client=app.test_client()
        actor=dict(name='Mia',look='gata')
        for bad in (dict(actors=[]),dict(scenes=[]),dict(scenes=[{}]*101),dict(scenes=[dict(seconds=5)]),dict(scenes=[dict(line='x'*301)]),dict(titulo=''),dict(visual='4d'),dict(nicho='chill'),dict(scenes=[dict(line='...')]),dict(actors=[dict(name='x',look='y'*2001)])):
            assert client.post('/api/diretor/gerar',json=dict(dict(titulo='T',nicho='animacoes',actors=[actor],scenes=[{}]),**bad)).status_code==400,bad
        assert client.post('/api/diretor/previa',json=dict(actors=[actor],scenes=[{}],index=1)).status_code==400
        full=dict(titulo='Longo',nicho='animacoes',actors=[dict(actor,look='gata roxa '*200)]*20,scenes=[dict(line='Oi')]*100)
        with patch.object(pool,'submit'):assert client.post('/api/diretor/gerar',json=full).status_code==200
        with patch.object(pool,'submit'):narration(client,base)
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
                click('Nova série')
                assert not p.get_by_text('Amora').count() and not p.get_by_text('Bento').count(),'série nova não traz elenco pronto'
                # Roteiro em texto vira série, elenco, visual e cenas
                p.get_by_label('Roteiro',exact=True).last.fill(SCRIPT)
                shot('roteiro')
                click('Transformar em cenas')
                p.get_by_text('Entendi: 2D · infantil · personagens novos: Lia, Nico, Zuri').wait_for()
                p.get_by_text('Quem está na história').wait_for()
                p.locator('[data-step=cenas]').click()
                p.locator('.director .scenes button').filter(has_text='Cena 4').wait_for()
                assert p.locator('.director .scenes button').count()==5
                # O roteiro volta como foi escrito
                p.locator('[data-step=roteiro]').click();assert p.locator('.director .split textarea').first.input_value()==SCRIPT
                # Personagem descrito e criado dentro do app
                p.locator('[data-step=roteiro]').click()
                assert p.get_by_label('Nome da série').input_value()=='Noites da Lia'
                p.locator('[data-step=elenco]').click()
                p.locator('.director .scenes button').filter(has_text='Lia').click()
                p.get_by_label('Como é este personagem?').first.fill('Coelha branca de vestido amarelo')
                click('Ver como fica')
                p.get_by_text('Entendi: coelho').wait_for()
                assert frame.call_args.args[0]['elenco'][0]['roupa_cor']=='ffd034' and frame.call_args.args[0]['visual']=='2d'
                shot('elenco')
                p.locator('[data-step=cenas]').click()
                click('Ver esta cena')
                p.get_by_text('fala: Lia').wait_for()
                shot('cenas')
                # A voz Antônio só sai do PC depois do sim; mudar a fala descarta o áudio antigo
                p.get_by_text('Usar outra narração').click()
                p.route('**/api/diretor/antonio',lambda r:r.fulfill(json=dict(clip='a'*32+'.wav',duration=2)))
                p.route('**/api/diretor/narracao/*',lambda r:r.fulfill(json=''))
                p.route('**/api/diretor/legenda',lambda r:r.fulfill(json=dict(trechos=[dict(inicio=0,fim=2,texto='Tem alguém')])))
                click('Gerar com Antônio (online)')
                p.get_by_role('alertdialog').get_by_text('enviado à Microsoft').wait_for()
                p.get_by_role('alertdialog').get_by_role('button',name='Gerar com Antônio',exact=True).click()
                p.get_by_test_id('legenda').get_by_text('Tem alguém').wait_for()
                assert p.evaluate('document.documentElement.scrollWidth')<=390
                shot('narracao')
                line=p.get_by_label('Fala ou narração').first;said=line.input_value()
                line.fill(said+' Vem');p.get_by_test_id('legenda').wait_for(state='detached');line.fill(said)
                p.get_by_text('Câmera, emoção e quem aparece').click()
                p.get_by_role('combobox',name='Movimento').click()
                p.get_by_role('option',name='Pula').click()
                assert p.locator('.shot').count()==0,'prévia antiga deveria sumir'
                assert p.evaluate('document.documentElement.scrollWidth')<=390
                # Renomear leva junto as cenas
                p.locator('[data-step=elenco]').click()
                p.locator('.director .scenes button').filter(has_text='Lia').click()
                name=p.get_by_label('Nome',exact=True).first
                name.fill('Luna');name.blur()
                # Trocar de tela logo depois de escrever não perde nada, e ninguém clicou em salvar
                p.get_by_role('link',name='Meus vídeos').click()
                p.get_by_role('heading',name='Meus vídeos').wait_for()
                p.get_by_role('navigation').get_by_role('link',name='Episódio animado').click()
                p.get_by_role('combobox',name='Série',exact=True).filter(has_text='2 · Noites da Lia').wait_for()
                p.locator('.scenes button').filter(has_text='Cena 4').wait_for()
                p.get_by_text('Salvo neste PC').wait_for()
                assert json.loads((base/'direcao/series.json').read_text(encoding='utf8'))['series'][1]['actors'][0]['name']=='Luna'
                p.locator('[data-step=montar]').click()
                shot('gerar')
                # Com IA: pede a chave, mostra o gasto máximo e só gera depois do sim
                p.get_by_role('combobox',name='Imagem do vídeo').click()
                p.get_by_role('option',name='Todas as cenas com IA').click()
                assert p.get_by_role('button',name='Gerar episódio').is_disabled()
                with patch.object(ia,'chamar',return_value={}):
                    p.get_by_label('Chave de API da fal.ai').fill('chave-teste')
                    shot('ia-chave')
                    click('Salvar chave')
                    p.get_by_text('Chave da fal salva',exact=True).wait_for()
                p.get_by_text('Gasto máximo neste episódio').wait_for()
                assert p.evaluate('document.documentElement.scrollWidth')<=390
                shot('ia')
                sent=[]
                p.route('**/api/diretor/gerar',lambda r:(sent.append(r.request.post_data_json),r.fulfill(json=dict(id='x'))))
                click('Gerar episódio')
                p.get_by_role('alertdialog').get_by_role('button',name='Cancelar',exact=True).click()
                p.get_by_role('alertdialog').wait_for(state='hidden');assert not sent
                click('Gerar episódio')
                p.get_by_role('alertdialog').get_by_role('button',name='Gerar com IA',exact=True).click()
                p.get_by_text('Começou! Acompanhe em Meus vídeos.').wait_for()
                assert sent[0]['ia']['cenas']=='todas' and 0<sent[0]['ia']['limite']<3,sent[0]['ia']
                p.unroute('**/api/diretor/gerar')
                # Gerar leva para Meus vídeos; ao voltar, a escolha paga não fica ligada
                p.get_by_role('heading',name='Meus vídeos').wait_for()
                p.get_by_role('navigation').get_by_role('link',name='Episódio animado').click()
                p.get_by_role('combobox',name='Série',exact=True).filter(has_text='2 · Noites da Lia').wait_for()
                p.locator('[data-step=montar]').click()
                p.get_by_role('combobox',name='Imagem do vídeo').filter(has_text='Animação do Studio').wait_for()
                # Gerar avisa no clique; se falhar, o aviso sai e o erro aparece
                p.route('**/api/diretor/gerar',lambda r:(p.wait_for_timeout(500),r.fulfill(status=500,json=dict(error='Fila cheia.'))))
                click('Gerar episódio')
                p.get_by_text('Enviando para a fila…').wait_for()
                p.get_by_text('Fila cheia.').wait_for()
                p.get_by_text('Enviando para a fila…').wait_for(state='detached')
                p.unroute('**/api/diretor/gerar')
                click('Gerar episódio')
                p.get_by_text('Começou! Acompanhe em Meus vídeos.').last.wait_for()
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
                p.goto(f'http://127.0.0.1:{server.effective_port}/criacoes')
                p.locator('.director').wait_for()
                saved=json.loads((base/'direcao/series.json').read_text(encoding='utf8'))['series']
                assert len(saved)==2 and saved[1]['actors'][0]['name']=='Luna'
                # JSON com a série inteira entra colado: ocupa a série em branco ou vira outra; JSON ruim explica e não muda nada
                click('Importar JSON')
                p.context.grant_permissions(['clipboard-read','clipboard-write'])
                p.get_by_text('ou usar o ChatGPT').or_(p.get_by_text('Usar o ChatGPT')).click()
                click('Copiar gabarito para IA')
                p.get_by_text('Copiado.').wait_for()
                assert p.evaluate('navigator.clipboard.readText()').replace('\r','')==gabarito.texto()
                shot('importar')
                whole=dict(gabarito.EXEMPLO,episodes=[dict(gabarito.EXEMPLO['episodes'][0],title=t) for t in ('Um','Dois')])
                def send(j):
                    p.locator('.director .split textarea').first.fill(json.dumps(j))
                    p.locator('.director .split').get_by_role('button',name='Importar JSON',exact=True).click()
                # JSON colado não apaga o texto que estava no campo
                field=p.locator('.director .split textarea').first;before=field.input_value()
                field.fill('{"episodes":[');click('Descartar');assert field.input_value()==before
                send(dict(whole,episodes=[dict(title='x',scenes=[])]))
                p.get_by_text('Confira o JSON: episódio 1, campo "scenes" está vazio.').wait_for()
                send(whole)
                p.get_by_text('Série importada: 2 episódios e 2 personagens').wait_for()
                p.locator('[data-step=cenas]').click()
                assert p.locator('.director .scenes button').count()==4
                p.get_by_text('Salvo neste PC').wait_for()
                saved=json.loads((base/'direcao/series.json').read_text(encoding='utf8'))['series']
                assert [x['name'] for x in saved]==['A Lua de Lia','Noites da Lia'] and saved[0]['style']=='2D'
                assert [x['title'] for x in saved[0]['episodes']]==['Um','Dois']
                p.locator('[data-step=roteiro]').click()
                send(whole)
                p.locator('.seriesPicker').get_by_role('combobox',name='Série',exact=True).filter(has_text='3 · A Lua de Lia').wait_for()
                p.locator('.seriesPicker').get_by_role('button',name='Excluir série',exact=True).click()
                p.get_by_role('alertdialog').get_by_role('button',name='Excluir série',exact=True).click()
                p.locator('.seriesPicker').get_by_role('combobox',name='Série',exact=True).filter(has_text='2 · Noites da Lia').wait_for()
                p.reload()
                # Só a ideia: a IA escreve, e o campo passa a mostrar o que ela criou
                asked=[]
                p.route('**/api/diretor',lambda r:r.fulfill(json=dict(client.get('/api/diretor').get_json(),opencode={'m':'Modelo'})) if r.request.method=='GET' else r.continue_())
                p.route('**/api/diretor/ia',lambda r:(asked.append(r.request.post_data_json),r.fulfill(json=dict(result=json.dumps(dict(gabarito.EXEMPLO['episodes'][0],title='Da IA'))))))
                p.reload();click('Novo episódio')
                field=p.locator('.director .split textarea').first;field.fill('A lua sumiu e ninguém viu.')
                shot('ideia')
                field.fill('{"episodes":[');click('Descartar');assert field.input_value()=='A lua sumiu e ninguém viu.'
                click('Escrever com IA');p.get_by_text('Quem está na história').wait_for()
                assert 'A lua sumiu e ninguém viu.' in asked[0]['prompt'] and asked[0]['model']=='m'
                p.locator('[data-step=roteiro]').click();assert field.input_value().startswith('Título: Da IA')
                p.get_by_text('Salvo neste PC').wait_for()
                got=json.loads((base/'direcao/series.json').read_text(encoding='utf8'))['series'][0]['episodes']
                assert got[-1]['idea']=='A lua sumiu e ninguém viu.' and 'script' not in got[-1]
                p.locator('.seriesPicker').get_by_role('button',name='Excluir episódio',exact=True).click()
                p.get_by_role('alertdialog').get_by_role('button',name='Excluir episódio',exact=True).click()
                p.get_by_role('alertdialog').wait_for(state='hidden');p.locator('.director:not([disabled])').wait_for()
                p.unroute('**/api/diretor');p.unroute('**/api/diretor/ia');p.reload()
                # Excluir: cancelar mantém; confirmar grava na hora; sem séries, volta a em branco
                read=lambda:json.loads((base/'direcao/series.json').read_text(encoding='utf8'))['series']
                def drop(what,ok=True):
                    p.locator('.seriesPicker').get_by_role('button',name=what,exact=True).click()
                    d=p.get_by_role('alertdialog');d.get_by_role('button',name=what if ok else 'Cancelar',exact=True).click();d.wait_for(state='hidden')
                    p.locator('.director:not([disabled])').wait_for()
                drop('Excluir série',False);assert len(read())==2
                drop('Excluir série');assert [x['actors'] and x['actors'][0]['name'] for x in read()]==['Luna']
                shot('excluir')
                drop('Excluir episódio');assert read()[0]['episodes']==[dict(title='',idea='',memory='',scenes=[])]
                drop('Excluir série');assert read()==[]
                p.get_by_label('Roteiro',exact=True).last.wait_for()
                assert studio.jobs.joinpath(old).exists() and len(list(studio.jobs.glob('*')))==4,'vídeos gerados ficam'
                assert not errors,errors
                browser.close()
            pool.submit(lambda:None).result()
            duration,audio=diretor.probe(studio.jobs/old/'saida/clips/episodio.mp4')
            assert audio and 1.9<duration<2.2
            print('OK')
        finally:
            server.close()
if __name__=='__main__':test()
