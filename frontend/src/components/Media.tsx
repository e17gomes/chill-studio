import {convertFileSrc} from '@tauri-apps/api/core'
import {useQuery} from '@tanstack/react-query'
import {api} from '../lib/native'
// `version` muda quando o motor gera outro arquivo para a mesma rota.
export function MediaImage({src,version,...props}:React.ComponentProps<'img'> & {src:string;version?:string}){
 const {data,isError}=useQuery({queryKey:['media',src,version],queryFn:()=>api<string>(src)})
 if(isError)return <small>Imagem indisponível</small>
 return data?<img {...props} src={convertFileSrc(data)}/>:<small>Carregando imagem…</small>
}
export function Media({src,...props}:React.ComponentProps<'video'> & {src:string}){
 const [route,fragment]=src.split('#')
 const {data,isError}=useQuery({queryKey:['media',route],queryFn:()=>api<string>(route)})
 if(isError)return <small>Prévia indisponível</small>
 return <video {...props} src={data?convertFileSrc(data)+(fragment?'#'+fragment:''):undefined}/>
}
