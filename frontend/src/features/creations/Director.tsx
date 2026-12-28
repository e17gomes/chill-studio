import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Textarea } from '../../components/ui/textarea'
import { Checkbox } from '../../components/ui/checkbox'
import {ask} from '../../components/Confirmation'
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from '@tanstack/react-router'
import { useQuery } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api, client, error, starting } from '../../lib/api'
import { ArrowLeft, ArrowRight, Check, Circle, ClipboardPaste, ImageIcon, Plus, Sparkles, Trash2 } from 'lucide-react'
import { Choice } from '../../components/Choice'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '../../components/ui/tabs'
import {
  cameras,
  describe,
  episode,
  guess,
  instruction,
  looks,
  looksJson,
  moods,
  moves,
  onlyIdea,
  readJson,
  readScript,
  restyle,
  series,
  tag,
  visual,
  writeScript,
  type Actor,
  type Book,
  type Episode,
  type Scene,
  type Series,
} from './directorPlan'
import { AiVideo, dollars, useAiVideo } from './AiVideo'
import { ANTONIO, SceneNarration } from './Narration'
import './director.css'

const root = '/api/diretor'
const STEPS = [
  ['roteiro', 'Roteiro'],
  ['elenco', 'Personagens'],
  ['cenas', 'Cenas'],
  ['montar', 'Gerar'],
] as const
type Shot = { image: string; lido: string; ignorado?: string[] }
const blank = (): Scene => ({ action: '', line: '', seconds: 0 })
// Uma gravação por vez: a próxima versão só existe depois da resposta anterior.
// Fora do componente porque trocar de tela não pode perder o que ainda não foi gravado.
const disk = { version: 0, unsaved: undefined as Series[] | undefined, tail: Promise.resolve() as Promise<unknown>, open: [0, -1] }
function write(next: Series[]) {
  const run = disk.tail.then(async () => {
    const { version } = await api<{ version: number }>(root, { version: disk.version, series: next })
    disk.version = version
    if (disk.unsaved === next) disk.unsaved = undefined
    await client.cancelQueries({ queryKey: ['director'] })
    client.setQueryData<Book>(['director'], (old) => old && { ...old, series: next, version })
  })
  disk.tail = run.catch(() => {})
  return run
}
async function copy(value: string) {
  try {
    await navigator.clipboard.writeText(value)
    toast.success('Copiado.')
  } catch {
    await ask('Selecione o texto e pressione Ctrl+C.', 'Copiar', value)
  }
}
export default function Director() {
  const query = useQuery({ queryKey: ['director'], queryFn: () => api<Book>(root), staleTime: 0 })
  if (!query.data)
    return (
      <p className="panel" role={query.isError ? 'alert' : 'status'}>
        {query.isError ? 'Não foi possível abrir as séries.' : 'Abrindo séries…'}
      </p>
    )
  return <Editor initial={query.data} />
}

/** O que o texto pede e o palco não tem: melhor saber antes de gerar. */
function Missing({ items = [] }: { items?: string[] }) {
  return items.length ? <p className="text-warning!">Não sei desenhar: {items.join(', ')}.</p> : null
}

