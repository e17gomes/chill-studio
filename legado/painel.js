const names={chill:'Chill Entretenimento',animacoes:'Clube dos blocos',novelas:'Novela de frutas'}
const networks={tiktok:'TikTok',youtube:'YouTube Shorts'}
const tagsPorNicho={
 chill:['#mentalidade','#mindset','#viral'],
 animacoes:['#AnimacaoInfantil','#DesenhoAnimado','#HistoriasInfantis','#MundoDosBlocos'],
 novelas:['#NovelaDeFrutas','#FrutasFalantes','#NovelaIA','#MiniNovela']
}
function chillTags(text,rede){
 const subject=text.normalize('NFD').replace(/\p{M}/gu,'').toLowerCase().replace(/[_-]+/g,' ')
 const rules=[
  [/\btoguro\b/,/\bestoque\b/.test(subject)?'toguro cimed sabor mansaomaromba realoficial':/\b(empresario|cimed|sabor)\b/.test(subject)?'toguro realoficial sabor cimed humor':'toguro humor realoficial'],
  [/\bnobru\b/,'nobru free_fire humor'],
  [/\bfree fire\b/,'free_fire'],
  [/\bcimed\b/,'cimed sabor'],
  [/\bmansao ?maromba\b/,'mansaomaromba'],
  [/\braiam( ?santos)?\b/,'raiamsantos'],
  [/\bred ?cast\b/,'redcast'],
  [/\bmedicina\b/,'medicina mentalidade mindset'],
  [/\b(pablo ?)?marcal\b/,'pablomarçal negocios mentalidade financas'],
  [/\bprimo ?pobre\b/,'primopobre financas inteligenciafinanceira negocios'],
  [/\bflavio ?augusto\b/,'flavioaugusto mentalidade mindset rico'],
  [/\b(cursos?|conhecimento)\b/,'cursosonline conhecimento'],
  [/\b(ia|ai|inteligencia artificial)\b/,'ia ai conhecimento'],
  [/\brenda ?extra\b/,'rendaextra dinheiro educacaofinanceira mentalidade'],
  [/\b(dinheiro|renda ?extra|financas|investir|salario|pobre|rico|financeir[oa])\b/,'dinheiro financas educacaofinanceira mentalidade'],
  [/\b(negocios?|empreend\w*|empresari\w*|empresa)\b/,'negocios mentalidade'],
  [/\b(humor|piada|engracad\w*|risadas?)\b/,'humor'],
  [/\breal ?oficial\b/,'realoficial']
 ]
 const hits=rules.filter(([re])=>re.test(subject))
 const ranked=[...new Set(hits.flatMap(([,tags])=>tags.split(' ')).map(t=>'#'+t))]
 const tags=ranked.length?[...new Set([...ranked,'#viral'])]:tagsPorNicho.chill
 return rede==='youtube'?[...tags.slice(0,4),'#Shorts']:tags.slice(0,5)
}
function hashtags(sel,txt,j,title){
 const box=document.createElement('label'),auto=document.createElement('input')
 auto.type='checkbox'
 auto.checked=j.tagsAuto??!/#\p{L}/u.test(txt.value)
 box.append(auto,' Hashtags automáticas por nicho')
 txt.parentElement.after(box)
 let managed=j.tagsGeridas||[]
 function refreshTags(){
  const old=new Set(managed)
  let body=txt.value.replace(/(^|\s)(#[\p{L}\p{N}_]+)/gu,(all,space,tag)=>old.delete(tag)?'':all).trimEnd()
  const used=new Set((body.match(/#[\p{L}\p{N}_]+/gu)||[]).map(t=>t.toLowerCase()))
  const defaults=sel.value==='chill'?chillTags(title.value+' '+body,j.rede):[...tagsPorNicho[sel.value],j.rede==='youtube'?'#Shorts':'#ParaVoce']
  managed=auto.checked?defaults.filter(t=>!used.has(t.toLowerCase())):[]
  txt.value=[body,managed.join(' ')].filter(Boolean).join('\n\n')
 }
 auto.onchange=refreshTags
 sel.addEventListener('change',refreshTags)
 title.addEventListener('input',()=>{if(auto.checked&&sel.value==='chill')refreshTags()})
 txt.addEventListener('change',()=>{
  if(!auto.checked||sel.value!=='chill')return
  if(managed.some(t=>!txt.value.split(/\s+/).includes(t))){auto.checked=false;managed=[];return}
  refreshTags()
 })
 if(auto.checked&&(j.tagsAuto===undefined||(sel.value==='chill'&&managed.includes('#CortesBrasil'))))refreshTags()
 return ()=>({tagsAuto:auto.checked,tagsGeridas:managed.filter(t=>txt.value.split(/\s+/).includes(t))})
}
const tabs=[...document.querySelectorAll('nav button')]
let timeout
function toast(s){
 clearTimeout(timeout);$('note').textContent=s;$('note').hidden=false
 timeout=setTimeout(()=>$('note').hidden=true,6000)
}
async function api(path,data){
 const r=await fetch(path,data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{cache:'no-store'})
 let j=await r.json().catch(()=>({}))
 if(!r.ok)throw Error(j.error||'Confira os dados e tente novamente.')
 return j
}
async function tab(i){
 if(!$('contas').hidden&&mapDirty&&!confirm('Descartar as mudanças de contas que ainda não foram salvas?'))return
 mapDirty=false
 if(i!==3)$('key').value=''
 tabs.forEach((b,k)=>b.classList.toggle('on',k===i))
 for(const [id,visible] of Object.entries({workspace:i<2,creator:i===1,form:i===0,contas:i===3,schedule:i===2}))$(id).hidden=!visible
 $('heading').textContent=i?'Criar episódio':'Criar cortes'
 if(i<2)return
 try{const s=await api('/agenda');if(!tabs[i].classList.contains('on'))return;if(i===3)accounts(s);else agenda(s)}catch(e){toast(e.message)}
}
tabs.forEach((b,i)=>b.onclick=()=>tab(i))
$('sample').onclick=()=>{
 const kids=$('theme').value==='animacoes'
 $('title').value=kids?'A ponte quebrada':'O recibo secreto'
 $('script').value=kids?'Como vamos atravessar o rio?\nTemos três blocos e uma corda!\nVamos prender um bloco de cada vez.\nConseguimos! Agora é a sua vez.':'O dinheiro da feira sumiu!\nMoranga, você olhou o recibo?\nMas, Limão, essa assinatura é minha!\nEntão quem estava no caixa ontem?'
}
$('creator').onsubmit=async e=>{
 e.preventDefault();e.submitter.disabled=true
 try{await api('/episodio',{titulo:$('title').value,script:$('script').value,nicho:$('theme').value,dupla:'amigos'});toast('Episódio adicionado à biblioteca.');refresh()}
 catch(err){toast(err.message)}finally{e.submitter.disabled=false}
}
let mapDirty=false,savedMap={}
const accountIcons={
 chill:'<path d="M5 4h14v16H5zM5 9h14M10 4 7 9m9-5-3 5"/><path d="m10 12 5 2.5-5 2.5z" fill="currentColor"/>',
 animacoes:'<path d="m12 2 9 5v10l-9 5-9-5V7zM3 7l9 5 9-5m-9 5v10M7.5 4.5l9 5"/>',
 novelas:'<path d="M4 8h16v13H4zM12 8c-5 0-7-2-7-4 3-2 6 0 7 4Zm0 0c4 0 6-2 6-5-3 0-5 1-6 5Z"/><path d="m10 12 5 2.5-5 2.5Z" fill="currentColor"/>',
 tiktok:'<path fill="currentColor" stroke="none" d="M13 2h4c0 3 2 5 5 5v4q-3 0-5-1.6V16a7 7 0 1 1-8-7v4a3 3 0 1 0 4 3Z"/>',
 youtube:'<path fill="currentColor" stroke="none" fill-rule="evenodd" d="M5 4h14q4 0 4 4v8q0 4-4 4H5q-4 0-4-4V8q0-4 4-4Zm5 4v8l7-4Z"/>'
}
const icon=k=>'<svg aria-hidden="true" viewBox="0 0 24 24">'+accountIcons[k]+'</svg>'
for(const k of Object.keys(networks))document.querySelector('.cols .'+k).insertAdjacentHTML('afterbegin',icon(k))
function showKey(open){
 $('keybox').hidden=!open
 $('toggleKey').setAttribute('aria-expanded',String(open))
 $('toggleKey').textContent=open?'Cancelar':'Adicionar outra conta'
 if(!open)$('key').value=''
}
$('toggleKey').onclick=()=>{showKey($('keybox').hidden);if(!$('keybox').hidden)$('key').focus()}
$('key').onkeydown=e=>{if(e.key==='Enter')$('connect').click()}
async function syncChannels(useKey){
 const key=useKey?$('key').value.trim():''
 if(useKey&&!key){$('key').focus();return toast('Cole sua chave do Buffer para continuar.')}
 if(mapDirty&&!confirm('Atualizar os canais e descartar as alterações não salvas?'))return
 if(useKey&&!$('toggleKey').hidden&&!confirm('Adicionar esta conta do Buffer? As contas já conectadas continuam. Para trocar uma chave ou remover uma conta, use a tela Contas do Studio.'))return
 const previous=$('connection').textContent
 $('connection').textContent='Buscando canais no Buffer…'
 $('contas').inert=true
 try{
  await api('/conectar',{key})
  $('key').value=''
  mapDirty=false
  accounts(await api('/agenda'))
  toast('Lista de canais atualizada.')
 }catch(err){$('connection').textContent=previous;toast(err.message)}
 finally{$('contas').inert=false}
}
$('connect').onclick=()=>syncChannels(true)
$('syncChannels').onclick=()=>syncChannels(false)
const currentMap=()=>Object.fromEntries([...new FormData($('config'))].filter(([k,v])=>v))
function mapState(){
 const values=currentMap(),ids=Object.values(values)
 const shared=ids.length!==new Set(ids).size
 mapDirty=Object.keys({...values,...savedMap}).some(k=>values[k]!==savedMap[k])
 for(const select of $('maps').querySelectorAll('select'))select.parentElement.classList.toggle('linked',!!select.value)
 for(const row of $('maps').children){
  const count=[...row.querySelectorAll('select')].filter(x=>x.value).length
  row.querySelector('small').textContent=['Sem destino','1 rede selecionada','2 redes selecionadas'][count]
 }
 $('counts').textContent=ids.length+' de 6 destinos selecionados'
 $('mapStatus').textContent=shared?'Uma conta está selecionada em mais de um nicho.':mapDirty?'Alterações ainda não salvas.':'Os vídeos já agendados mantêm o destino original.'
 $('mapStatus').classList.toggle('warn',mapDirty||shared)
 $('saveMap').disabled=!mapDirty
 $('resetMap').hidden=!mapDirty
}
$('maps').onchange=mapState
$('resetMap').onclick=()=>{
 for(const sel of $('maps').querySelectorAll('select'))sel.value=savedMap[sel.name]||''
 mapState()
}
function accounts(s){
 savedMap={...s.map}
 $('bufferState').textContent=s.connected?'Configurado':'Sem chave'
 $('bufferState').classList.toggle('ok',s.connected)
 $('toggleKey').hidden=$('syncChannels').hidden=!s.connected
 showKey(!s.connected)
 const count=s.channels.length
 $('connection').textContent=!s.connected?'Conecte sua conta para escolher os canais.':count===0?'Nenhum canal do TikTok ou YouTube encontrado.':count===1?'1 canal disponível':count+' canais disponíveis'
 $('maps').replaceChildren()
 for(const [n,name] of Object.entries(names)){
  const row=document.createElement('div');row.className='matrix '+n
  row.innerHTML='<div class="identity"><div class="mark">'+icon(n)+'</div><div><h3></h3><small></small></div></div>'
  row.querySelector('h3').textContent=name;$('maps').append(row)
  for(const [net,label] of Object.entries(networks)){
   const l=document.createElement('label'),select=document.createElement('select')
   const choices=s.channels.filter(c=>c.service===net)
   l.innerHTML='<span class="net '+net+'">'+icon(net)+label+'</span>'
   select.name=n+'-'+net;select.setAttribute('aria-label',name+' · '+label)
   select.disabled=!choices.length
   select.add(new Option(choices.length?'Selecionar canal':'Sem canal disponível',''))
   for(const c of choices){
    const duplicate=choices.some(x=>x.name===c.name&&x.id!==c.id)
    select.add(new Option((net==='tiktok'&&!c.name.startsWith('@')?'@':'')+c.name+(duplicate?' · '+c.id.slice(-5):''),c.id))
   }
   select.value=s.map[select.name]||'';l.append(select);row.append(l)
  }
 }
 mapState()
}
$('config').onsubmit=async e=>{
 e.preventDefault()
 if(!mapDirty)return
 const values=currentMap()
 $('config').inert=true
 try{await api('/mapa',values);savedMap=values;mapState();toast('Contas salvas.')}
 catch(err){toast(err.message)}finally{$('config').inert=false}
}
function brasilia(hours=1,now=Date.now()){
 return new Date(now+(hours-3)*3600000).toISOString().slice(0,16)
}
function agenda(s){
 const container=$('posts');container.replaceChildren()
 $('batch').hidden=$('filters').hidden=!s.items.length
 const firstSlot=brasilia()
 $('start').value=firstSlot
 $('resetStart').onclick=()=>{$('start').value=brasilia()}
 $('network').value=$('progress').value=''
 const entries=[]
 const visible=()=>entries.filter(x=>!x.el.hidden&&!x.check.disabled)
 const selected=()=>visible().filter(x=>x.check.checked)
 const report=()=>{
  const rows=selected(),n=rows.length,all=visible().length
  $('summary').textContent=n+' de '+all+' selecionados'
  $('markAll').checked=all>0&&all===n
  $('markAll').disabled=!all
  $('markAll').indeterminate=n>0&&n<all
  $('spread').disabled=!n
  $('group').disabled=!n||rows.some(x=>!x.connected())
 }
 function filter(){
  for(const x of entries){
   x.el.hidden=!!(($('network').value&&$('network').value!==x.net)||($('progress').value&&$('progress').value!==x.el.dataset.status))
   if(x.el.hidden)x.check.checked=false
  }
  container.querySelector('.nothing')?.remove()
  if(entries.length&&entries.every(x=>x.el.hidden))container.insertAdjacentHTML('beforeend','<div class="empty nothing">Nenhuma publicação com esses filtros.</div>')
  report()
 }
 $('network').onchange=$('progress').onchange=filter
 $('markAll').onchange=()=>{for(const x of visible())x.check.checked=$('markAll').checked;report()}
 report()
 $('spread').onclick=async()=>{
  const rows=selected(),first=Date.parse($('start').value+'Z'),gap=+$('gap').value
  if(!rows.length||!Number.isFinite(first)||$('start').value<=brasilia(2/60)||!Number.isInteger(gap)||gap<1||gap>168)return toast('Escolha um início futuro e um intervalo entre 1 e 168 horas.')
  const slots=new Map()
  for(const x of rows){
   if(!slots.has(x.file))slots.set(x.file,slots.size)
   x.dt.value=new Date(first+slots.get(x.file)*gap*3600000).toISOString().slice(0,16)
   x.dt.oninput()
   if(!await x.send(false,true))return
  }
  toast('Horários salvos. Revise antes de agendar.')
 }
 $('group').onclick=async()=>{
  const rows=selected()
  if(!rows.length||rows.some(x=>!x.ready()))return toast('Confira as contas, títulos e horários futuros de todos os selecionados.')
  if(!confirm('Enviar agora ao Buffer para publicação automática?\n\n'+rows.map(x=>x.info()).join('\n')))return
  $('group').disabled=true
  document.querySelector('main').inert=true
  try{
   let done=0
   for(const x of rows){
    if(!await x.send(true,true))break
    done++
   }
   $('summary').textContent=done+' de '+rows.length+' agendamentos aceitos. Confira os itens restantes.'
  }finally{report();document.querySelector('main').inert=false}
 }
 if(!s.items.length){container.innerHTML='<div class="empty">Agenda vazia<p>Na biblioteca, use “Salvar na fila” para preparar um vídeo.</p></div>';return}
 for(const j of s.items.sort((a,b)=>(a.quando||'9').localeCompare(b.quando||'9'))){
  const el=document.createElement('article'),find=q=>el.querySelector(q)
  const locked=['Agendado','Enviando','Conferir'].includes(j.status)||j.aprovado
  el.dataset.status=j.status==='Agendado'?'sent':locked||j.status==='Falha'?'error':'draft'
  el.className=j.rede+' '+el.dataset.status
  el.innerHTML='<div class="cardtop"><b></b><em></em><p class="dest"></p></div><video controls playsinline preload="metadata"></video><div class="edit"><label>Título<input maxlength="100"></label><label>Descrição e hashtags<textarea rows="5" maxlength="2000"></textarea></label></div><div class="timing"><div class="row"><span class="when"></span><button class="quick">Daqui a 1 h</button></div><label>Data e hora · Brasília<input type="datetime-local"></label><label>Nicho<select></select></label><div class="opts"><label><input type="checkbox" class="ai"> Gerado com IA</label><label class="kids"><input type="checkbox"> Para crianças</label></div><div class="actions"><button class="save">Salvar rascunho</button><button class="primary">Agendar no Buffer</button></div><p class="hint"></p></div>'
  container.append(el)
  const sel=find('select'),title=find('input[maxlength]'),txt=find('textarea'),dt=find('[type=datetime-local]'),ai=find('.ai'),kids=find('.kids input'),submit=find('.primary'),save=find('.save')
  find('video').src='/previa/'+encodeURIComponent(j.id)+'#t=0.2'
  find('b').textContent=networks[j.rede];find('em').textContent=j.status||'Rascunho'
  for(const [k,v] of Object.entries(names))sel.add(new Option(v,k))
  sel.value=j.nicho;title.value=j.titulo;txt.value=j.texto;dt.value=j.quando.slice(0,16)||(!locked?firstSlot:'');ai.checked=j.ia;kids.checked=j.infantil
  dt.oninput=()=>{
   const val=dt.value,day=val.slice(0,10)
   const date=day===brasilia(0).slice(0,10)?'Hoje':day===brasilia(24).slice(0,10)?'Amanhã':day.split('-').reverse().join('/')
   find('.when').textContent=!val?'Escolha o horário':date+' às '+val.slice(11,16)
  }
  dt.oninput()
  find('.quick').onclick=()=>{dt.value=brasilia();dt.oninput()}
  find('.kids').hidden=j.rede!=='youtube'
  if(j.rede==='tiktok')title.parentElement.firstChild.textContent='Título · primeira linha da legenda'
  let channel
  function update(){
   channel=s.channels.find(c=>c.id===s.map[sel.value+'-'+j.rede]&&c.service===j.rede)
   find('.dest').textContent=j.destino||channel?.name||'Sem canal conectado'
   find('.hint').textContent=locked?'Confira a publicação no Buffer.':channel&&s.connected?'O envio requer confirmação.':'Para agendar, conecte esta rede na aba Contas.'
   if(sel.value==='animacoes')kids.checked=true
   kids.disabled=sel.value==='animacoes';submit.disabled=!channel||!s.connected
  }
  sel.onchange=()=>{update();report()};update()
  let tagState=()=>({})
  if(locked){
   el.querySelectorAll('input,textarea,select,button').forEach(x=>x.disabled=true)
   save.hidden=submit.hidden=true
   find('.dest').textContent+=' · '+(j.bufferId||'Confira o status no Buffer.')
  }else tagState=hashtags(sel,txt,j,title)
  const label=document.createElement('label'),check=document.createElement('input')
  check.type='checkbox';check.onchange=report;label.append(check,' Incluir no lote');el.prepend(label)
  entries.push({check,el,net:j.rede,connected:()=>!!channel&&s.connected,file:j.arquivo,dt,send,ready:()=>!submit.disabled&&title.value.trim()&&Date.parse(dt.value+'-03:00')>Date.now()+120000,info:()=>title.value+' · '+networks[j.rede]+' · '+channel.name+' · '+dt.value.replace('T',' ')})
  async function send(enviar,batch=false){
   if(!title.value.trim())return toast('Informe um título.')
   if(enviar&&(!dt.value||!channel))return toast('Confira o horário e o canal.')
   if(enviar&&!batch&&!confirm('Agendar “'+title.value+'” em '+networks[j.rede]+' · '+channel.name+' para '+dt.value.replace('T',' ')+' (Brasília)? O vídeo será enviado agora ao Buffer.'))return
   save.disabled=submit.disabled=true
   try{
    if(txt.value.length>2000)throw Error('Reduza a descrição e as hashtags a 2.000 caracteres.')
    await api('/post/'+encodeURIComponent(j.id),{...tagState(),nicho:sel.value,titulo:title.value,texto:txt.value,quando:dt.value,ia:ai.checked,infantil:kids.checked,enviar,canal:channel?.id})
    find('em').textContent=enviar?'Agendado':'Rascunho'
    toast(enviar?'Agendamento aceito pelo Buffer.':'Rascunho salvo neste PC.')
    el.dataset.status=enviar?'sent':'draft'
    if(enviar){el.classList.add('sent');el.querySelectorAll('input,textarea,select,button').forEach(x=>x.disabled=true);find('.hint').textContent='Alterações posteriores são feitas no Buffer.';filter()}
    return true
   }catch(e){toast(e.message);return false}
   finally{if(!check.disabled){save.disabled=false;update()}}
  }
  save.onclick=()=>send(false);submit.onclick=()=>send(true)
 }
 report()
}
