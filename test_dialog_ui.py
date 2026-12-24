from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from urllib.parse import urlsplit
with sync_playwright() as pw:
 browser=pw.chromium.launch(channel='chrome',headless=True)
 page=browser.new_page()
 page.set_default_timeout(20000)
 page.on('pageerror',lambda e:print(e))
 page.add_init_script("""window.actions=[];window.__TAURI_INTERNALS__={invoke:async (_, {payload})=>{
 const r=payload.route;window.actions.push(r);
 if(r==='/api/lixeira')return [{nome:'Teste',tipo:'Corte',data:'2026-12-23',id:'fake'}];
 if(r==='/api/agenda')return {items:[],channels:[],map:{}};
 return []}}""")
 def serve(route):
    path=urlsplit(route.request.url).path
    file=Path('frontend/dist')/(path[1:] if path.startswith('/assets/') else 'index.html')
    route.fulfill(path=file)
 page.route('**/*',serve)
 page.goto('http://tauri.localhost/lixeira')
 button=page.get_by_text('Apagar de vez')
 modal=page.get_by_role('alertdialog')
 for method in ['escape','cancel','accept']:
    button.click()
    expect(modal).to_be_visible()
    if method=='escape':page.keyboard.press('Escape')
    elif method=='cancel':modal.get_by_text('Cancelar').click()
    else:modal.get_by_role('button',name='Apagar definitivamente').click()
    expect(modal).to_have_count(0)
    assert page.evaluate("actions.filter(r=>r==='/apagar/fake').length")==int(method=='accept')
 print('OK Escape, cancelar, confirmar')
 browser.close()

