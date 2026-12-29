import tempfile, pathlib, threading, os
from unittest.mock import patch
from playwright.sync_api import sync_playwright
from waitress import create_server
from backend import studio
from backend.biblioteca import lixeira
from backend.biblioteca.catalog import Catalog
from backend.publicacao import agenda, publicar
from flask import Flask
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tests.test_diretor import BRIDGE

def run(base):
    (base/'fila').mkdir()
    (base/'projetos').mkdir()
    app=Flask(__name__)
    with ThreadPoolExecutor(1) as pool,patch.object(studio,'base',base),patch.object(studio,'store',Catalog(base)),patch.object(studio,'jobs',base/'projetos'),patch.dict(os.environ,{'BUFFER_API_KEY':''}):
        agenda.install(app,base,pool,studio.clip)
        lixeira.install(app,base,agenda.lock)
        for route,func,method in [('/lista',studio.listing,'GET'),('/fila/<i>/<name>',studio.queue,'POST'),('/video/<i>/<name>',studio.video,'GET'),('/',studio.home,'GET'),('/cortes',studio.home,'GET'),('/agenda',studio.home,'GET'),('/lixeira',studio.home,'GET'),('/criacoes',studio.home,'GET'),('/contas',studio.home,'GET'),('/assets/<path:name>',studio.asset,'GET')]:
            app.add_url_rule(route,view_func=func,methods=[method])
        server=create_server(app,host='127.0.0.1',port=0)
        threading.Thread(target=server.run,daemon=True).start()
        try:
            with sync_playwright() as pw:
                b=pw.chromium.launch(channel='chrome',headless=True)
                p=b.new_page(viewport={'width':1280,'height':850})
                p.set_default_timeout(7000)
                errors=[]
                p.on('pageerror',lambda err: errors.append(str(err)))
                p.add_init_script(BRIDGE)
                p.goto('http://127.0.0.1:'+str(server.effective_port))
                def click(label):p.get_by_text(label,exact=True).first.click()
                def confirm(label):p.get_by_role('alertdialog').get_by_role('button',name=label).click()
                try:
                    click('Episódio animado');click('Diálogo rápido');click('Carregar exemplo');click('Gerar episódio')
                    p.locator('.folderOpen').first.click(timeout=45000)
                    p.get_by_text('Preparar publicação').first.click(timeout=420000)
                    p.wait_for_selector('.agenda article')
                    assert p.locator('.agenda article').count()==2
                    tik=p.locator('.agenda article').filter(has_text='TikTok')
                    desc=tik.locator('textarea')
                    assert '#ParaVoce' in desc.input_value() and '#AnimacaoInfantil' in desc.input_value()
                    desc.fill('Minha descrição #Teste\n'+desc.input_value())
                    tik.locator('summary').click()
                    tik.get_by_role('combobox').click()
                    p.get_by_role('option',name='Chill Entretenimento').click()
                    assert '#mentalidade' in desc.input_value()
                    tik.get_by_role('combobox').click()
                    p.get_by_role('option',name='Novela de frutas').click()
                    click('Selecionar todos')
                    start=p.locator('.lote .scheduleTrigger')
                    start.click()
                    p.get_by_role('tab',name='Sugestões').click()
                    p.locator('.slots button').last.click()
                    target=start.get_attribute('data-when')
                    click('Distribuir horários')
                    p.get_by_text('Horários salvos.',exact=False).first.wait_for()
                    p.reload();p.wait_for_selector('.agenda article')
                    assert tik.locator('.scheduleTrigger').get_attribute('data-when')==target
                    assert '#Teste' in desc.input_value()
                    p.locator('article.youtube [title="Excluir rascunho"]').click()
                    confirm('Mover para a lixeira')
                    p.locator('article.youtube').wait_for(state='detached')
                    assert next((base/'fila').glob('*.mp4')).is_file()
                    click('Lixeira');click('Restaurar')
                    p.get_by_text('Lixeira vazia').wait_for()
                    click('Ajustes');click('Contas')
                    with patch.object(publicar,'request',side_effect=[{'data':{'account':{'organizations':[{'id':'abc'}]}}},{'data':{'channels':[{'id':'test','service':'tiktok','name':'Teste'}]}},{'id':'teste1'},{'data':{'createPost':{'post':{'id':'test1'}}}}]) as mock:
                        p.locator('#key').fill('fake');click('Buscar canais')
                        p.locator('[data-field=novelas-tiktok]').click()
                        p.get_by_role('option',name='Teste').click()
                        click('Salvar contas por nicho')
                        p.get_by_text('Contas salvas.').first.wait_for()
                        click('Publicar')
                        tik.get_by_text('Selecionar').click()
                        click('Agendar selecionados')
                        click('Confirmar envio')
                        tik.get_by_text('Agendado',exact=True).wait_for()
                        assert mock.call_count==4
                        assert b'#NovelaIA' in mock.call_args.args[1]
                    click('Meus vídeos')
                    p.locator('.folderOpen').first.click()
                    p.locator('[title="Excluir vídeo"]').click()
                    confirm('Mover para a lixeira')
                    p.locator('.clip').wait_for(state='detached')
                    click('Lixeira');click('Restaurar')
                    p.get_by_text('Lixeira vazia').wait_for()
                    click('Meus vídeos')
                    p.locator('.folderOpen').first.click()
                    p.locator('.clip').wait_for()
                    p.locator('[title="Excluir projeto"]').click()
                    confirm('Mover para a lixeira')
                    p.locator('.project').wait_for(state='detached')
                    click('Lixeira');click('Apagar de vez')
                    confirm('Apagar definitivamente')
                    p.get_by_text('Lixeira vazia').wait_for()
                    assert not errors, errors
                    print('OK React: render, tags, lote, contas, Buffer simulado, exclusão e recuperação')
                except Exception:
                    print(errors,p.locator('body').inner_text()[-950:])
                    raise
                finally:b.close()
        finally: server.close()

if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:run(Path(tmp).resolve())

