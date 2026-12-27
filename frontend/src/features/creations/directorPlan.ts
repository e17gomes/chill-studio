import { z } from 'zod'

export type Actor = { name: string; look: string; voice: string }
export type Scene = {
  action: string
  line: string
  seconds: number
  /** Vazio = automático: o palco lê da ação ou herda da cena anterior. */
  place?: string
  who?: string
  cast?: string[]
  camera?: string
  move?: string
  mood?: string
}
export type Episode = { title: string; idea: string; memory: string; script?: string; scenes: Scene[] }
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
const auto = { value: '', label: 'Automático' }
export const cameras = [
  auto,
  { value: 'aberto', label: 'Plano aberto' },
  { value: 'close', label: 'Close em quem fala' },
  { value: 'aproxima', label: 'Aproxima' },
  { value: 'afasta', label: 'Afasta e revela' },
  { value: 'lateral', label: 'Desliza de lado' },
  { value: 'orbita', label: 'Gira em volta' },
  { value: 'treme', label: 'Treme' },
]
export const moves = [
  auto,
  { value: 'parado', label: 'Parado' },
  { value: 'entra', label: 'Entra em cena' },
  { value: 'sai', label: 'Sai de cena' },
  { value: 'corre', label: 'Entra correndo' },
  { value: 'anda', label: 'Anda' },
  { value: 'pula', label: 'Pula' },
  { value: 'danca', label: 'Dança' },
  { value: 'comemora', label: 'Comemora' },
  { value: 'acena', label: 'Acena' },
  { value: 'aponta', label: 'Aponta' },
  { value: 'nega', label: 'Nega com a cabeça' },
  { value: 'treme', label: 'Treme' },
  { value: 'rodopia', label: 'Rodopia' },
  { value: 'cai', label: 'Cai' },
  { value: 'voa', label: 'Voa' },
]
export const moods = [
  auto,
  { value: 'neutro', label: 'Neutro' },
  { value: 'feliz', label: 'Feliz' },
  { value: 'triste', label: 'Triste' },
  { value: 'bravo', label: 'Bravo' },
  { value: 'medo', label: 'Com medo' },
  { value: 'surpreso', label: 'Surpreso' },
]
const choice = (options: { value: string }[]) =>
  z
    .enum(options.map((o) => o.value))
    .optional()
    .catch(undefined)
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
        seconds: z.union([z.literal(0), z.literal(4), z.literal(6), z.literal(8)]).default(0),
        place: z.string().max(500).optional(),
        who: z.string().max(40).optional(),
        cast: z.array(z.string()).max(4).optional().catch(undefined),
        camera: choice(cameras),
        move: choice(moves),
        mood: choice(moods),
      }),
    )
    .min(1)
    .max(100),
  actors: z
    .array(z.object({ name: z.string().trim().min(1).max(40), look: z.string().max(2000), voice: z.string().max(500).default('') }))
    .max(10)
    .optional(),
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
      s.actors.map((a) => a.name + ' — ' + a.look.slice(0, 500) + ' / voz ' + a.voice).join('. '),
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
    '\nEscreva de 6 a 10 cenas curtas: gancho imediato, conflito, virada e suspense. Mude de lugar quando a história pedir. ' +
    'Em line, só a fala curta em português brasileiro, sem prefixo, ou vazio para silêncio. Em who, o nome de quem fala ou N para narrador. ' +
    'Em cast, os nomes de quem aparece (até 4). Em place, descreva o lugar com objetos, cores, hora e clima, ou deixe vazio se for o mesmo da cena anterior. ' +
    'Em action, a ação visível em uma frase com o nome do personagem. ' +
    [
      ['camera', cameras],
      ['move', moves],
      ['mood', moods],
    ]
      .map(([key, list]) => key + ' é um de: ' + (list as typeof cameras).slice(1).map((o) => o.value).join(', '))
      .join('. ') +
    '. Se a história precisar de personagens novos, inclua em actors com name, look (espécie, cores, cabelo, roupa, acessórios) e voice. ' +
    'Memory resume o que aconteceu e o segredo pendente. Responda só JSON neste formato: ' +
    JSON.stringify({
      title: 'Título',
      memory: 'Resumo',
      actors: [],
      scenes: [
        { place: 'Cozinha azul à noite', who: 'Nome', cast: ['Nome'], action: 'Nome entra correndo', line: 'Fala', camera: 'close', move: 'corre', mood: 'medo' },
      ],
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
      seconds: 0,
    })),
  }
}

/** Roteiro em texto livre: "[lugar] ação", "Nome (emoção): fala" e "N: narração". */
export function readScript(text: string, actors: Actor[]) {
  const scenes: Scene[] = []
  const names = actors.map((a) => a.name)
  const added: Actor[] = []
  let place = ''
  let action = ''
  const push = (who: string, line: string, hint = '') => {
    scenes.push({ place, action: [action, hint && who + ' ' + hint + '.'].filter(Boolean).join(' '), who, line, seconds: 0 })
    place = action = ''
  }
  for (let row of text.split('\n').map((r) => r.trim())) {
    const where = row.match(/^\[([^\]]+)\]\s*(.*)$/)
    if (where) {
      if (place || action) push('', '')
      place = where[1].trim()
      row = where[2]
    }
    if (!row) continue
    const talk = row.match(/^([^:()[\].!?]{1,40}?)\s*(?:\(([^)]*)\))?\s*:\s*(.+)$/)
    if (!talk || /^(c[âa]mera|plano|a[çc][ãa]o|cena)\b/i.test(row)) {
      action = [action, row].filter(Boolean).join(' ')
      continue
    }
    const name = talk[1].trim()
    const letter = { a: names[0], b: names[1] }[name.toLowerCase()]
    const known = [...names, ...added.map((a) => a.name)].find((n) => n.toLowerCase() === name.toLowerCase())
    if (/^(n|narrador[a]?)$/i.test(name)) push('N', talk[3])
    else {
      if (!known && !letter) added.push({ name, look: '', voice: '' })
      push(known ?? letter ?? name, talk[3], talk[2])
    }
  }
  if (place || action) push('', '')
  return { scenes, added }
}
