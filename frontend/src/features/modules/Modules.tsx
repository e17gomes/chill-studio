import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Checkbox } from '../../components/ui/checkbox'
import {useQuery} from '@tanstack/react-query'
import {useState} from 'react'
import {Check,Download,LoaderCircle} from 'lucide-react'
import {api,error} from '../../lib/api'
import {toast} from 'sonner'
import {ask} from '../../components/Confirmation'
import {AlertDialog,AlertDialogAction,AlertDialogCancel,AlertDialogContent,AlertDialogDescription,AlertDialogFooter,AlertDialogHeader,AlertDialogTitle} from '../../components/ui/alert-dialog'
type Mod={id:string;name:string;detail:string;ready:boolean;size:number;source:string}
export default function Modules(){
 const {data,refetch,isError}=useQuery({queryKey:['modules'],queryFn:()=>api<Mod[]>('/modules')})
 const [busy,setBusy]=useState('')
 const [source,setSource]=useState('')
 async function install(m:Mod){
  if(!await ask(m.name+' ocupa '+m.size+' MB em disco. Os projetos e contas serão preservados.','Instalar módulo'))return
  setBusy(m.id)
  try{
   await api('/modules/install',{id:m.id,source:source.trim()})
   await refetch()
   toast.success(m.name+' disponível.')
  }catch(e){error(e)}finally{setBusy('')}
 }
 return <div style={{maxWidth:820,margin:'0 auto'}}>
  <h1>Módulos</h1>
  <p className="mb-6">Biblioteca, agenda e contas já estão incluídas. Instale só os recursos que você usa.</p>
  {isError&&<p role="alert">Não foi possível verificar os módulos.</p>}
  {data?.map(m=><article key={m.id} className="panel line mb-3 flex-wrap" style={{gap:16,padding:22}}>
   <div style={{flex:'1 1 260px'}}><h3>{m.name}</h3><p>{m.detail}</p><small>{m.source}</small></div>
   {m.ready?<span style={{display:'flex',gap:8,color:'#b4e982'}}><Check size={18}/>Disponível</span>:
    <Button variant="secondary" disabled={!!busy} onClick={()=>void install(m)}>{busy===m.id?<LoaderCircle className="animate-spin"/>:<Download/>}{busy===m.id?'Instalando…':'Instalar · '+m.size+' MB'}</Button>}
  </article>)}
  {data?.some(m=>!m.ready)&&<label className="panel block mt-6">Origem dos módulos
   <Input className="w-full mt-2" placeholder="Pasta dos pacotes ou endereço HTTPS" value={source} onChange={e=>setSource(e.target.value)}/>
   <small>Em branco, usa a pasta Modulos ao lado do instalador original. Use pacotes da mesma versão.</small>
  </label>}
  <Storage/>
 </div>
}

