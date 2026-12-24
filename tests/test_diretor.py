from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
import subprocess, threading, json
from unittest.mock import patch
from flask import Flask
from waitress import create_server
from playwright.sync_api import sync_playwright
from backend import studio
from backend.criacoes import diretor

def test():
    with TemporaryDirectory() as d, ThreadPoolExecutor(1) as pool, patch.object(studio,'jobs',Path(d)/'projetos'):
        base=Path(d)
        studio.jobs.mkdir()
        app=Flask('test')
        diretor.install(app,base,pool)
        for route,func in [('/criacoes',studio.home),('/assets/<path:name>',studio.asset),('/lista',studio.listing),('/video/<i>/<name>',studio.video)]:
            app.add_url_rule(route,view_func=func)
        for i in range(2):
            cmd=['ffmpeg','-v','error','-f','lavfi','-i',f'color=c={"red" if i else "blue"}:s=180x320:r=24']
            if i: cmd+=['-f','lavfi','-i','sine=frequency=440']
            subprocess.run(cmd+['-t','1','-pix_fmt','yuv420p',str(base/f'{i}.mp4')],check=True)
        server=create_server(app,host='127.0.0.1',port=0)
        threading.Thread(target=server.run,daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch(channel='chrome',headless=True)
                p=browser.new_page(viewport={'width':390,'height':820})
                p.set_default_timeout(25000)
                p.on('pageerror',lambda e:print(e))
                p.goto(f'http://127.0.0.1:{server.effective_port}/criacoes')
                def click(t):p.get_by_text(t,exact=True).first.click()
                click('3D local')
                click('Carregar exemplo')
                click('Diretor · por cenas')
                p.locator('.seriesPicker summary').click()
                click('+ Infantil')
                p.locator('[data-step=roteiro]').click()
                click('Importar')
                p.locator('.director textarea[placeholder]').first.fill('Uma ponte.')
                p.get_by_label('Resposta JSON').fill(json.dumps(dict(title='Demo',memory='Mapa',scenes=[dict(action='Zoom',line='Teste',seconds=4)]*2)))
                click('Importar roteiro')
                for i in range(2):
                    p.locator('.director button').filter(has_text=f'Cena {i+1}').first.click()
                    p.locator('.director input[type=file]').first.set_input_files(base/f'{i}.mp4')
                    p.get_by_text('Aprovar cena').first.click()
                assert p.evaluate('document.documentElement.scrollWidth')<=390
                p.locator('[data-step=montar]').click()
                click('Montar episódio')
                p.get_by_role('button',name='Abrir projeto Demo').click(timeout=75000)
                p.locator('.clip video').wait_for(timeout=75000)
                path=next(studio.jobs.glob('*/saida/clips/episodio.mp4'))
                duration,audio=diretor.probe(path)
                assert audio and 1.9<duration<2.2
                p.reload()
                p.locator('.director').wait_for()
                assert len(json.loads((base/'direcao/series.json').read_text(encoding='utf8'))['series'])==2
                browser.close()
                print('OK',duration,audio)
        finally:
            server.close()
if __name__=='__main__':test()

