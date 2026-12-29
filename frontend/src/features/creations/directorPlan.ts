import { z } from 'zod'

export type Actor = { name: string; look: string; voice: string }
/** Narração pronta no lugar da voz do Studio. `antes` e `depois` são pausas, em segundos. */
export type Narration = { clip: string; nome: string; duration: number; antes: number; depois: number }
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
  audio?: Narration | null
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
  { value: 'close', label: 'Close em quem fala e age' },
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
  { value: 'anda', label: 'Atravessa a cena' },
  { value: 'segura', label: 'Segura um objeto' },
  { value: 'entrega', label: 'Entrega um objeto' },
  { value: 'encaixa', label: 'Encaixa um objeto' },
  { value: 'martela', label: 'Martela' },
  { value: 'morde', label: 'Morde' },
  { value: 'cheira', label: 'Cheira' },
  { value: 'agacha', label: 'Agacha' },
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
/** A série nasce vazia: nome, elenco, visual e público vêm do roteiro. */
export function series(): Series {
  return { name: '', kind: 'animacoes', style: '', actors: [], episodes: [episode()] }
}
export const looks = [
  { value: '2d', label: 'Desenho 2D', tag: '2D' },
  { value: 'roblox', label: 'Estilo Roblox', tag: 'Roblox' },
  { value: 'minecraft', label: 'Estilo Minecraft', tag: 'Minecraft' },
  { value: '3d', label: '3D', tag: '3D' },
]
const LOOK = /[23]d|roblox|minecraft/i
export const tag = (look: string) => looks.find((l) => l.value === look)?.tag ?? ''
export const visual = (s: Series) => s.style.match(LOOK)?.[0].toLowerCase() ?? '3d'
/** Troca só o visual e guarda o resto do estilo escrito. */
export const restyle = (style: string, to: string) =>
  LOOK.test(style) ? style.replace(LOOK, tag(to)) : (style + ' ' + tag(to)).trim()
/** Visual e público que o texto pede; undefined quando ele não diz nada. */
export function guess(text: string): { visual?: string; kind?: Series['kind'] } {
  const refused = /(?<!\p{L})(?:não|nao|nem|sem|nada de)\s+(?:[^\s.,;]+\s+){0,3}?([23])\s?d\b/giu
  const no = [...text.matchAll(refused)].at(-1)?.[1]
  const yes = text.replace(refused, '').match(/\b([23])\s?d\b/i)?.[1]
  // Palavras soltas só contam na abertura; no meio da história "novela" pode ser parte da trama.
  const intro = text.slice(0, 200)
  // Jogar Minecraft pode ser a trama: o nome só escolhe o visual quando o texto fala de estilo.
  const game = text.match(/(?<!\p{L})(?:estilo|visual|tipo|igual(?: ao?)?|animaç(?:ão|ões)|desenho|vídeo)\s*:?\s+(?:(?:de|do|no|em|estilo|infantil|tipo)\s+)*(roblox|minecraft)/iu)?.[1]
  return {
    visual: game ? game.toLowerCase() : yes ? yes + 'd' : no ? (no === '2' ? '3d' : '2d') : /desenho animado|cartoon|quadrinhos/i.test(intro) ? '2d' : undefined,
    kind: /infantil|crian[çc]as/i.test(intro) ? 'animacoes' : /novela|dram[aá]/i.test(intro) ? 'novelas' : undefined,
  }
}
/** Põe alguém no elenco. Quem já tem aparência só muda se `force`. */
export function describe(cast: Actor[], name: string, look = '', voice = '', force = false): Actor[] {
  name = name.trim().slice(0, 40)
  look = look.trim().slice(0, 2000)
  const known = cast.some((a) => a.name.toLowerCase() === name.toLowerCase())
  if (!known) return [...cast, { name, look, voice }]
  return cast.map((a) =>
    a.name.toLowerCase() === name.toLowerCase() && look && (force || !a.look)
      ? { ...a, look, voice: voice || a.voice }
      : a,
  )
}
const text = (max: number) => z.string().trim().max(max).default('')
const plot = z.object({
  title: z.string().trim().min(1).max(80),
  memory: text(600),
  scenes: z
    .array(
      z.object({
        action: text(1000),
        line: text(300),
        seconds: z.union([z.literal(0), z.literal(4), z.literal(6), z.literal(8)]).catch(0),
        place: text(500),
        who: text(40).transform((v) => (/^(n|narrador[a]?)$/i.test(v) ? 'N' : v)),
        cast: z.array(z.string()).max(4).optional().catch(undefined),
        camera: choice(cameras),
        move: choice(moves),
        mood: choice(moods),
      }),
    )
    .min(1)
    .max(100),
})
const head = z.object({
  series: z.string().trim().max(60).optional().catch(undefined),
  visual: z.string().toLowerCase().pipe(z.enum(['2d', '3d', 'roblox', 'minecraft'])).optional().catch(undefined),
  kind: z.enum(['novelas', 'animacoes']).optional().catch(undefined),
  actors: z.array(z.object({ name: z.string().trim().min(1).max(40), look: text(2000), voice: text(500) })).max(20).default([]),
})
const single = head.extend(plot.shape)
const whole = head.extend({ episodes: z.array(plot).min(1).max(100) })
const PARTS: Record<string, string> = { episodes: 'episódio', scenes: 'cena', actors: 'personagem' }

