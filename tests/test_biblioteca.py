"""Biblioteca e Agenda na interface compilada, com IPC, eventos e relógio simulados."""
import sys
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

BRIDGE = '''window.calls=[];window.listeners={};window.mute=location.hash==='#mudo';let n=0;
window.__TAURI_EVENT_PLUGIN_INTERNALS__={unregisterListener:(_,id)=>{delete listeners[id]}};
window.emit=payload=>Object.values(listeners).forEach(h=>window['_'+h]({event:'projeto',payload}));
window.word=(i,inicio,original)=>({i,inicio,fim:inicio+.4,original,texto:original});
window.projects=[['a','Corte A'],['b','Corte B']].map(([id,nome])=>({id,nome,tipo:'corte',estado:'Processando',msg:'',bytes:0,clips:[]}));
window.review={itens:[1,2,3].map(id=>({id,start:id*40,end:id*40+30,score:9-id,reason:'pergunta',selected:id<3,framing:[],fala:'fala '+id,aviso:'',repetido:[],chave:'k'+id})),
 janela:[0,600],fonte:true,erro:'',entrevista:true,contexto:8};
window.trash=[];
window.contas=[{id:'a',nome:'Loja'},{id:'b',nome:'Clube'}];
const post=(id,rede)=>({id,rede,arquivo:'v.mp4',nicho:'chill',titulo:'Título '+rede,texto:'Texto '+rede+'\\n\\n#'+rede,quando:'2099-01-1'+(rede==='tiktok'?1:2)+'T18:00',ia:false,infantil:false,tagsAuto:false});
window.__TAURI_INTERNALS__={convertFileSrc:p=>p,transformCallback:cb=>{window['_'+ ++n]=cb;return n},invoke:async(cmd,args)=>{
 if(cmd==='plugin:event|listen'){if(mute)throw 'sem canal';listeners[n]=args.handler;return n}
 if(cmd!=='studio')return null
 const {route,body}=args.payload;calls.push({route,body});
 if(route==='/lista')return structuredClone(projects)
 if(route==='/api/legendas/a/corte.mp4'&&!body)return {estado:'',fonte:true,palavras:[word(0,.5,'Tiguro'),word(1,1.5,'falou')]}
 if(route.endsWith('/estado'))return {estado:''}
 if(route==='/api/revisao/b/salvar')return {...review,itens:review.itens.map((x,i)=>({...x,...body.itens[i]}))}
 if(route==='/api/revisao/b')return review
 if(route==='/conectar'){if(body.key&&!body.conta)contas.push({id:'c',nome:body.nome||'Nova'});return {ok:true,falhas:[]}}
 if(route.startsWith('/conta/')){contas=contas.filter(c=>!route.includes('/'+c.id+'/'));return {ok:true}}
 if(route==='/api/agenda')return {connected:true,contas:structuredClone(contas),items:[post('t','tiktok'),post('y','youtube')],map:{'chill-tiktok':'ct','chill-youtube':'cy'},
  channels:[{id:'ct',service:'tiktok',name:'Conta T',conta:'a'},{id:'cy',service:'youtube',name:'Conta Y',conta:'b'}].filter(x=>contas.some(c=>c.id===x.conta))}
 if(route.startsWith('/excluir/')){const id=route.split('/').at(-1);if(id===window.stuck)throw 'O projeto ainda está em processamento.'
  const p=projects.find(p=>p.id===id);projects=projects.filter(x=>x!==p);trash.push({id:'t-'+id,nome:p?.nome??id,tipo:p?'Projeto':'Rascunho',data:'2026-12-28T12:00:00Z',p});return {id:'t-'+id}}
 if(route==='/api/lixeira')return trash.map(({p,...x})=>x)
 if(/^.(restaurar|apagar)./.test(route)){const x=trash.find(x=>route.endsWith('/'+x.id));trash=trash.filter(y=>y!==x);if(route.startsWith('/restaurar/')&&x.p)projects.push(x.p);return {ok:true}}
 if(route==='/api/agenda/conferir')return {duplicados:window.repeated||[]}
 return route.startsWith('/midia/')||route.startsWith('/video/')?'about:blank':{}}}'''

