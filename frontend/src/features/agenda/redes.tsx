import { Music2, Play } from 'lucide-react'

/** Redes do Buffer que aceitam vídeo pela API. Mesmos limites de `redes` em publicar.py. */
export const REDES = {
  tiktok: { nome: 'TikTok', curto: 'TikTok', limite: 2200, sigla: '', cor: '' },
  youtube: { nome: 'YouTube Shorts', curto: 'YouTube', limite: 5000, sigla: '', cor: '' },
  instagram: { nome: 'Instagram Reels', curto: 'Instagram', limite: 2200, sigla: 'Ig', cor: '#c13584' },
  facebook: { nome: 'Facebook Reels', curto: 'Facebook', limite: 5000, sigla: 'f', cor: '#1463c9' },
  threads: { nome: 'Threads', curto: 'Threads', limite: 500, sigla: '@', cor: '#08090a' },
  twitter: { nome: 'X (Twitter)', curto: 'X', limite: 280, sigla: 'X', cor: '#08090a' },
  linkedin: { nome: 'LinkedIn', curto: 'LinkedIn', limite: 3000, sigla: 'in', cor: '#0a66c2' },
  pinterest: { nome: 'Pinterest', curto: 'Pinterest', limite: 500, sigla: 'P', cor: '#c8001a' },
  bluesky: { nome: 'Bluesky', curto: 'Bluesky', limite: 300, sigla: 'B', cor: '#0a6bd6' },
  mastodon: { nome: 'Mastodon', curto: 'Mastodon', limite: 500, sigla: 'M', cor: '#5b4be0' },
  substack: { nome: 'Substack', curto: 'Substack', limite: 10000, sigla: 'S', cor: '#b8480a' },
}
export type Rede = keyof typeof REDES
export const TODAS = Object.keys(REDES) as Rede[]

export const temTitulo = (rede: Rede) => rede === 'youtube' || rede === 'pinterest'
export const marcaIA = (rede: Rede) => ['tiktok', 'youtube', 'instagram', 'twitter'].includes(rede)

/** Texto que chega à rede: sem campo de título, ele vira a primeira linha. */
export function legenda(titulo: string, texto: string, rede: Rede) {
  return temTitulo(rede) || texto.trimStart().startsWith(titulo) ? texto : (titulo + '\n\n' + texto).trim()
}

export function RedeIcone({ rede }: { rede: Rede }) {
  if (rede === 'tiktok') return <Music2 size={15} aria-hidden="true" />
  if (rede === 'youtube') return <Play size={14} aria-hidden="true" />
  return (
    <span
      aria-hidden="true"
      style={{
        display: 'grid', placeItems: 'center', width: 28, height: 28, flex: 'none', borderRadius: 8,
        background: REDES[rede].cor, color: '#fff', fontSize: 13, fontWeight: 700, fontStyle: 'normal',
      }}
    >
      {REDES[rede].sigla}
    </span>
  )
}
