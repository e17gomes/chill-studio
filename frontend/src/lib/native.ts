import { invoke } from '@tauri-apps/api/core'
export async function native<T>(payload:object):Promise<T>{
 try {return await invoke<T>('studio',{payload})}
 catch(e){throw new Error(String(e))}
}
export async function api<T=unknown>(route:string,body?:unknown):Promise<T>{
 if(!(body instanceof FormData)) return native({route,body})
 const file=body.get('file')
 const form=Object.fromEntries([...body.entries()].filter(([k])=>k!=='file'))
 if(!(file instanceof File))return native({route,form})
 const token=crypto.randomUUID()
 try {
   const step=1024*1024
   for(let i=0;i<file.size;i+=step){
     const chunk=await new Promise<string>((resolve,reject)=>{
       const reader=new FileReader()
       reader.onerror=()=>reject(reader.error)
       reader.onload=()=>resolve(String(reader.result).split(',')[1])
       reader.readAsDataURL(file.slice(i,i+step))
     })
     await native({route:'chunk',token,chunk})
   }
   return await native({route,form,token,filename:file.name})
 }finally{await native({route:'cancel',token})}
}
