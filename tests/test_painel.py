import tempfile, pathlib, time, threading, json
from unittest.mock import patch
from playwright.sync_api import sync_playwright
from waitress import create_server
from backend import ROOT, studio
from backend.biblioteca.catalog import Catalog
from backend.publicacao import agenda, publicar
from flask import Flask
from concurrent.futures import ThreadPoolExecutor

def run(base):
    base=pathlib.Path(base)
    (base/'fila').mkdir()
    (base/'projetos').mkdir()
    app=Flask(__name__)
    with ThreadPoolExecutor(1) as pool,patch.object(studio,'base',base),patch.object(studio,'store',Catalog(base)),patch.object(studio,'jobs',base/'projetos'):
        agenda.install(app,base,pool,studio.clip)
        for route,func,method in [('/lista',studio.listing,'GET'),('/fila/<i>/<name>',studio.queue,'POST'),('/video/<i>/<name>',studio.video,'GET')]:
            app.add_url_rule(route,view_func=func,methods=[method])
        app.add_url_rule('/agenda','legacy',app.view_functions['agenda'])
        app.add_url_rule('/',view_func=lambda:((ROOT/'legado/index.html').read_text(encoding='utf8')))
        app.add_url_rule('/painel.js','panel',lambda:((ROOT/'legado/painel.js').read_text(encoding='utf8'),200,{'Content-Type':'application/javascript'}))
        server=create_server(app,host='127.0.0.1',port=0)
        threading.Thread(target=server.run,daemon=True).start()
        try:
            with sync_playwright() as pw:
                b=pw.chromium.launch(channel='chrome',headless=True)
                p=b.new_page(viewport={'width':1280,'height':850})
                p.set_default_timeout(15000)
                errors=[]
                p.on('pageerror',lambda err: errors.append(str(err)))
                p.goto('http://127.0.0.1:'+str(server.effective_port))
                def click(label):p.get_by_text(label,exact=True).first.click()
                click('Criações');click('Carregar exemplo');p.locator('#creator .primary').click()
                p.locator('#list button').first.click(timeout=420000)
                p.wait_for_selector('#posts article')
                assert p.locator('#posts article').count()==2
                tik=p.locator('#posts article').filter(has_text='TikTok')
                desc=tik.locator('textarea')
                assert '#AnimacaoInfantil' in desc.input_value() # o Diálogo rápido nasce como infantil
                tik.locator('select').select_option('novelas')
                assert '#ParaVoce' in desc.input_value() and '#NovelaDeFrutas' in desc.input_value()
                assert '#Shorts' in p.locator('#posts article').filter(has_text='YouTube').locator('textarea').input_value()
                desc.fill('Minha descrição #Teste\n'+desc.input_value())
                tik.locator('select').select_option('chill')
                assert '#mentalidade' in desc.input_value() and '#NovelaIA' not in desc.input_value()
                title=tik.locator('input[maxlength]')
                original=title.input_value()
                title.fill('Toguro e Nobru')
                assert '#toguro' in desc.input_value() and '#free_fire' in desc.input_value()
                title.fill('Raiam Santos no Redcast sobre medicina')
                assert '#raiamsantos' in desc.input_value() and '#toguro' not in desc.input_value()
                title.fill(original)
                tik.locator('select').select_option('animacoes')
                assert '#AnimacaoInfantil' in desc.input_value()
                tik.locator('select').select_option('novelas')
                for box in p.locator('#posts article > label:first-child input').all():box.check()
                p.locator('#start').fill('2099-02-15T15:20')
                click('Distribuir horários')
                p.wait_for_function("document.querySelector('#note').textContent.includes('Horários salvos')")
                p.reload();click('Agenda');p.wait_for_selector('#posts article')
                assert p.locator('#posts input[type=datetime-local]').first.input_value()=='2099-02-15T15:20'
                assert p.locator('#posts .primary').first.is_disabled()
                assert desc.input_value().count('#NovelaIA')==1 and 'Minha descrição #Teste' in desc.input_value()
                click('Contas')
                with patch.object(publicar,'request',side_effect=[{'data':{'account':{'organizations':[{'id':'abc'}]}}},{'data':{'channels':[{'id':'test','service':'tiktok','name':'Teste'}]}},{'id':'teste1'},{'data':{'createPost':{'post':{'id':'test1'}}}}]) as mock:
                    p.locator('#key').fill('fake');click('Buscar canais')
                    p.locator('[name=novelas-tiktok]').select_option('test')
                    click('Salvar contas por nicho')
                    p.wait_for_function("document.querySelector('#note').textContent.includes('Contas salvas')")
                    click('Agenda')
                    p.on('dialog',lambda d:d.accept())
                    item=p.locator('#posts article').filter(has_text='TikTok')
                    item.locator('[type=datetime-local]').fill('2099-02-15T15:20')
                    item.locator('label:first-child input[type=checkbox]').first.check()
                    click('Agendar selecionados')
                    p.wait_for_selector('em:text("Agendado")')
                    assert mock.call_count==4
                    assert b'#NovelaIA' in mock.call_args.args[1]
                assert not errors, errors
                print('OK navegador, render, fila, salvar, conectar e agendar simulados')
                b.close()
        finally:
            server.close()
if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:run(tmp)

