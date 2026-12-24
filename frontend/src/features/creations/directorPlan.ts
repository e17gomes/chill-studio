import { z } from 'zod'

export type Actor = { name: string; look: string; voice: string }
export type Scene = {
  action: string
  line: string
  seconds: number
  clip?: string
  approved?: boolean
  audio?: boolean
  duration?: number
}
export type Episode = { title: string; idea: string; memory: string; scenes: Scene[] }
export type Series = {
  name: string
  kind: 'novelas' | 'animacoes'
  style: string
  actors: Actor[]
  episodes: Episode[]
}
export type Book = {
  version: number
  series: Series[]
  gemini: boolean
  opencode?: Record<string, string>
}
export function episode(): Episode {
  return { title: '', idea: '', memory: '', scenes: [] }
}
export const styles = [
  'Novela de frutas · 3D cinematográfico',
  'Blocos cartoon · aventura',
  'Avatares 3D · comédia',
]
export function series(kids = false): Series {
  return {
    name: kids ? 'Clube do Vale' : 'Segredos da Vila',
    kind: kids ? 'animacoes' : 'novelas',
    style: styles[kids ? 1 : 0],
    actors: kids
      ? [
          {
            name: 'Lia',
            look: 'Exploradora de tranças, jaqueta laranja e mochila lilás',
            voice: 'Ágil e curiosa',
          },
          {
            name: 'Nico',
            look: 'Inventor de óculos redondos e macacão turquesa',
            voice: 'Calmo e brincalhão',
          },
        ]
      : [
          {
            name: 'Amora',
            look: 'Cabeça de framboesa, pele rubi, cabelo verde ondulado, vestido vinho. Impulsiva, casada com Bento.',
            voice: 'Feminina, firme, emotiva',
          },
          {
            name: 'Bento',
            look: 'Cabeça de pera, pele verde, terno azul-marinho. Reservado, marido de Amora.',
            voice: 'Masculina, grave e contida',
          },
        ],
    episodes: [episode()],
  }
}
export const schema = z.object({
  title: z.string().trim().min(1).max(80),
  memory: z.string().max(600),
  scenes: z
    .array(
      z.object({
        action: z.string().trim().min(1).max(1000),
        line: z.string().max(300),
        seconds: z.union([z.literal(4), z.literal(6), z.literal(8)]),
      }),
    )
    .min(1)
    .max(16),
})
export function brief(s: Series, index: number) {
  const e = s.episodes[index]
  return [
    s.name,
    s.style,
    s.kind === 'novelas'
      ? 'Personagens adultos humanoides de corpo inteiro, cabeças de frutas, pele da cor da fruta, figurinos elaborados, luz de cinema.'
      : 'Animação infantil original, formas em blocos, expressões cartunescas e humor visual, sem violência.',
    'Elenco fixo. Preserve aparência, roupas e vozes. ' +
      s.actors.map((a) => a.name + ' — ' + a.look + ' / voz ' + a.voice).join('. '),
    'Episódios anteriores: ' +
      s.episodes
        .slice(0, index)
        .slice(-4)
        .map((p) => p.title + ' ' + (p.memory || p.idea))
        .join(' / '),
    'Episódio ' + (index + 1) + ': ' + e.idea,
  ].join('\n')
}
export function instruction(s: Series, i: number) {
  return (
    brief(s, i) +
    '\nEscreva 4 cenas consecutivas de 6 ou 8 segundos. Gancho imediato, conflito, virada e suspense. Em action, descreva cenário, ação visível, emoção, movimento de câmera e quem fala. Em line apenas a fala curta em português brasileiro, sem prefixo, ou vazio para silêncio. Memory resume o que aconteceu e o segredo pendente. Responda só JSON neste formato: ' +
    JSON.stringify({
      title: 'Título',
      memory: 'Resumo',
      scenes: [{ action: 'Descrição', line: 'Fala', seconds: 6 }],
    })
  )
}
export function outline(s: Series, i: number): Episode {
  const e = s.episodes[i],
    kids = s.kind === 'animacoes',
    a = s.actors[0].name,
    b = s.actors[1].name
  const prev = s.episodes[i - 1]?.memory
  const beats = kids
    ? [
        [
          a + ' abre o mapa no alto da colina. Câmera aproxima a pista. ' + a + ' pergunta',
          'Quem desenhou essa estrela no mapa?',
        ],
        [
          b + ' olha para a ponte que se desmonta. Plano aberto. ' + b + ' grita',
          'A ponte virou um quebra-cabeça!',
        ],
        [
          a + ' encaixa o bloco luminoso. A câmera segue a luz pelo rio. ' + a + ' diz',
          'A estrela é a peça que faltava!',
        ],
        [
          'A câmera revela uma porta secreta na montanha. ' + b + ' sussurra',
          'Tem alguém batendo do outro lado.',
        ],
      ]
    : [
        [
          a + ' encontra uma foto escondida numa gaveta. Close na expressão. ' + a + ' pergunta',
          'O que você escondeu de mim?',
        ],
        [
          b + ' evita o olhar na sala de jantar. Travelling lateral. ' + b + ' responde',
          'Eu prometi que nunca ia contar.',
        ],
        [
          a + ' vira a fotografia. Close na reação de choque. ' + a + ' diz',
          'Mas essa é a letra da minha mãe!',
        ],
        [
          'A campainha toca. ' +
            b +
            ' abre a porta e recua. Câmera por trás do ombro. ' +
            b +
            ' murmura',
          'Você devia estar longe daqui.',
        ],
      ]
  return {
    ...e,
    title: e.title || e.idea.slice(0, 60),
    memory: '',
    scenes: beats.map(([action, line], n) => ({
      action: (n === 0 ? e.idea + '. ' + (prev ? 'Retomar: ' + prev + '. ' : '') : '') + action,
      line,
      seconds: n === 3 ? 6 : 8,
    })),
  }
}
