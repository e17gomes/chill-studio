import { invoke } from '@tauri-apps/api/core'
async function command<T>(...args:Parameters<typeof invoke>):Promise<T>{
 try {return await invoke<T>(...args)}
 catch(e){throw new Error(String(e))}
}
export function native<T>(payload:object):Promise<T>{
 return command<T>('studio',{payload})
}
export async function api<T=unknown>(route:string,body?:unknown):Promise<T>{
 if(!(body instanceof FormData)) return native({route,body})
 const file=body.get('file')
 const form=Object.fromEntries([...body.entries()].filter(([k])=>k!=='file'))
 if(!(file instanceof File))return native({route,form})
 const destino=route==='/criar'?'cortes':route==='/api/diretor/narracao'?'narracao':'diretor'
 const token=await command<string>('iniciar',{destino,tamanho:file.size,nome:file.name})
 try {
   const step=1024*1024
   for(let offset=0;offset<file.size;offset+=step){
     const bytes=new Uint8Array(await file.slice(offset,offset+step).arrayBuffer())
     await command('bloco',bytes,{headers:{'x-id':token,'x-offset':String(offset)}})
   }
   return await native<T>({route,form,token})
 }finally{await command('cancelar',{id:token})}
}