/** Lê a resposta de uma IA: um episódio ou a série inteira (com `episodes`). O erro diz onde corrigir. */
export function readJson(raw: string) {
  let data: unknown
  try {
    // A IA costuma cercar o JSON com crases ou frases; null equivale a campo ausente.
    data = JSON.parse(raw.slice(raw.indexOf('{'), raw.lastIndexOf('}') + 1), (_, v) => v ?? undefined)
  } catch {
    throw new Error('Isto não é um JSON completo. Peça para a IA reenviar só o JSON, do início ao fim.')
  }
  const all = !!data && typeof data === 'object' && 'episodes' in data
  const result = (all ? whole : single).safeParse(data)
  if (!result.success) {
    const issue = result.error.issues[0]
    const at = issue.path.map((p, i) => (typeof p === 'number' ? (PARTS[String(issue.path[i - 1])] ?? 'item') + ' ' + (p + 1) : typeof issue.path[i + 1] === 'number' ? '' : `campo "${String(p)}"`))
    const why =
      issue.code === 'too_big' ? 'passou do limite de ' + issue.maximum : issue.code === 'too_small' ? 'está vazio' : 'falta ou está no formato errado'
    throw new Error('Confira o JSON: ' + at.filter(Boolean).join(', ') + ' ' + why + '.')
  }
  const found = result.data
  const episodes: Episode[] = ('episodes' in found ? (found as z.infer<typeof whole>).episodes : [found as z.infer<typeof single>]).map(
    ({ title, memory, scenes }) => ({ title, memory, scenes, idea: '' }),
  )
  // Quem fala sem estar na lista também entra no elenco.
  const speakers = episodes.flatMap((e) => e.scenes.map((s) => s.who ?? '')).filter((n) => n && n !== 'N')
  let actors = found.actors.reduce<Actor[]>((cast, a) => describe(cast, a.name, a.look, a.voice), [])
  actors = speakers.reduce((cast, n) => describe(cast, n), actors)
  return { all, name: found.series ?? '', visual: found.visual, kind: found.kind, actors, episodes }
}
export function brief(s: Series, index: number) {
  const e = s.episodes[index]
  return [
    s.name,
    s.style,
    'Visual ' + tag(visual(s)) + '. ' +
      (s.kind === 'novelas' ? 'Novela para público adulto.' : 'Animação infantil original, sem violência.'),
    (s.actors.length ? 'Elenco fixo. Preserve aparência, roupas e vozes. ' : 'Ainda não há elenco: crie em actors os personagens que o pedido descreve.') +
      s.actors.map((a) => a.name + ' — ' + a.look.slice(0, 500) + ' / voz ' + a.voice).join('. '),
    'Episódios anteriores: ' +
      s.episodes
        .slice(0, index)
        .slice(-4)
        .map((p) => p.title + ' ' + (p.memory || p.idea.slice(0, 600)))
        .join(' / '),
    'Episódio ' + (index + 1) + ': ' + e.idea,
  ].join('\n')
}
export function instruction(s: Series, i: number) {
  return (
    brief(s, i) +
    '\nEscreva de 6 a 10 cenas curtas: gancho imediato, conflito, virada e suspense. Mude de lugar quando a história pedir. ' +
    'Em line, só a fala curta em português brasileiro, sem prefixo, ou vazio para silêncio. Em who, o nome de quem fala ou N para narrador. ' +
    'Em cast, os nomes de quem aparece (até 4); se quem fala não estiver em cast, só a voz é ouvida. Em place, descreva o lugar com objetos, cores, hora e clima, ou deixe vazio se for o mesmo da cena anterior. ' +
    'Em action, a ação visível em uma frase com o nome do personagem. ' +
    [
      ['camera', cameras],
      ['move', moves],
      ['mood', moods],
    ]
      .map(([key, list]) => key + ' é um de: ' + (list as typeof cameras).slice(1).map((o) => o.value).join(', '))
      .join('. ') +
    '. Em series, o nome da série; em visual, 2d, 3d, roblox ou minecraft; em kind, novelas ou animacoes (infantil), conforme o pedido. Se a história precisar de personagens novos, inclua em actors com name, look (espécie, cores, cabelo, roupa, acessórios) e voice. ' +
    'Memory resume o que aconteceu e o segredo pendente. Responda só JSON neste formato: ' +
    JSON.stringify({
      series: 'Série',
      visual: visual(s),
      kind: s.kind,
      title: 'Título',
      memory: 'Resumo',
      actors: [],
      scenes: [
        { place: 'Cozinha azul à noite', who: 'Nome', cast: ['Nome'], action: 'Nome entra correndo', line: 'Fala', camera: 'close', move: 'corre', mood: 'medo' },
      ],
    })
  )
}
/** O campo do roteiro aceita os dois: texto da pessoa ou a resposta em JSON de uma IA. */
export const looksJson = (text: string) => /^\s*(?:```\w*\s*)?\{/.test(text) || /"(?:episodes|scenes)"\s*:/.test(text)
/** Só a ideia, sem [lugar] nem "Nome:": quem escreve as cenas é a IA. */
export const onlyIdea = (text: string) => !!text.trim() && !/^\s*(?:\[[^\]]+\]|[^:\n]{1,40}:)/m.test(text)
const HEADER = /^(t[íi]tulo|s[ée]rie|estilo|visual|g[êe]nero|p[úu]blico)\s*:\s*(.+)$/i
const CAST = /^(?:elenco|personagens)\s*(?::\s*(.*))?$/i
const ENTRY = /^[-•*\s]*([^:(]{1,40}?)\s*(?:(?::|\(|\s[—–-]\s)\s*(.+?)\)?)?$/
/** "Lia, uma coelha branca de vestido amarelo, entra": apresentação no meio da ação. */
const INTRO = /(\p{Lu}\p{L}+(?: \p{Lu}\p{L}+)*)(?:,| é)\s+(uma?\s[^.,;:)]+(?:,\s*(?:de|com)\s[^.,;:)]+)*)/gu

/**
 * Roteiro em texto livre: "[lugar] ação", "Nome (emoção): fala" e "N: narração".
 * Abertura opcional: "Título:", "Série:", "Estilo: 2D" e "Personagens:" com um por linha.
 */
export function readScript(text: string, actors: Actor[]) {
  const scenes: Scene[] = []
  const head: { title?: string; name?: string } = {}
  let cast = actors
  let listing: Set<string> | null = null
  let place = ''
  let action = ''
  const push = (who: string, line: string, hint = '') => {
    scenes.push({ place, action: [action, hint && who + ' ' + hint + '.'].filter(Boolean).join(' '), who, line, seconds: 0 })
    place = action = ''
  }
  const enlist = (row: string) => {
    const m = row.match(ENTRY)
    if (!m || /^(n|narrador[a]?)$/i.test(m[1]) || listing?.has(m[1].toLowerCase())) return false
    // Sem descrição, só um nome curto conta; frase solta já é a história.
    if (!m[2] && m[1].split(/\s+/).length > 2) return false
    listing?.add(m[1].toLowerCase())
    cast = describe(cast, m[1], m[2], m[2]?.match(/(?<!\p{L})voz(?!\p{L})[^,.;]*/iu)?.[0].slice(0, 500), true)
    return true
  }
  for (let row of text.split('\n').map((r) => r.trim())) {
    const header = row.match(HEADER)
    if (header) {
      if (/^t/i.test(header[1])) head.title = header[2].slice(0, 80)
      if (/^s/i.test(header[1])) head.name = header[2].slice(0, 60)
      listing = null
      continue
    }
    const list = row.match(CAST)
    if (list) {
      listing = new Set()
      for (const one of (list[1] ?? '').split(';')) if (one.trim()) enlist(one.trim())
      continue
    }
    const where = row.match(/^\[([^\]]+)\]\s*(.*)$/)
    if (listing) {
      if (!row && !listing.size) continue
      // Nome repetido já é fala: a lista acabou sem linha em branco.
      if (row && !where && enlist(row)) continue
      listing = null
    }
    if (where) {
      // "Animação 2D infantil" solta na abertura é pedido de estilo, não uma cena.
      if (!scenes.length && !place && action.length <= 120 && (guess(action).visual || guess(action).kind)) action = ''
      if (place || action) push('', '')
      place = where[1].trim()
      row = where[2]
    }
    if (!row) continue
    const talk = row.match(/^([^:()[\].!?]{1,40}?)\s*(?:\(([^)]*)\))?\s*:\s*(.+)$/)
    if (!talk || /^(c[âa]mera|plano|a[çc][ãa]o|cena)(?!\p{L})/iu.test(row)) {
      for (const m of row.matchAll(INTRO)) cast = describe(cast, m[1], m[2])
      action = [action, row].filter(Boolean).join(' ')
      continue
    }
    const name = talk[1].trim()
    const letter = { a: actors[0]?.name, b: actors[1]?.name }[name.toLowerCase()]
    const known = cast.find((a) => a.name.toLowerCase() === name.toLowerCase())?.name
    if (/^(n|narrador[a]?)$/i.test(name)) push('N', talk[3])
    else {
      if (!known && !letter) cast = describe(cast, name)
      push(known ?? letter ?? name, talk[3], talk[2])
    }
  }
  if (place || action) push('', '')
  return { ...head, scenes, cast }
}

/** Texto equivalente às cenas, para quem importou ou montou à mão. Vazio se o texto não levar de volta às mesmas cenas. */
export function writeScript(s: Series, e: Episode) {
  const flat = (v = '') => v.replace(/\s+/g, ' ').trim()
  const label = (list: typeof cameras, v?: string) => (v ? (list.find((o) => o.value === v)?.label.toLowerCase() ?? '') : '')
  const rows = [
    e.title && 'Título: ' + flat(e.title),
    s.name && 'Série: ' + flat(s.name),
    'Estilo: ' + tag(visual(s)) + (s.kind === 'novelas' ? ' novela' : ' infantil'),
    s.actors.length > 0 && 'Personagens:',
    ...s.actors.map((a) => a.name + (a.look ? ': ' + flat(a.look) : '')),
  ].filter(Boolean)
  let place = ''
  let open = false
  for (const c of e.scenes) {
    const camera = label(cameras, c.camera)
    const action = [flat(c.action), camera && 'Câmera: ' + camera + '.'].filter(Boolean).join(' ')
    const here = flat(c.place).replace(/[[\]]/g, '') || (open ? place : '')
    rows.push('')
    if (here || action) rows.push([here && `[${here}]`, action].filter(Boolean).join(' '))
    const mood = label(moods, c.mood)
    const off = !!c.who && c.who !== 'N' && !!c.cast?.length && !c.cast.includes(c.who)
    const hint = c.who === 'N' ? '' : [mood, off && 'narrando'].filter(Boolean).join(', ')
    if (c.line.trim()) rows.push((c.who ?? '') + (hint && ` (${hint})`) + ': ' + flat(c.line))
    place = here || place
    open = !c.line.trim()
  }
  const text = rows.join('\n')
  const back = readScript(text, s.actors)
  const key = (list: Scene[]) => JSON.stringify(list.map((c) => [c.line.trim() ? c.who : '', flat(c.line)]))
  return e.scenes.length && back.cast.length === s.actors.length && key(back.scenes) === key(e.scenes) ? text : ''
}