type Usage={total:number;recuperavel:number;ocupado:boolean;categorias:{nome:string;bytes:number}[];projetos:{id:string;nome:string;bytes:number;recuperavel:number;emUso:boolean}[];itens:{id:string;projeto:string;nome:string;bytes:number;arquivos:number}[]}
function size(n:number){
 const [value,unit]=n>=1e9?[n/1e9,'GB']:n>=1e6?[n/1e6,'MB']:[n/1e3,'KB']
 return value.toLocaleString('pt-BR',{maximumFractionDigits:1})+' '+unit
}
function Storage(){
 const {data,refetch,isError,isFetching}=useQuery({queryKey:['armazenamento'],queryFn:()=>api<Usage>('/api/armazenamento')})
 const [marked,setMarked]=useState<string[]>([])
 const [preview,setPreview]=useState(false)
 const [busy,setBusy]=useState(false)
 const [failed,setFailed]=useState<string[]>([])
 const chosen=data?.itens.filter(i=>marked.includes(i.id))??[]
 const estimate=chosen.reduce((n,i)=>n+i.bytes,0)
 async function clean(){
  setBusy(true)
  try{
   const r=await api<{removidos:number;liberado:number;falhas:string[]}>('/api/armazenamento/limpar',{ids:chosen.map(i=>i.id)})
   setFailed(r.falhas)
   setMarked([])
   toast.success(size(r.liberado)+' liberados em '+r.removidos+' arquivo(s).')
   await refetch()
  }catch(e){error(e)}finally{setBusy(false)}
 }
 return <section className="mt-6" aria-busy={busy||isFetching}>
  <h2>Armazenamento</h2>
  <p className="mb-6">A limpeza é sempre manual. Só caches e sobras que o app recria podem ser apagados; fontes, transcrições, capas, clipes, fila e lixeira ficam.</p>
  {isError&&<p role="alert">Não foi possível calcular o armazenamento.</p>}
  {!data&&!isError&&<p role="status">Calculando…</p>}
  {data&&<>
   <div className="panel mb-3" style={{padding:22}}>
    <h3>{size(data.total)} em uso · cerca de {size(data.recuperavel)} recuperáveis</h3>
    {data.categorias.map(c=><div key={c.nome} className="line"><span>{c.nome}</span><small>{size(c.bytes)}</small></div>)}
   </div>
   {!!data.projetos.length&&<div className="panel mb-3" style={{padding:22}}>
    <h3>Por projeto</h3>
    {data.projetos.map(p=><div key={p.id} className="line flex-wrap"><span style={{overflowWrap:'anywhere'}}>{p.nome}</span><small>{size(p.bytes)} · {p.emUso?'em uso':size(p.recuperavel)+' recuperáveis'}</small></div>)}
   </div>}
   <fieldset className="panel mb-3" style={{padding:22}} disabled={busy||data.ocupado}>
    <legend>O que limpar</legend>
    {!data.itens.length&&<p>Nada para limpar.</p>}
    {data.itens.map(i=><label key={i.id} className="flex! items-center gap-2.5 py-1.5">
     <Checkbox checked={marked.includes(i.id)} onChange={e=>setMarked(m=>e.target.checked?[...m,i.id]:m.filter(x=>x!==i.id))}/>
     <span style={{flex:1,overflowWrap:'anywhere'}}>{i.projeto} · {i.nome} ({i.arquivos} arquivo(s))</span><small>{size(i.bytes)}</small>
    </label>)}
    {data.ocupado&&<p role="status">Há uma tarefa em andamento. Aguarde para limpar.</p>}
    <div className="mt-3 flex flex-wrap gap-2"><Button type="button" variant="secondary" disabled={!chosen.length} onClick={()=>setPreview(true)}>Revisar limpeza · {size(estimate)}</Button>
    <Button type="button" variant="secondary" disabled={isFetching} onClick={()=>void refetch()}>Atualizar</Button></div>
   </fieldset>
  </>}
  {!!failed.length&&<div role="alert" className="panel" style={{padding:22,overflowWrap:'anywhere'}}>
   <p>Arquivos em uso ou bloqueados, mantidos no disco:</p>
   {failed.map(f=><div key={f}><small>{f}</small></div>)}
  </div>}
  <AlertDialog open={preview} onOpenChange={setPreview}>
   <AlertDialogContent>
    <AlertDialogHeader>
     <AlertDialogTitle>Apagar arquivos regeneráveis</AlertDialogTitle>
     <AlertDialogDescription>Cerca de {size(estimate)} serão liberados. A exclusão é definitiva, sem passar pela lixeira.</AlertDialogDescription>
    </AlertDialogHeader>
    <ul style={{overflowWrap:'anywhere'}}>{chosen.map(i=><li key={i.id}>{i.projeto} · {i.nome} · {size(i.bytes)}</li>)}</ul>
    <AlertDialogFooter>
     <AlertDialogCancel>Cancelar</AlertDialogCancel>
     <AlertDialogAction variant="destructive" onClick={()=>void clean()}>Apagar arquivos</AlertDialogAction>
    </AlertDialogFooter>
   </AlertDialogContent>
  </AlertDialog>
 </section>
}
