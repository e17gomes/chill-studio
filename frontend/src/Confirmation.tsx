import {useSyncExternalStore} from 'react'
import {AlertDialog, AlertDialogContent, AlertDialogHeader, AlertDialogTitle, AlertDialogDescription, AlertDialogFooter, AlertDialogCancel, AlertDialogAction} from './components/ui/alert-dialog'

type Question={message:string;action:string;text?:string;resolve:(ok:boolean)=>void;focus:HTMLElement|null}
const queue:Question[]=[]
const listeners=new Set<()=>void>()
function subscribe(fn:()=>void){listeners.add(fn);return ()=>{listeners.delete(fn)}}
function notify(){listeners.forEach(fn=>fn())}
export function ask(message:string,action:string,text?:string){
 return new Promise<boolean>(resolve=>{
 queue.push({message,action,text,resolve,focus:document.activeElement as HTMLElement|null})
 notify()
 })
}
export function Confirmation(){
 const item=useSyncExternalStore(subscribe,()=>queue[0])
 if(!item)return null
 function finish(ok:boolean){
  if(queue[0]!==item)return
  queue.shift()
  notify()
  item.resolve(ok)
 }
 const danger=/^(Excluir|Apagar|Retirar|Descartar|Substituir|Mover)/.test(item.action)
 return <AlertDialog open onOpenChange={open=>{if(!open)finish(false)}}>
  <AlertDialogContent style={{background:'#181b20',color:'#f2f4f7',borderColor:'#343940',borderRadius:18,maxHeight:'85vh',overflowY:'auto'}} onCloseAutoFocus={e=>{e.preventDefault();if(!queue.length)item.focus?.focus()}}>
   <AlertDialogHeader>
    <AlertDialogTitle>{item.text!==undefined?'Copiar texto':item.action}</AlertDialogTitle>
    <AlertDialogDescription style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere',color:'#b9bfc9',lineHeight:1.6}}>{item.message}</AlertDialogDescription>
   </AlertDialogHeader>
   {item.text!==undefined&&<textarea aria-label="Texto para copiar" readOnly rows={7} onFocus={e=>e.target.select()} value={item.text}/>}
   <AlertDialogFooter>
    <AlertDialogCancel className="secondary">{item.text!==undefined?'Fechar':'Cancelar'}</AlertDialogCancel>
    {item.text===undefined&&<AlertDialogAction className="primary" style={danger?{background:'#b93641',color:'white'}:undefined} onClick={()=>finish(true)}>{item.action}</AlertDialogAction>}
   </AlertDialogFooter>
  </AlertDialogContent>
 </AlertDialog>
}
