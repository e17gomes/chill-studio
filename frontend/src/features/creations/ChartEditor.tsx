import { useState } from 'react'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Choice } from '../../components/Choice'
import { MediaImage } from '../../components/Media'
import { api, error } from '../../lib/api'
import type { Chart } from './darkScript'

const empty: Chart = { tipo: 'etapas', titulo: '', unidade: '', itens: [{ texto: '' }, { texto: '' }] }

/** Animação explicativa da cena, com a prévia nas duas telas para conferir a leitura. */
export function ChartEditor({ value, receita, onChange }: { value?: Chart | null; receita?: string; onChange: (g: Chart | null) => void }) {
  const [version, setVersion] = useState('')
  const [busy, setBusy] = useState(false)
  if (!value) return <Button type="button" variant="ghost" onClick={() => onChange(empty)}>Usar animação explicativa</Button>
  const g = value
  const item = (i: number, patch: Partial<Chart['itens'][number]>) => onChange({ ...g, itens: g.itens.map((x, k) => (k === i ? { ...x, ...patch } : x)) })
  async function preview() {
    setBusy(true)
    try {
      setVersion((await api<{ versao: string }>('/api/dark/grafico', { receita, grafico: g })).versao)
    } catch (e) {
      error(e)
    } finally {
      setBusy(false)
    }
  }
  return (
    <fieldset className="grid gap-2 border border-border rounded-xl p-3 m-0">
      <legend className="text-sm px-1">Animação explicativa</legend>
      <Choice label="Tipo da animação" value={g.tipo}
        onValueChange={(v) => onChange({ ...g, tipo: v as Chart['tipo'], itens: g.itens.map((x) => (v === 'barras' ? { texto: x.texto, valor: x.valor ?? 0 } : { texto: x.texto })) })}
        options={[{ value: 'etapas', label: 'Etapas de um processo' }, { value: 'barras', label: 'Barras de comparação' }]} />
      <label>Título <Input value={g.titulo} maxLength={60} onChange={(e) => onChange({ ...g, titulo: e.target.value })} /></label>
      {g.tipo === 'barras' && <label>Unidade <Input value={g.unidade} maxLength={12} placeholder="km, %, R$" onChange={(e) => onChange({ ...g, unidade: e.target.value })} /></label>}
      {g.itens.map((x, i) => (
        <div key={i} className="line">
          <Input aria-label={'Texto do item ' + (i + 1)} value={x.texto} maxLength={40} onChange={(e) => item(i, { texto: e.target.value })} />
          {g.tipo === 'barras' && <Input className="max-w-28" type="number" min={0} step="any" aria-label={'Valor do item ' + (i + 1)} value={x.valor ?? ''} onChange={(e) => item(i, { valor: e.target.value === '' ? undefined : Number(e.target.value) })} />}
          <Button type="button" variant="ghost" aria-label={'Remover item ' + (i + 1)} disabled={g.itens.length <= 2} onClick={() => onChange({ ...g, itens: g.itens.filter((_, k) => k !== i) })}>Remover</Button>
        </div>
      ))}
      <small>Cada item entra quando a fala o cita. Use as mesmas palavras, na mesma ordem.</small>
      <div className="flex flex-wrap gap-2">
        <Button type="button" variant="secondary" disabled={g.itens.length >= 5} onClick={() => onChange({ ...g, itens: [...g.itens, g.tipo === 'barras' ? { texto: '', valor: 0 } : { texto: '' }] })}>Adicionar item</Button>
        {receita && <Button type="button" variant="secondary" disabled={busy} onClick={preview}>{busy ? 'Desenhando…' : 'Ver nas duas telas'}</Button>}
        <Button type="button" variant="ghost" onClick={() => onChange(null)}>Voltar para imagem</Button>
      </div>
      {version && (
        <div className="flex flex-wrap items-start gap-3">
          {(['horizontal', 'vertical'] as const).map((t) => <MediaImage key={t} className={t === 'horizontal' ? 'w-72 rounded-lg' : 'w-28 rounded-lg'} src={`/midia/dark/grafico/${version}/${t}`} alt={'Animação completa na tela ' + t} />)}
        </div>
      )}
    </fieldset>
  )
}
