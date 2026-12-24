import {useId} from 'react'
export function ProjectIcon({creation,id}:{creation:boolean,id:string}){
 const key=useId()
 const colors=creation?['#ad66ff','#ff8b45']:['#13c1ee','#527bff','#19c58a']
 const color=colors[parseInt(id[0],16)%colors.length]||colors[0]
 return <svg width="44" height="50" viewBox="0 0 44 50" aria-hidden="true" style={{color}}>
 <defs>
 <linearGradient id={key} x2="0" y2="1">
 <stop stopColor="currentColor" stopOpacity=".38"/><stop offset="1" stopColor="currentColor"/>
 </linearGradient>
 <linearGradient id={key+'f'} x1="0" y1="1" x2="1" y2="0">
 <stop stopColor="currentColor"/><stop offset="1" stopColor="white" stopOpacity=".84"/>
 </linearGradient>
 </defs>
 <path d="M4 9Q4 3 10 3H25L40 18V41Q40 47 34 47H10Q4 47 4 41Z" fill={'url(#'+key+')'} stroke="currentColor"/>
 <path d="M25 3V12Q25 18 31 18H40" fill={'url(#'+key+'f)'}/>
 <path fill="#fff" d={creation?'M22 21Q23 30 32 31Q23 32 22 41Q21 32 12 31Q21 30 22 21':'M17 25Q17 23 19 24L30 30Q32 31 30 32L19 38Q17 39 17 37Z'}/>
 </svg>
}