def serve(route):
    path = urlsplit(route.request.url).path
    route.fulfill(path=Path('frontend/dist') / (path[1:] if path.startswith('/assets/') else 'index.html'))

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel='chrome', headless=True)

    def open_page(path='/'):
        page = browser.new_page(viewport={'width': 1280, 'height': 850})
        page.set_default_timeout(15000)
        page.errors = []
        page.on('pageerror', lambda e: page.errors.append(str(e)))
        page.clock.install()
        page.add_init_script(BRIDGE)
        page.route('**/*', serve)
        page.goto('http://tauri.localhost' + path)
        return page

    def count(page, route='/lista'):
        return page.evaluate('r=>calls.filter(c=>c.route===r).length', route)

    def last(page, route):
        return page.evaluate('r=>calls.filter(c=>c.route===r&&c.body).at(-1).body', route)

    # Issue 8: eventos por ID, perda de evento, fim e repouso.
    page = open_page()
    rows = page.locator('.folderRow')
    expect(rows).to_have_count(2)
    start = count(page)
    for i in range(1, 21):  # um minuto com eventos a cada 3 s
        page.evaluate("v=>emit({id:'a',estado:'Processando',msg:`PROGRESS render ${v}%`})", i)
        page.clock.run_for(3000)
    expect(rows.nth(0)).to_contain_text('20%')
    expect(rows.nth(1)).not_to_contain_text('%')
    with_events = count(page) - start
    assert with_events <= 2, with_events
    page.evaluate("projects[1].msg='PROGRESS render 70%'")  # evento perdido: a recuperação consulta
    page.clock.run_for(31000)
    expect(rows.nth(1)).to_contain_text('70%')
    page.evaluate("""Object.assign(projects[0],{estado:'Pronto',clips:['corte.mp4']});projects[1].estado='Aguardando revisão';
        emit({id:'a',estado:'Pronto',msg:''});emit({id:'b',estado:'Aguardando revisão',msg:''})""")
    expect(rows.nth(0)).to_contain_text('1 vídeo')
    expect(rows.nth(1)).to_contain_text('Aguardando revisão')
    rest = count(page)
    page.clock.run_for(600000)
    assert count(page) == rest, 'consulta em repouso'

    # Issue 1: clicar posiciona, editar, desfazer pelo teclado e salvar.
    page.get_by_role('button', name='Abrir projeto Corte A').click()
    page.get_by_role('button', name='Editar legendas').click()
    modal = page.get_by_role('alertdialog')
    words = modal.locator('.captionWords input')
    words.nth(1).click()
    assert modal.locator('video').evaluate('v=>v.currentTime') == 1.5
    words.nth(0).fill('Toguro')
    page.keyboard.press('Control+z')
    expect(words.nth(0)).to_have_value('Tiguro')
    words.nth(1).focus()
    words.nth(0).fill('Toguro')
    modal.get_by_role('button', name='Salvar', exact=True).click()
    page.get_by_text('Legendas salvas.').wait_for()
    assert last(page, '/api/legendas/a/corte.mp4') == {'texto': {'0': 'Toguro', '1': 'falou'}}
    modal.get_by_role('button', name='Fechar').click()
    expect(modal).to_have_count(0)

    # Issues 2 e 4: enquadramento por intervalo e só os aprovados.
    page.get_by_role('link', name='Meus vídeos').first.click()
    page.get_by_role('button', name='Abrir projeto Corte B').click()
    item = page.locator('.reviewItem').first
    item.get_by_role('combobox', name='Enquadramento do trecho').click()
    page.get_by_role('option', name='Dupla').click()
    item.get_by_role('button', name='Aplicar').click()
    expect(item).to_contain_text('0:40,0 → 1:10,0 · Dupla')
    page.get_by_role('switch', name='Renderizar trecho 2').click()
    page.get_by_role('button', name='Renderizar 1 corte').click()
    modal.get_by_role('button', name='Renderizar').click()
    page.get_by_text('Começou! Acompanhe em Meus vídeos.').wait_for()
    sent = last(page, '/api/revisao/b/aprovar')['itens']
    assert [x['id'] for x in sent if x['selected']] == [1] and sent[0]['framing'][0]['mode'] == 'dupla'

    # Um ouvinte só para o app inteiro, em qualquer tela.
    assert page.evaluate('Object.keys(listeners).length') == 1
    page.get_by_role('link', name='Publicar').click()
    page.locator('.agenda .grupo').wait_for()
    assert page.evaluate('Object.keys(listeners).length') == 1

    # Issue 6: copiar só o escolhido e conferir antes do envio.
    tik, you = page.locator('article.tiktok'), page.locator('article.youtube')
    before = you.locator('.scheduleTrigger').get_attribute('data-when')
    page.get_by_text('Copiar textos entre as redes').click()
    page.get_by_role('group', name='Copiar campos').get_by_label('Descrição').check()
    page.get_by_role('button', name='TikTok → YouTube').click()
    expect(you.locator('textarea')).to_have_value('Texto tiktok\n\n#youtube')
    expect(you.get_by_role('textbox', name='Título', exact=True)).to_have_value('Título youtube')
    assert you.locator('.scheduleTrigger').get_attribute('data-when') == before
    expect(you.locator('.destino')).to_contain_text('Conta Y')
    tik.get_by_role('button', name='Agendar no Buffer').click()
    expect(modal).to_contain_text('Conta T')
    modal.get_by_role('button', name='Cancelar').click()
    expect(modal).to_have_count(0)
    page.evaluate("window.repeated=['t']")
    tik.get_by_role('button', name='Agendar no Buffer').click()
    expect(modal).to_contain_text('Duplicado')
    expect(modal.get_by_role('button', name='Confirmar envio')).to_be_disabled()
    assert count(page, '/post/t') == 0
    assert not page.errors, page.errors

    # Várias contas do Buffer: adicionar, trocar a chave de uma e remover outra.
    modal.get_by_role('button', name='Cancelar').click()
    page.get_by_role('link', name='Ajustes').click()
    page.get_by_role('link', name='Contas').click()
    donos = page.get_by_role('list', name='Contas do Buffer').get_by_role('listitem')
    expect(donos).to_have_count(2)
    expect(donos.nth(0)).to_contain_text('1 canal')
    page.get_by_role('button', name='Adicionar outra conta').click()
    page.get_by_label('Nome da conta').fill('Novela')
    page.locator('#key').fill('chave-c')
    if len(sys.argv) > 1: page.screenshot(path=sys.argv[1] + '/contas.png')
    page.get_by_role('button', name='Buscar canais').click()
    expect(donos).to_have_count(3)
    assert last(page, '/conectar') == {'key': 'chave-c', 'nome': 'Novela', 'conta': ''}
    page.get_by_role('button', name='Trocar chave de Clube').click()
    page.locator('#key').fill('chave-b')
    page.get_by_role('button', name='Buscar canais').click()
    modal.get_by_role('button', name='Trocar chave').click()
    expect(page.locator('#key')).to_have_count(0)
    assert last(page, '/conectar') == {'key': 'chave-b', 'nome': '', 'conta': 'b'}
    page.get_by_role('button', name='Remover conta Loja').click()
    expect(modal).to_contain_text('1 destino fica sem canal')
    modal.get_by_role('button', name='Remover conta').click()
    expect(donos).to_have_count(2)
    assert count(page, '/conta/a/remover') == 1
    assert not page.errors, page.errors

    # Apagar em lote: só o marcado e visível sai; falha não para o resto; a lixeira também aceita vários.
    page = open_page()
    page.evaluate("projects=['a','b','c','d'].map(id=>({id,nome:'Corte '+id.toUpperCase(),tipo:'corte',estado:id==='d'?'Processando':'Pronto',msg:'',bytes:0,clips:[]}))")
    page.evaluate("emit({id:'zz',estado:'Pronto',msg:''})")
    page.clock.run_for(65000)
    rows = page.locator('.folderRow')
    expect(rows).to_have_count(4)
    expect(page.get_by_label('Selecionar Corte D')).to_have_count(0)  # em andamento não se apaga
    modal = page.get_by_role('alertdialog')
    page.get_by_label('Selecionar todos').check()
    expect(page.get_by_text('3 de 3 selecionados')).to_be_visible()
    if len(sys.argv) > 1: page.screenshot(path=sys.argv[1] + '/lote.png')
    page.get_by_label('Buscar projeto ou vídeo').fill('Corte A')
    page.get_by_role('button', name='Excluir selecionados').click()
    expect(modal).to_contain_text('1 projeto')
    modal.get_by_role('button', name='Cancelar').click()
    assert page.evaluate('trash.length') == 0
    page.get_by_role('button', name='Limpar busca').click()
    page.evaluate("window.stuck='b'")
    page.get_by_role('button', name='Excluir selecionados').click()
    expect(modal).to_contain_text('3 projetos')
    expect(modal).to_contain_text('Corte B')
    modal.get_by_role('button', name='Mover para a lixeira').click()
    page.get_by_text('2 de 3 concluídos').wait_for()
    expect(rows).to_have_count(2)
    page.get_by_role('link', name='Lixeira').click()
    page.get_by_label('Selecionar Corte A').check()
    page.get_by_role('button', name='Restaurar selecionados').click()
    expect(page.get_by_label('Selecionar Corte A')).to_have_count(0)
    page.get_by_label('Selecionar todos').check()
    if len(sys.argv) > 1: page.screenshot(path=sys.argv[1] + '/lixeira.png')
    page.get_by_role('button', name='Apagar selecionados').click()
    expect(modal).to_contain_text('não pode ser desfeita')
    modal.get_by_role('button', name='Apagar definitivamente').click()
    page.get_by_text('Lixeira vazia').wait_for()
    assert page.evaluate("calls.filter(c=>c.route.startsWith('/apagar/')).map(c=>[c.route,c.body.confirmar])") == [['/apagar/t-c', 't-c']]
    page.get_by_role('link', name='Publicar').click()
    # Um vídeo por vez aberto: fechar não desmonta o que está sendo editado.
    video = page.locator('.agenda .abrir')
    page.locator('article.tiktok textarea').fill('Meu texto')
    video.click()
    expect(page.locator('article.tiktok')).to_be_hidden()
    video.click()
    expect(page.locator('article.tiktok textarea')).to_have_value('Meu texto')
    page.get_by_label('Selecionar vídeo').check()
    expect(page.get_by_text('2 de 2 selecionados')).to_be_visible()
    page.get_by_role('button', name='Excluir selecionados').click()
    expect(modal).to_contain_text('2 rascunhos')
    modal.get_by_role('button', name='Mover para a lixeira').click()
    page.get_by_text('2 itens movidos para a lixeira.').wait_for()
    assert not page.errors, page.errors

    # Canal de eventos indisponível: consulta a cada 3 s, como era antes.
    page = open_page('/#mudo')
    expect(page.locator('.folderRow')).to_have_count(2)
    start = count(page)
    for _ in range(20):
        page.clock.run_for(3000)
        page.evaluate('0')
    polling = count(page) - start
    assert polling > 10, polling
    print(f'OK · chamadas a /lista em 1 min: {with_events} com eventos, {polling} por consulta')
    browser.close()
