import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { toast } from 'sonner'
import { Clapperboard, Play, Plus, X } from 'lucide-react'
import { api, client, error, starting, type Project } from '../../lib/api'
import { ask } from '../../components/Confirmation'
import { Choice } from '../../components/Choice'
import { Media } from '../../components/Media'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Card } from '../../components/ui/card'
import { Badge } from '../../components/ui/badge'
import { Switch } from '../../components/ui/switch'
import './review.css'

type Mode = 'auto' | 'a' | 'b' | 'dupla' | 'inteiro'
type Framing = { start: number; end: number; mode: Mode }
type Item = {
  id: number
  start: number
  end: number
  score: number | null
  reason: string
  selected: boolean
  framing: Framing[]
  fala: string
  aviso: string
  repetido: number[]
  chave: string
}
type Review = {
  itens: Item[]
  janela: [number, number]
  fonte: boolean
  erro: string
  entrevista: boolean
  contexto: number
}
const modes: { value: Mode; label: string }[] = [
  { value: 'auto', label: 'Automático' },
  { value: 'a', label: 'Pessoa A (esquerda)' },
  { value: 'b', label: 'Pessoa B (direita)' },
  { value: 'dupla', label: 'Dupla' },
  { value: 'inteiro', label: 'Quadro inteiro' },
]

function clock(t: number) {
  const s = Math.round(t * 10) / 10
  const rest = (s % 60).toFixed(1).replace('.', ',')
  return Math.floor(s / 60) + ':' + (s % 60 < 10 ? '0' : '') + rest
}
function parse(text: string) {
  return /^(?:\d+:){0,2}\d+(?:[.,]\d+)?$/.test(text.trim())
    ? text.trim().replace(',', '.').split(':').reduce((acc, t) => acc * 60 + Number(t), 0)
    : NaN
}
function Time({ label, value, commit }: { label: string; value: number; commit: (t: number) => void }) {
  return (
    <label>
      {label}
      <Input
        key={value}
        defaultValue={clock(value)}
        onBlur={(e) => {
          const t = parse(e.target.value)
          if (Number.isNaN(t)) {
            e.target.value = clock(value)
            toast.error('Use segundos, mm:ss ou hh:mm:ss.')
          } else if (Math.abs(t - value) >= 0.1) commit(t)
        }}
      />
    </label>
  )
}
// Tira o intervalo das escolhas anteriores; "Automático" é a ausência de escolha.
function apply(list: Framing[], next: Framing) {
  const out = list.flatMap((f) =>
    f.end <= next.start || f.start >= next.end
      ? [f]
      : [
          ...(f.start < next.start ? [{ ...f, end: next.start }] : []),
          ...(f.end > next.end ? [{ ...f, start: next.end }] : []),
        ],
  )
  return (next.mode === 'auto' ? out : [...out, next]).sort((a, b) => a.start - b.start)
}

function FramingEditor({ item, save, path }: { item: Item; save: (f: Framing[]) => void; path: string }) {
  const [range, setRange] = useState<[number, number]>([item.start, item.end])
  const [mode, setMode] = useState<Mode>('auto')
  const [show, setShow] = useState(false)
  return (
    <div className="reviewFraming">
      <strong>Enquadramento por trecho</strong>
      <div className="reviewRow">
        <Time label="De" value={range[0]} commit={(t) => setRange([t, range[1]])} />
        <Time label="Até" value={range[1]} commit={(t) => setRange([range[0], t])} />
        <label>
          Mostrar
          <Choice label="Enquadramento do trecho" value={mode} options={modes} onValueChange={(v) => setMode(v as Mode)} />
        </label>
        <Button
          type="button"
          variant="secondary"
          onClick={() => {
            const start = Math.max(item.start, range[0])
            const end = Math.min(item.end, range[1])
            if (end <= start) return toast.error('Escolha um intervalo dentro do trecho.')
            save(apply(item.framing, { start, end, mode }))
          }}
        >
          Aplicar
        </Button>
      </div>
      {item.framing.map((f) => (
        <div className="reviewRow" key={f.start}>
          <span>
            {clock(f.start)} → {clock(f.end)} · {modes.find((m) => m.value === f.mode)?.label}
          </span>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            aria-label={'Remover escolha de ' + clock(f.start)}
            onClick={() => save(item.framing.filter((x) => x !== f))}
          >
            <X />
          </Button>
        </div>
      ))}
      <Button type="button" variant="outline" size="sm" onClick={() => setShow(!show)}>
        <Play />
        {show ? 'Fechar enquadramento' : 'Ver enquadramento'}
      </Button>
      {show && (
        <>
          <small>A primeira geração analisa os rostos e pode levar alguns instantes.</small>
          <Media className="reviewVideo" controls src={path + '/quadro/' + item.chave + '.mp4'} />
        </>
      )}
    </div>
  )
}

