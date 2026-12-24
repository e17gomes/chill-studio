import {convertFileSrc} from '@tauri-apps/api/core'
import {useQuery} from '@tanstack/react-query'
import {api} from '../lib/native'
export function Media({src,...props}:React.ComponentProps<'video'> & {src:string}){
 const [route,fragment]=src.split('#')
 const {data,isError}=useQuery({queryKey:['media',route],queryFn:()=>api<string>(route)})
 if(isError)return <small>Prévia indisponível</small>
 return <video {...props} src={data?convertFileSrc(data)+(fragment?'#'+fragment:''):undefined}/>
}
