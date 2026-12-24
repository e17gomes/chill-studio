import {useQuery} from '@tanstack/react-query'
import {useState} from 'react'
import {Check,Download,LoaderCircle} from 'lucide-react'
import {api,error} from '../../lib/api'
import {toast} from 'sonner'
import {ask} from '../../components/Confirmation'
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
    <button className="secondary" disabled={!!busy} onClick={()=>void install(m)}>{busy===m.id?<LoaderCircle className="animate-spin"/>:<Download/>}{busy===m.id?'Instalando…':'Instalar · '+m.size+' MB'}</button>}
  </article>)}
  {data?.some(m=>!m.ready)&&<label className="panel block mt-6">Origem dos módulos
   <input className="w-full mt-2" placeholder="Pasta dos pacotes ou endereço HTTPS" value={source} onChange={e=>setSource(e.target.value)}/>
   <small>Em branco, usa a pasta Modulos ao lado do instalador original. Use pacotes da mesma versão.</small>
  </label>}
 </div>
}
