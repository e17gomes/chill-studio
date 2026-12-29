export type Chart = { tipo: 'etapas' | 'barras'; titulo: string; unidade: string; itens: { texto: string; valor?: number }[] }
export type Take = { fala: string; virada?: boolean; tipo: 'real' | 'gerada'; busca: string; imagem: string; capitulo?: number; grafico?: Chart | null }
export type Card = { nome: string; descricao: string }
export type Script = {
  titulo: string; chamada: string; ganchos: string[]; cta: string; descricao: string; hashtags: string[]; cenas: Take[]; conferir: string[]
  capitulos?: string[]; fichas?: Card[]
}
export type Visual = { estilo: string; fichas: Card[] }

export const PACE = 2.45 // palavras por segundo da narração, como em roteiro.py
export const LONG = [480, 600, 720]
export const count = (s: string) => s.split(/\s+/).filter(Boolean).length
export const spoken = (cenas: Take[]) => cenas.reduce((n, c) => n + count(c.fala), 0) / PACE
export const clock = (t: number) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`

/** Troca o capítulo de lugar com o vizinho, com as cenas dele. */
export function moveChapter(s: Script, k: number, step: 1 | -1): Script {
  const to = k + step
  const capitulos = [...(s.capitulos ?? [])]
  if (to < 0 || to >= capitulos.length) return s
  ;[capitulos[k], capitulos[to]] = [capitulos[to], capitulos[k]]
  const cenas = s.cenas.map((c) => (c.capitulo === k ? { ...c, capitulo: to } : c.capitulo === to ? { ...c, capitulo: k } : c))
  return { ...s, capitulos, cenas: cenas.sort((a, b) => (a.capitulo ?? 0) - (b.capitulo ?? 0)) }
}
/** Cena vazia logo depois da cena `i`, no mesmo capítulo. */
export const addAfter = (s: Script, i: number): Script => ({
  ...s,
  cenas: [...s.cenas.slice(0, i + 1), { fala: '', tipo: 'gerada', busca: '', imagem: '', capitulo: s.cenas[i].capitulo }, ...s.cenas.slice(i + 1)],
})
/** Abertura, desenvolvimento e conclusão vêm da posição: mover uma cena já muda o papel dela. */
export function role(cenas: Take[], i: number) {
  const k = cenas[i].capitulo
  return cenas[i - 1]?.capitulo !== k ? 'Abertura' : cenas[i + 1]?.capitulo !== k ? 'Conclusão' : 'Desenvolvimento'
}
/** O que impede o capítulo de virar um corte sozinho. */
export function weakChapters(s: Script) {
  return (s.capitulos ?? []).flatMap((titulo, k) => {
    const cenas = s.cenas.filter((c) => c.capitulo === k)
    const t = Math.round(spoken(cenas))
    return [
      ...(cenas.length < 3 ? [`“${titulo}” precisa de abertura, desenvolvimento e conclusão: ao menos 3 cenas.`] : []),
      ...(t < 60 || t > 95 ? [`“${titulo}” tem cerca de ${t} segundos. Entre 65 e 90 ele vira um corte inteiro.`] : []),
    ]
  })
}