export function ReviewProject({ project }: { project: Project }) {
  const key = ['revisao', project.id]
  const route = '/api/revisao/' + project.id
  const { data, error: failed } = useQuery({ queryKey: key, queryFn: () => api<Review>(route) })
  const [busy, setBusy] = useState(false)
  const [open, setOpen] = useState<number>()
  if (failed) return <p role="alert">Não foi possível abrir a revisão.</p>
  if (!data) return <p>Carregando revisão…</p>
  const selected = data.itens.filter((x) => x.selected)
  const conflicts = selected.some((x) => x.repetido.some((id) => selected.some((o) => o.id === id)))
  const payload = (itens: Item[]) => ({
    itens: itens.map(({ id, start, end, selected, framing }) => ({ id, start, end, selected, framing })),
  })
  async function save(itens: Item[]) {
    setBusy(true)
    try {
      client.setQueryData(key, await api<Review>(route + '/salvar', payload(itens)))
    } catch (e) {
      error(e)
    } finally {
      setBusy(false)
    }
  }
  const change = (id: number, patch: Partial<Item>) =>
    save(data.itens.map((x) => (x.id === id ? { ...x, ...patch } : x)))
  function add() {
    if (!data) return
    const [from, to] = data.janela
    save([
      ...data.itens,
      {
        id: Math.max(100, ...data.itens.map((x) => x.id)) + 1,
        start: from,
        end: Math.min(to, from + 30),
        selected: true,
        framing: [],
      } as unknown as Item,
    ])
  }
  async function approve() {
    if (!data) return
    const n = selected.length
    if (!(await ask(`Renderizar ${n} ${n === 1 ? 'corte' : 'cortes'}? Os demais trechos não serão gerados.`, 'Renderizar')))
      return
    setBusy(true)
    try {
      await starting(async () => {
        await api(route + '/aprovar', payload(data.itens))
        await client.invalidateQueries({ queryKey: ['projetos'] })
      })
    } catch (e) {
      error(e)
    } finally {
      setBusy(false)
    }
  }
  return (
    <section className="review" aria-busy={busy}>
      <p>
        Escolha o que renderizar. A pontuação é relativa: compara os trechos desta lista e não prevê
        visualizações.
      </p>
      {data.erro && <p role="alert">{data.erro}</p>}
      {!data.itens.length && <p>Nenhum trecho foi sugerido. Adicione um trecho manual.</p>}
      {data.itens.map((item) => {
        const path = `/midia/revisao/${project.id}/${item.id}`
        const clash = item.selected && selected.filter((o) => item.repetido.includes(o.id))
        return (
          <Card key={item.id} className="reviewItem">
            <div className="reviewRow reviewHead">
              <Switch
                aria-label={'Renderizar trecho ' + item.id}
                checked={item.selected}
                disabled={busy}
                onCheckedChange={(x) => change(item.id, { selected: x })}
              />
              <strong>
                {clock(item.start)} → {clock(item.end)} · {Math.round(item.end - item.start)} s
              </strong>
              <Badge variant="secondary">
                {item.score == null ? 'Manual' : 'Relativa ' + String(item.score).replace('.', ',') + '/10'}
              </Badge>
            </div>
            <p className="reviewSpeech">{item.fala || 'Sem fala reconhecida.'}</p>
            <small>Motivo: {item.reason}</small>
            {item.aviso && <small className="reviewWarn">{item.aviso}</small>}
            {clash && clash.length > 0 && (
              <small className="reviewWarn">
                Repete o trecho das {clash.map((o) => clock(o.start)).join(', ')}. Desmarque um deles.
              </small>
            )}
            <div className="reviewRow">
              <Time label="Início" value={item.start} commit={(t) => change(item.id, { start: t })} />
              <Time label="Fim" value={item.end} commit={(t) => change(item.id, { end: t })} />
              <Button
                type="button"
                variant="outline"
                disabled={!data.fonte}
                onClick={() => setOpen(open === item.id ? undefined : item.id)}
              >
                <Play />
                {open === item.id ? 'Fechar' : 'Ouvir contexto'}
              </Button>
            </div>
            {open === item.id && (
              <>
                <small>
                  Inclui até {data.contexto} s antes e depois. O trecho começa aos{' '}
                  {clock(Math.min(data.contexto, item.start))} da prévia.
                </small>
                <Media className="reviewVideo" controls src={path + '/contexto/' + item.chave + '.mp4'} />
              </>
            )}
            {data.entrevista && data.fonte && (
              <FramingEditor
                key={item.start + '-' + item.end}
                item={item}
                path={path}
                save={(framing) => change(item.id, { framing })}
              />
            )}
          </Card>
        )
      })}
      <div className="reviewRow">
        <Button type="button" variant="outline" disabled={busy} onClick={add}>
          <Plus />
          Adicionar trecho manual
        </Button>
        <Button type="button" disabled={busy || !data.fonte || !selected.length || conflicts} onClick={approve}>
          <Clapperboard />
          Renderizar {selected.length} {selected.length === 1 ? 'corte' : 'cortes'}
        </Button>
      </div>
    </section>
  )
}