function Editor({ initial }: { initial: Book }) {
  const go = useNavigate()
  const [kept] = useState(() => {
    disk.version = Math.max(disk.version, initial.version)
    return disk.version === initial.version ? disk.unsaved : undefined
  })
  const [all, setAll] = useState(kept ?? (initial.series.length ? initial.series : [series()]))
  // Volta para a série e o episódio que estavam abertos.
  const [index, setIndex] = useState(() => (all[disk.open[0]] ? disk.open[0] : 0))
  const [num, setNum] = useState(() =>
    all[index].episodes[disk.open[1]] ? disk.open[1] : all[index].episodes.length - 1,
  )
  useEffect(() => {
    disk.open = [index, num]
  }, [index, num])
  const [busy, setBusy] = useState('')
  const [dirty, setDirty] = useState(!!kept)
  const [failed, setFailed] = useState(false)
  const [json, setJson] = useState('')
  const models = Object.entries(initial.opencode ?? {}).map(([value, label]) => ({ value, label }))
  const [model, setModel] = useState(
    () =>
      models.find((m) => m.value === localStorage.getItem('director.model'))?.value ??
      models[0]?.value ??
      '',
  )
  const field = useRef<HTMLTextAreaElement>(null)
  const [subs, setSubs] = useState(true)
  const s = all[index],
    e = s.episodes[num],
    scenes = e.scenes
  const ai = useAiVideo(scenes)
  const [step, setStep] = useState(scenes.length ? 'cenas' : 'roteiro')
  const [cur, setCur] = useState(0)
  const [pick, setPick] = useState(0)
  const at = Math.min(cur, scenes.length - 1)
  const c: Scene | undefined = scenes[at]
  // A chave é o próprio conteúdo: mudou a descrição, a imagem antiga deixa de valer.
  const [shots, setShots] = useState<Record<string, Shot>>({})
  const actorKey = (a: Actor) => JSON.stringify([a.name, a.look, a.voice, visual(s)])
  const sceneKey = JSON.stringify([visual(s), s.actors, scenes.slice(0, at + 1)])
  const here = STEPS.findIndex(([id]) => id === step)
  const done: Record<string, boolean> = { roteiro: scenes.length > 0, elenco: s.actors.length > 0, cenas: scenes.length > 0 }
  // Sem texto próprio, mostra o que as cenas dizem; só vira texto do episódio se a pessoa mexer.
  const written = e.script === undefined && step === 'roteiro' ? writeScript(s, e) : ''
  const text = json || (e.script ?? (written || e.idea))
  const idea = onlyIdea(text)
  const i = Math.min(pick, s.actors.length - 1)
  const a: Actor | undefined = s.actors[i]
  const ready = !!e.title.trim() && scenes.length > 0 && s.actors.length > 0
  const missing = useQuery({
    queryKey: ['avisos', JSON.stringify([s.actors, scenes])],
    queryFn: () => api<{ ignorado: string[] }>(root + '/avisos', { actors: s.actors, scenes }),
    enabled: step === 'montar' && ready,
  })
  function goTo(next: string) {
    setStep(next)
    // O botão clicado sai da tela com a etapa; o foco segue para a aba aberta.
    requestAnimationFrame(() =>
      document.querySelector<HTMLElement>(`.director [data-step="${next}"]`)?.focus(),
    )
  }
  function reset() {
    setJson('')
    setCur(0)
    setPick(0)
  }
  function edit(next: Series[], i = index, n = num) {
    setAll(next)
    setIndex(i)
    setNum(n)
    setDirty(true)
  }
  function change(p: Partial<Series>, n = num) {
    edit(
      all.map((v, i) => (i === index ? { ...s, ...p } : v)),
      index,
      n,
    )
  }
  function update(p: Partial<Episode>) {
    change({ episodes: s.episodes.map((v, i) => (i === num ? { ...e, ...p } : v)) })
  }
  function scene(i: number, p: Partial<Scene>) {
    update({ scenes: scenes.map((v, k) => (i === k ? { ...v, ...p } : v)) })
  }
  const live = useRef({ all, dirty })
  live.current = { all, dirty }
  async function save() {
    setFailed(false)
    disk.unsaved = all
    try {
      await write(all)
      if (live.current.all === all) setDirty(false)
    } catch (err) {
      setFailed(true)
      throw err
    }
  }
  useEffect(() => {
    if (!dirty || busy) return
    const timer = setTimeout(() => void save().catch(error), 700)
    return () => clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [all, dirty, busy])
  // Saiu da tela antes da pausa: grava o que ficou.
  useEffect(
    () => () => {
      if (!live.current.dirty) return
      disk.unsaved = live.current.all
      void write(live.current.all).catch(error)
    },
    [],
  )
  async function task(label: string, fn: () => Promise<void>, wait = false) {
    setBusy(label)
    const id = wait ? toast.loading(label) : undefined
    try {
      await fn()
    } catch (err) {
      error(err)
    } finally {
      setBusy('')
      if (wait) toast.dismiss(id)
    }
  }
  async function shoot(key: string, route: string, body: unknown) {
    const shot = await api<Shot>(root + route, body)
    setShots((old) => ({ ...old, [key]: shot }))
  }
  function rename(i: number, name: string) {
    const old = s.actors[i].name
    if (!name || name === old) return
    if (s.actors.some((a, k) => k !== i && a.name.toLowerCase() === name.toLowerCase())) {
      toast.error('Já existe um personagem com esse nome.')
      return
    }
    const word = new RegExp(
      '(?<![\\p{L}\\d])' + old.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '(?![\\p{L}\\d])',
      'gu',
    )
    change({
      actors: s.actors.map((a, k) => (k === i ? { ...a, name } : a)),
      episodes: s.episodes.map((ep) => ({
        ...ep,
        scenes: ep.scenes.map((c) => ({
          ...c,
          action: c.action.replace(word, () => name),
          who: c.who === old ? name : c.who,
          cast: c.cast?.map((n) => (n === old ? name : n)),
        })),
      })),
    })
  }
  async function replace(p: Partial<Episode>, found: Partial<Series>) {
    if (scenes.length && !(await ask('Substituir as cenas deste episódio?','Substituir cenas'))) return
    const next = { ...s, ...found }
    const fresh = next.actors.filter((a) => !s.actors.some((b) => b.name.toLowerCase() === a.name.toLowerCase()))
    change({ ...found, episodes: s.episodes.map((v, i) => (i === num ? { ...e, ...p } : v)) })
    toast.message(
      'Entendi: ' + tag(visual(next)) + ' · ' + (next.kind === 'novelas' ? 'novela' : 'infantil') +
        (fresh.length ? ' · personagens novos: ' + fresh.map((a) => a.name).join(', ') : ''),
    )
    reset()
    goTo('elenco')
  }
  /** O texto da pessoa vira a ideia guardada; o campo passa a mostrar as cenas que chegaram. */
  async function parse(text: string, idea = e.script ?? e.idea) {
    try {
      const { all: whole, name, visual: look, kind, actors, episodes } = readJson(text)
      if (whole) {
        if (actors.length > 20) throw new Error('Use até 20 personagens por série.')
        const made: Series = { ...series(), name, style: tag(look ?? ''), kind: kind ?? 'animacoes', actors, episodes }
        // Série inteira nunca sobrescreve outra; só ocupa o lugar da atual se ela ainda está em branco.
        const blankNow = !s.name && !s.actors.length && s.episodes.every((v) => !v.scenes.length && !v.script && !v.idea)
        edit(blankNow ? all.map((v, i) => (i === index ? made : v)) : [...all, made], blankNow ? index : all.length, 0)
        toast.message(`Série importada: ${episodes.length} episódio${episodes.length > 1 ? 's' : ''} e ${actors.length} personagens. Confira antes de gerar.`)
        reset()
        goTo('elenco')
        return
      }
      const [{ title, memory, scenes }] = episodes
      // O pedido escrito vale mais que a escolha da IA, e ela só decide pela série que ainda está vazia.
      const asked = guess(idea)
      const empty = !s.actors.length
      const style = asked.visual ?? (empty && !s.style ? look : undefined)
      await replace({ title, memory, scenes, idea, script: undefined }, {
        name: s.name || name,
        kind: asked.kind ?? (empty && kind ? kind : s.kind),
        style: style ? restyle(s.style, style) : s.style,
        actors: actors.reduce((cast, a) => describe(cast, a.name, a.look, a.voice), s.actors).slice(0, 20),
      })
    } catch (err) {
      error(err)
    }
  }
  /** Pedido para uma IA com o que está no campo, o elenco e o que já aconteceu. */
  const request = () => instruction({ ...s, episodes: s.episodes.map((v, i) => (i === num ? { ...v, idea: text } : v)) }, num)
  function askAi(provider?: 'opencode') {
    const prompt = request()
    if (prompt.length > 16000) return toast.error('O texto está longo demais para a IA. Resuma a ideia ou use Transformar em cenas.')
    return task('Escrevendo…', async () => {
      const { result } = await api<{ result: string }>(root + '/ia', provider ? { provider, model, prompt } : { prompt })
      // Se a pessoa não aceitar trocar as cenas, a resposta fica no campo em vez de se perder.
      setJson(result)
      await parse(result, text)
    }, true)
  }
  function split() {
    const { scenes, cast, title, name } = readScript(text, s.actors)
    const asked = guess(text)
    if (scenes.length > 100) toast.error('Use até 100 cenas por episódio.')
    else if (cast.length > 20) toast.error('Use até 20 personagens por série.')
    else if (scenes.some((c) => c.line.length > 300 || c.action.length > 1000 || (c.place?.length ?? 0) > 500))
      toast.error('Há uma linha longa demais. Divida falas com mais de 300 caracteres.')
    else void replace(
        { scenes, title: title ?? e.title, script: text },
        {
          name: name ?? (s.name || (title ?? e.title).slice(0, 60)),
          kind: asked.kind ?? s.kind,
          style: asked.visual ? restyle(s.style, asked.visual) : s.style,
          actors: cast,
        },
      )
  }
  function add() {
    edit([...all, series()], all.length, 0)
    reset()
    setStep('roteiro')
  }
  /** Grava antes de tirar da tela: se falhar, nada some. */
  async function drop(next: Series[], i: number, n: number) {
    await write(next)
    disk.unsaved = undefined
    setDirty(false)
    const shown = next.length ? next : [series()]
    setAll(shown)
    setIndex(i)
    setNum(n)
    setStep(shown[i].episodes[n].scenes.length ? 'cenas' : 'roteiro')
    reset()
  }
  async function dropSeries() {
    const n = s.episodes.length
    if (!(await ask(
      `Excluir a série “${s.name || 'Sem nome'}” com ${n} episódio${n > 1 ? 's' : ''} e os personagens? Não dá para desfazer. Os vídeos já gerados continuam em Meus vídeos.`,
      'Excluir série',
    ))) return
    const next = all.filter((_, i) => i !== index)
    const i = Math.max(0, index - 1)
    await task('Excluindo…', () => drop(next, i, (next[i]?.episodes.length ?? 1) - 1))
  }
  async function dropEpisode() {
    if (!(await ask(
      `Excluir o episódio ${num + 1}${e.title ? ' “' + e.title + '”' : ''}? Não dá para desfazer. O vídeo já gerado continua em Meus vídeos.`,
      'Excluir episódio',
    ))) return
    const rest = s.episodes.filter((_, i) => i !== num)
    const next = all.map((v, i) => (i === index ? { ...s, episodes: rest.length ? rest : [episode()] } : v))
    await task('Excluindo…', () => drop(next, index, Math.max(0, num - 1)))
  }
  const opts = (items: string[]) => items.map((label, i) => ({ label, value: String(i) }))
  return (
    <fieldset className="director" disabled={!!busy}>
      <div className="seriesPicker">
          <div>
            <label>
              Série
              <Choice
                label="Série"
                value={String(index)}
                options={opts(all.map((a, i) => i + 1 + ' · ' + (a.name || 'Sem nome')))}
                onValueChange={(v) => {
                  setIndex(+v)
                  setNum(all[+v].episodes.length - 1)
                  setStep(all[+v].episodes.at(-1)?.scenes.length ? 'cenas' : 'roteiro')
                  reset()
                }}
              />
            </label>
            <div className="new">
              <Button variant="secondary" size="icon" aria-label="Nova série" title="Nova série" onClick={add}>
                <Plus aria-hidden="true" />
              </Button>
              <Button variant="secondary" size="icon"
                aria-label="Importar JSON"
                title="Importar JSON"
                onClick={() => {
                  setStep('roteiro')
                  // Seleciona o que já está lá: colar troca o texto, e apagar o JSON traz ele de volta.
                  requestAnimationFrame(() => field.current?.select())
                  toast.message('Cole a resposta da IA no campo do roteiro.')
                }}
              >
                <ClipboardPaste aria-hidden="true" />
              </Button>
              <Button variant="danger" size="icon" aria-label="Excluir série" title="Excluir série" onClick={dropSeries}>
                <Trash2 aria-hidden="true" />
              </Button>
            </div>
          </div>
          <div>
            <label>
              Episódio
              <Choice
                label="Episódio"
                value={String(num)}
                options={opts(
                  s.episodes.map((a, i) => 'Ep. ' + (i + 1) + ' · ' + (a.title || 'Rascunho')),
                )}
                onValueChange={(v) => {
                  setNum(+v)
                  setStep(s.episodes[+v].scenes.length ? 'cenas' : 'roteiro')
                  reset()
                }}
              />
            </label>
            <div className="new">
              <Button variant="secondary" size="icon"
                aria-label="Novo episódio"
                title="Novo episódio"
                onClick={() => {
                  change({ episodes: [...s.episodes, episode()] }, s.episodes.length)
                  reset()
                  setStep('roteiro')
                }}
              >
                <Plus aria-hidden="true" />
              </Button>
              <Button variant="danger" size="icon" aria-label="Excluir episódio" title="Excluir episódio" onClick={dropEpisode}>
                <Trash2 aria-hidden="true" />
              </Button>
            </div>
          </div>
          <small role="status" data-dirty={dirty || !!busy} data-failed={failed}>
            {busy || (failed ? 'Não salvou' : dirty ? 'Salvando…' : disk.version ? 'Salvo neste PC' : 'Salva sozinho')}
            {failed && !busy && (
              <Button variant="secondary" size="sm" onClick={() => void save().catch(error)}>
                Tentar de novo
              </Button>
            )}
          </small>
      </div>
      <Tabs className="min-w-0 gap-5" value={step} onValueChange={setStep}>
        <TabsList className="steps" aria-label="Etapas do episódio">
          {STEPS.map(([id, label], i) => (
            <TabsTrigger key={id} value={id} data-step={id} data-done={done[id]}>
              <i aria-hidden="true">{done[id] && step !== id ? <Check /> : i + 1}</i> {label}
            </TabsTrigger>
          ))}
        </TabsList>
        <div className="panel desk">
        <TabsContent value="elenco" className="step">
          <div>
            <h2>Quem está na história</h2>
            <p>O Studio monta cada personagem pela descrição. Escolha um para ajustar e ver como fica.</p>
          </div>
          {!s.actors.length && (
            <p className="empty">Ninguém ainda. Os personagens saem do roteiro, ou adicione um aqui.</p>
          )}
          <div className="sceneDesk">
          <div className="scenes" role="group" aria-label="Escolher personagem">
            {s.actors.map((v, k) => (
              <Button variant="outline" key={k} aria-pressed={k === i} onClick={() => setPick(k)}>
                {v.name}
                <small>{v.look || 'Sem descrição ainda'}</small>
              </Button>
            ))}
            <Button
              variant="outline" className="add"
              disabled={s.actors.length >= 20}
              onClick={() => {
                setPick(s.actors.length)
                change({
                  actors: [
                    ...s.actors,
                    {
                      name:
                        'Personagem ' +
                        [...Array(21).keys()].slice(1).find((n) => !s.actors.some((a) => a.name === 'Personagem ' + n)),
                      look: '',
                      voice: '',
                    },
                  ],
                })
              }}
            >
              <Plus aria-hidden="true" /> Personagem
            </Button>
          </div>
          {a && (
            <section key={i}>
              <div className="step">
              <div className="line">
                <strong className="mr-auto">{a.name}</strong>
                <Button
                  variant="danger" size="icon"
                  aria-label="Excluir personagem"
                  title="Excluir personagem"
                  onClick={async () => {
                    if (!(await ask(`Excluir ${a.name} da série? As cenas continuam, sem esse personagem.`, 'Excluir personagem'))) return
                    change({ actors: s.actors.filter((_, k) => k !== i) })
                    setPick(Math.max(0, i - 1))
                  }}
                >
                  <Trash2 aria-hidden="true" />
                </Button>
              </div>
              <label>
                Nome
                <Input
                  key={a.name}
                  defaultValue={a.name}
                  maxLength={40}
                  onBlur={(ev) => {
                    rename(i, ev.target.value.trim())
                    if (!ev.target.value.trim()) ev.target.value = a.name
                  }}
                />
              </label>
              {(['look', 'voice'] as const).map((key, j) => (
                <label key={key}>
                  {['Como é este personagem?', 'Voz'][j]}
                  <Textarea
                    rows={j === 0 ? 4 : 2}
                    placeholder={
                      j === 0
                        ? 'Gata roxa de óculos amarelos, capa vermelha e cartola preta'
                        : 'Feminina e aguda, masculina e grave…'
                    }
                    value={a[key]}
                    maxLength={j === 0 ? 2000 : 500}
                    onChange={(ev) =>
                      change({
                        actors: s.actors.map((actor, k) =>
                          i === k ? { ...a, [key]: ev.target.value } : actor,
                        ),
                      })
                    }
                  />
                </label>
              ))}
              </div>
              <aside className="scenePreview">
              <Button
                variant="secondary"
                onClick={() => task('Desenhando ' + a.name + '…', () => shoot(actorKey(a), '/personagem', { ...a, visual: visual(s) }), true)}
              >
                {shots[actorKey(a)] ? 'Atualizar imagem' : 'Ver como fica'}
              </Button>
              {shots[actorKey(a)] ? (
                <figure className="shot">
                  <img src={shots[actorKey(a)].image} alt={'Personagem ' + a.name} />
                  <figcaption>Entendi: {shots[actorKey(a)].lido}</figcaption>
                  <Missing items={shots[actorKey(a)].ignorado} />
                </figure>
              ) : (
                <div className="noShot"><ImageIcon aria-hidden="true" /></div>
              )}
              </aside>
            </section>
          )}
          </div>
        </TabsContent>
        <TabsContent value="roteiro" className="step split">
          <div className="step">
          <div>
            <h2>Qual é a história?</h2>
            <p>Escreva o roteiro, conte só a ideia ou cole a resposta de outra IA. Tudo aqui.</p>
          </div>
          {num > 0 && (
            <p>Anterior · {s.episodes[num - 1].memory || s.episodes[num - 1].idea.slice(0, 200) || 'Sem resumo'}</p>
          )}
          <label>
            Roteiro
            <Textarea
              ref={field}
              rows={11}
              value={text}
              placeholder={
                'Uma coelha detetive procura a lua perdida. Desenho 2D infantil.\n\nou, já com as falas:\n\n' +
                '[Cozinha azul à noite, chuva] Lia entra correndo. Câmera aproxima.\nLia (com medo): Tem alguém lá fora!\nN: Ninguém dormiu naquela noite.'
              }
              onChange={(ev) => {
                const v = ev.target.value
                if (looksJson(v)) return setJson(v)
                setJson('')
                // Apagar o JSON colado devolve o texto que estava antes.
                if (v || !json) update({ script: v.slice(0, 40000) })
              }}
            />
          </label>
          {json ? (
            <>
              <small>Isto é a resposta de uma IA. Uma série completa entra como série nova; um episódio entra no episódio aberto.</small>
              <div className="line">
                <Button onClick={() => parse(json)}>Importar JSON</Button>
                <Button variant="ghost" onClick={() => setJson('')}>Descartar</Button>
              </div>
            </>
          ) : (
            <>
              <small>
                {written && 'Texto montado com as cenas que já existem. '}
                [lugar] muda o cenário, Nome: é fala, N: é narração e o resto é ação.
              </small>
              <div className="line">
                <Button
                  variant={scenes.length || (idea && models.length) ? 'secondary' : 'default'}
                  disabled={!text.trim() || !!written}
                  onClick={split}
                >
                  {scenes.length ? 'Refazer as cenas com este texto' : 'Transformar em cenas'}
                </Button>
                {models.length > 0 && (
                  <Button variant={!scenes.length && idea ? 'default' : 'secondary'} disabled={!text.trim()} onClick={() => askAi('opencode')}>
                    <Sparkles aria-hidden="true" /> Escrever com IA
                  </Button>
                )}
              </div>
              {models.length > 0 && <small>A IA é grátis, com cota, e recebe pela internet este texto, os personagens e os resumos.</small>}
            </>
          )}
          <details>
            <summary>{models.length ? 'Trocar o modelo ou usar o ChatGPT' : 'Usar o ChatGPT ou outra IA'}</summary>
            <div className="step">
              {models.length > 0 && (
                <label>
                  Modelo de IA gratuito
                  <Choice
                    label="Modelo do diretor"
                    value={model}
                    options={models}
                    onValueChange={(v) => {
                      setModel(v)
                      localStorage.setItem('director.model', v)
                    }}
                  />
                </label>
              )}
              <p>Copie, cole na outra IA e traga a resposta para o campo do roteiro. O gabarito cria uma série do zero; o pedido continua esta.</p>
              <div className="line">
                <Button
                  variant="secondary"
                  onClick={() => task('Copiando…', async () => copy((await api<{ texto: string }>(root + '/gabarito')).texto))}
                >
                  Copiar gabarito para IA
                </Button>
                <Button variant="secondary" disabled={!text.trim() || !!json} onClick={() => copy(request())}>
                  Copiar pedido deste episódio
                </Button>
                {initial.gemini && (
                  <Button
                    variant="secondary"
                    disabled={!text.trim() || !!json}
                    onClick={async () => {
                      if (await ask('Enviar ideia, elenco e resumos ao Gemini? Pode consumir a cota da API.', 'Enviar ao Gemini')) void askAi()
                    }}
                  >
                    Escrever com Gemini
                  </Button>
                )}
              </div>
            </div>
          </details>
          </div>
          <aside className="step">
            <h3>Sobre a série</h3>
          <label>
            Nome da série
            <Input value={s.name} maxLength={60} onChange={(ev) => change({ name: ev.target.value })} />
          </label>
              <label>
                Título do episódio
                <Input
                  value={e.title}
                  maxLength={80}
                  onChange={(ev) => update({ title: ev.target.value })}
                />
              </label>
          <div className="pair">
            <label>
              Visual da série
              <Choice
                label="Visual da série"
                value={visual(s)}
                options={looks}
                onValueChange={(v) => change({ style: restyle(s.style, v) })}
              />
            </label>
            <label>
              Público
              <Choice
                label="Público"
                value={s.kind}
                options={[
                  { value: 'animacoes', label: 'Infantil' },
                  { value: 'novelas', label: 'Novela' },
                ]}
                onValueChange={(v) => change({ kind: v as Series['kind'] })}
              />
            </label>
          </div>
          <small>Se o roteiro disser “2D infantil” ou “estilo Minecraft”, isso muda sozinho.</small>
              <details>
                <summary>Lembrar para os próximos episódios</summary>
                <label>
                  Resumo deste episódio
                  <Textarea
                    value={e.memory}
                    placeholder="O que aconteceu e o que ficou em aberto?"
                    maxLength={600}
                    onChange={(ev) => update({ memory: ev.target.value })}
                  />
                </label>
              </details>
          </aside>
        </TabsContent>
        <TabsContent value="cenas" className="step">
          <div>
            <h2>O que acontece em cada cena</h2>
            <p>Já veio preenchido do roteiro. Mude só o que quiser.</p>
          </div>
          {!c && (
            <p className="empty">Nenhuma cena ainda. Crie um roteiro ou adicione a primeira cena.</p>
          )}
          <div className="sceneDesk">
          <div className="scenes" role="group" aria-label="Escolher cena">
            {scenes.map((v, i) => (
              <Button variant="outline"
                key={i}
                aria-pressed={i === at}
                onClick={() => setCur(i)}
              >
                Cena {i + 1}
                <small>{v.place || v.line || v.action || 'Vazia'}</small>
              </Button>
            ))}
            {scenes.length < 100 && (
              <Button
                variant="outline" className="add"
                onClick={() => {
                  update({ scenes: [...scenes, blank()] })
                  setCur(scenes.length)
                }}
              >
                <Plus aria-hidden="true" /> Cena
              </Button>
            )}
          </div>
          {c && (
            <section key={at}>
              <div className="step">
              <div className="line">
                <strong>Cena {at + 1}</strong>
                {c.line.trim() || c.audio ? (
                  <small className="ml-auto">Dura o tempo da fala</small>
                ) : (
                  <Choice
                    label={'Duração da cena ' + (at + 1)}
                    value={String(c.seconds || 4)}
                    options={[4, 6, 8].map((n) => ({ value: String(n), label: n + ' segundos' }))}
                    onValueChange={(v) => scene(at, { seconds: +v })}
                  />
                )}
                <Button
                  variant="danger" size="icon"
                  aria-label="Remover cena"
                  onClick={async () => {
                    if ((await ask('Retirar esta cena do episódio?','Retirar cena')))
                      update({ scenes: scenes.filter((_, k) => at !== k) })
                  }}
                >
                  <Trash2 aria-hidden="true" />
                </Button>
              </div>
              <label>
                Lugar
                <Input
                  value={c.place ?? ''}
                  maxLength={500}
                  placeholder={at ? 'Mesmo lugar da cena anterior' : 'Cozinha com paredes azuis, noite de chuva'}
                  onChange={(ev) => scene(at, { place: ev.target.value })}
                />
              </label>
              <label>
                O que acontece
                <Textarea
                  rows={5}
                  maxLength={1000}
                  value={c.action}
                  placeholder={(s.actors[0]?.name ?? 'Lia') + ' entra correndo, assustada. Câmera aproxima.'}
                  onChange={(ev) => scene(at, { action: ev.target.value })}
                />
              </label>
              <label>
                Fala ou narração
                <Textarea
                  maxLength={300}
                  value={c.line}
                  placeholder="Deixe vazio para uma cena sem fala"
                  // A voz gerada diz o texto antigo: mudou a fala, ela sai.
                  onChange={(ev) => scene(at, { line: ev.target.value, ...(c.audio?.nome === ANTONIO && { audio: null }) })}
                />
              </label>
              <label>
                Quem fala
                <Choice
                  label="Quem fala"
                  value={c.who === 'N' || s.actors.some((a) => a.name === c.who) ? (c.who ?? '') : ''}
                  options={[
                    { value: '', label: 'Automático' },
                    { value: 'N', label: 'Narrador' },
                    ...s.actors.map((a) => ({ value: a.name, label: a.name })),
                  ]}
                  onValueChange={(v) => scene(at, { who: v })}
                />
              </label>
              <SceneNarration scene={c} onChange={(audio) => scene(at, { audio })} task={task} />
              <details>
                <summary>Câmera, emoção e quem aparece</summary>
                <p>Em automático, o Studio decide pela descrição da cena.</p>
              <div className="pair three">
                {(
                  [
                    ['Câmera', 'camera', cameras],
                    ['Movimento', 'move', moves],
                    ['Emoção', 'mood', moods],
                  ] as const
                ).map(([label, key, options]) => (
                  <label key={key}>
                    {label}
                    <Choice
                      label={label}
                      value={options.some((o) => o.value === c[key]) ? (c[key] ?? '') : ''}
                      options={[...options]}
                      onValueChange={(v) => scene(at, { [key]: v })}
                    />
                  </label>
                ))}
              </div>
              <fieldset className="present">
                <legend>Quem aparece · até 4, nenhum marcado = automático</legend>
                {s.actors.map((a) => {
                  const list = (c.cast ?? []).filter((n) => s.actors.some((b) => b.name === n))
                  const on = list.includes(a.name)
                  return (
                    <label className="check" key={a.name}>
                      <Checkbox
                        checked={on}
                        disabled={!on && list.length >= 4}
                        onChange={() =>
                          scene(at, { cast: on ? list.filter((n) => n !== a.name) : [...list, a.name] })
                        }
                      />
                      {a.name}
                    </label>
                  )
                })}
              </fieldset>
              <small>Se quem fala não estiver marcado, só a voz dele é ouvida.</small>
              </details>
              </div>
              <aside className="scenePreview">
              {!s.actors.length && <small>Adicione um personagem para ver a cena.</small>}
              <Button
                variant="secondary"
                disabled={!s.actors.length}
                onClick={() =>
                  task('Montando o quadro…', () =>
                    shoot(sceneKey, '/previa', { visual: visual(s), actors: s.actors, scenes: scenes.slice(0, at + 1), index: at }),
                    true,
                  )
                }
              >
                Ver esta cena
              </Button>
              {shots[sceneKey] ? (
                <figure className="shot">
                  <img src={shots[sceneKey].image} alt={'Prévia da cena ' + (at + 1)} />
                  <figcaption>Entendi: {shots[sceneKey].lido}</figcaption>
                  <Missing items={shots[sceneKey].ignorado} />
                </figure>
              ) : (
                <div className="noShot"><ImageIcon aria-hidden="true" /></div>
              )}
              </aside>
            </section>
          )}
          </div>
        </TabsContent>
        <TabsContent value="montar" className="step split">
          <div className="step">
          <div>
            <h2>{e.title.trim() || 'Episódio ' + (num + 1)}</h2>
            <p>
              {scenes.length} {scenes.length === 1 ? 'cena' : 'cenas'} · {s.actors.length}{' '}
              {s.actors.length === 1 ? 'personagem' : 'personagens'} · {looks.find((l) => l.value === visual(s))?.label}
            </p>
          </div>
          {!ready && (
            <ul className="checks" aria-label="O que falta">
              {(
                [
                  ['Dê um título ao episódio', !!e.title.trim(), 'roteiro'],
                  ['Crie pelo menos uma cena', scenes.length > 0, 'roteiro'],
                  ['Adicione um personagem', s.actors.length > 0, 'elenco'],
                ] as const
              )
                .filter(([, ok]) => !ok)
                .map(([label, , target]) => (
                  <li key={label}>
                    <Circle aria-hidden="true" />
                    <span>{label}</span>
                    <Button variant="secondary" aria-label={'Resolver: ' + label} onClick={() => goTo(target)}>
                      Resolver
                    </Button>
                  </li>
                ))}
            </ul>
          )}
          <label className="check">
            <Checkbox checked={subs} onChange={(ev) => setSubs(ev.target.checked)} />{' '}
            Colocar legendas
          </label>
          <Missing items={missing.data?.ignorado} />
          <AiVideo ai={ai} />
          <Button
            disabled={!ready || !ai.ready}
            onClick={async () => {
              if (ai.plan && !(await ask(`Gerar com IA pode gastar até ${dollars(ai.plan.limite)} do seu crédito na fal. Continuar?`, 'Gerar com IA'))) return
              await task('Enfileirando…', () =>
                starting(async () => {
                  await save()
                  await api(root + '/gerar', { titulo: e.title, nicho: s.kind, visual: visual(s), actors: s.actors, scenes, subs, ia: ai.plan })
                  await client.invalidateQueries({ queryKey: ['projetos'] })
                  await go({ to: '/' })
                }),
              )
            }}
          >
            Gerar episódio
          </Button>
          <small>
            {ai.plan ? 'Vozes, legendas e montagem' : 'Vozes, animação e legendas'} são feitas neste PC. O vídeo fica em Meus vídeos até você decidir publicar.
          </small>
          </div>
          {scenes.length > 0 && (
            <aside className="step">
              <h3>O que vai no vídeo</h3>
              <ol className="recap">
                {scenes.map((v, k) => (
                  <li key={k}>
                    <Button
                      variant="ghost"
                      aria-label={'Abrir cena ' + (k + 1)}
                      onClick={() => {
                        setCur(k)
                        goTo('cenas')
                      }}
                    >
                      <b>{k + 1}</b>
                      <span>
                        {v.line || v.action || 'Vazia'}
                        <small>{v.line ? (v.who === 'N' ? 'Narrador' : v.who || 'Fala') : 'Sem fala'}</small>
                      </span>
                    </Button>
                  </li>
                ))}
              </ol>
            </aside>
          )}
        </TabsContent>
        <footer className="stepNav">
          {here > 0 && (
            <Button variant="ghost" onClick={() => goTo(STEPS[here - 1][0])}>
              <ArrowLeft aria-hidden="true" /> {STEPS[here - 1][1]}
            </Button>
          )}
          {step === 'roteiro' && !scenes.length && (
            <Button
              variant="ghost"
              onClick={() => {
                update({ scenes: [blank()] })
                goTo('cenas')
              }}
            >
              Prefiro montar cena por cena
            </Button>
          )}
          {here < 3 && (step !== 'roteiro' || scenes.length > 0) && (
            <Button className="next" onClick={() => goTo(STEPS[here + 1][0])}>
              Próximo: {STEPS[here + 1][1]} <ArrowRight aria-hidden="true" />
            </Button>
          )}
        </footer>
        </div>
      </Tabs>
    </fieldset>
  )
}
