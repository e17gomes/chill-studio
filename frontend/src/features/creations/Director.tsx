import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Textarea } from '../../components/ui/textarea'
import { Checkbox } from '../../components/ui/checkbox'
import {ask} from '../../components/Confirmation'
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api, client, error, starting } from '../../lib/api'
import { CircleCheck, Circle, ClipboardPaste, Plus, Trash2 } from 'lucide-react'
import { Choice } from '../../components/Choice'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '../../components/ui/tabs'
import {
  cameras,
  describe,
  episode,
  guess,
  instruction,
  moods,
  moves,
  readJson,
  readScript,
  restyle,
  series,
  visual,
  type Actor,
  type Book,
  type Episode,
  type Scene,
  type Series,
} from './directorPlan'
import './director.css'

const root = '/api/diretor'
type Shot = { image: string; lido: string }
const blank = (): Scene => ({ action: '', line: '', seconds: 0 })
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

function Editor({ initial }: { initial: Book }) {
  const [all, setAll] = useState(initial.series.length ? initial.series : [series()])
  const [version, setVersion] = useState(initial.version)
  const [index, setIndex] = useState(0)
  const [num, setNum] = useState(all[0].episodes.length - 1)
  const [busy, setBusy] = useState('')
  const [dirty, setDirty] = useState(false)
  const [json, setJson] = useState('')
  const models = Object.entries(initial.opencode ?? {}).map(([value, label]) => ({ value, label }))
  const [model, setModel] = useState(
    () =>
      models.find((m) => m.value === localStorage.getItem('director.model'))?.value ??
      models[0]?.value ??
      '',
  )
  const [method, setMethod] = useState('manual')
  const [subs, setSubs] = useState(true)
  const s = all[index],
    e = s.episodes[num],
    scenes = e.scenes
  const [step, setStep] = useState(scenes.length ? 'cenas' : 'roteiro')
  const [cur, setCur] = useState(0)
  const at = Math.min(cur, scenes.length - 1)
  const c: Scene | undefined = scenes[at]
  // A chave é o próprio conteúdo: mudou a descrição, a imagem antiga deixa de valer.
  const [shots, setShots] = useState<Record<string, Shot>>({})
  const actorKey = (a: Actor) => JSON.stringify([a.name, a.look, a.voice, visual(s)])
  const sceneKey = JSON.stringify([visual(s), s.actors, scenes.slice(0, at + 1)])
  const ready = !!e.title.trim() && scenes.length > 0 && s.actors.length > 0
  function go(next: string) {
    setStep(next)
    // O botão clicado sai da tela com a etapa; o foco segue para a aba aberta.
    requestAnimationFrame(() =>
      document.querySelector<HTMLElement>(`.director [data-step="${next}"]`)?.focus(),
    )
  }
  function reset() {
    setJson('')
    setCur(0)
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
  async function save(next = all) {
    const result = await api<{ version: number }>(root, { version, series: next })
    setVersion(result.version)
    setDirty(false)
    client.setQueryData(['director'], { ...initial, series: next, version: result.version })
  }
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
      'Entendi: ' + visual(next).toUpperCase() + ' · ' + (next.kind === 'novelas' ? 'novela' : 'infantil') +
        (fresh.length ? ' · novos no elenco: ' + fresh.map((a) => a.name).join(', ') : ''),
    )
    reset()
    go('cenas')
  }
  async function parse(text: string) {
    try {
      const { all: whole, name, visual: look, kind, actors, episodes } = readJson(text)
      if (whole) {
        if (actors.length > 20) throw new Error('Use até 20 personagens por série.')
        const made: Series = { ...series(), name, style: look?.toUpperCase() ?? '', kind: kind ?? 'animacoes', actors, episodes }
        // Série inteira nunca sobrescreve outra; só ocupa o lugar da atual se ela ainda está em branco.
        const blankNow = !s.name && !s.actors.length && s.episodes.every((v) => !v.scenes.length && !v.script && !v.idea)
        edit(blankNow ? all.map((v, i) => (i === index ? made : v)) : [...all, made], blankNow ? index : all.length, 0)
        toast.message(`Série importada: ${episodes.length} episódio${episodes.length > 1 ? 's' : ''} e ${actors.length} no elenco. Confira e salve.`)
        reset()
        go('cenas')
        return
      }
      const [{ title, memory, scenes }] = episodes
      // O pedido escrito vale mais que a escolha da IA, e ela só decide pela série que ainda está vazia.
      const asked = guess(e.idea)
      const empty = !s.actors.length
      const style = asked.visual ?? (empty && !s.style ? look : undefined)
      await replace({ title, memory, scenes }, {
        name: s.name || name,
        kind: asked.kind ?? (empty && kind ? kind : s.kind),
        style: style ? restyle(s.style, style) : s.style,
        actors: actors.reduce((cast, a) => describe(cast, a.name, a.look, a.voice), s.actors).slice(0, 20),
      })
    } catch (err) {
      error(err)
    }
  }
  function add() {
    edit([...all, series()], all.length, 0)
    reset()
    setStep('roteiro')
  }
  /** Grava antes de tirar da tela: se falhar, nada some. */
  async function drop(next: Series[], i: number, n: number) {
    await save(next)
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
      `Excluir a série “${s.name || 'Sem nome'}” com ${n} episódio${n > 1 ? 's' : ''} e o elenco? Não dá para desfazer. Os vídeos já gerados continuam na biblioteca.`,
      'Excluir série',
    ))) return
    const next = all.filter((_, i) => i !== index)
    const i = Math.max(0, index - 1)
    await task('Excluindo…', () => drop(next, i, (next[i]?.episodes.length ?? 1) - 1))
  }
  async function dropEpisode() {
    if (!(await ask(
      `Excluir o episódio ${num + 1}${e.title ? ' “' + e.title + '”' : ''}? Não dá para desfazer. O vídeo já gerado continua na biblioteca.`,
      'Excluir episódio',
    ))) return
    const rest = s.episodes.filter((_, i) => i !== num)
    const next = all.map((v, i) => (i === index ? { ...s, episodes: rest.length ? rest : [episode()] } : v))
    await task('Excluindo…', () => drop(next, index, Math.max(0, num - 1)))
  }
  const opts = (items: string[]) => items.map((label, i) => ({ label, value: String(i) }))
  return (
    <fieldset className="director panel" disabled={!!busy}>
      <div className="line head">
        <h2>Diretor</h2>
        <small role="status" data-dirty={dirty || !!busy}>
          {busy || (dirty ? 'Alterações pendentes' : version ? 'Salvo neste PC' : 'Nova série')}
        </small>
        <Button
          variant={dirty ? 'default' : 'secondary'}
          onClick={() => task('Salvando…', () => save())}
        >
          Salvar série
        </Button>
      </div>
      <details className="seriesPicker">
        <summary>
          <span>
            <small>Série atual · Ep. {num + 1}</small>
            <strong>
              {s.name || 'Sem nome'}
              {e.title ? ' / ' + e.title : ''}
            </strong>
          </span>
          <span>Trocar, criar ou excluir</span>
        </summary>
        <div className="pair">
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
                  setMethod('import')
                  go('roteiro')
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
        </div>
      </details>
      <Tabs className="min-w-0 gap-4" value={step} onValueChange={setStep}>
        <TabsList className="steps" variant="line" aria-label="Etapas do episódio">
          <TabsTrigger value="elenco" data-step="elenco">
            Elenco
          </TabsTrigger>
          <TabsTrigger value="roteiro" data-step="roteiro">
            Roteiro
          </TabsTrigger>
          <TabsTrigger value="cenas" data-step="cenas">
            Cenas
            {scenes.length > 0 && (
              <small>{scenes.length}</small>
            )}
          </TabsTrigger>
          <TabsTrigger value="montar" data-step="montar">
            Gerar
          </TabsTrigger>
        </TabsList>
        <TabsContent value="elenco" className="step">
          <h3>Identidade e elenco · {s.actors.length} personagens</h3>
          <label>
            Nome da série
            <Input value={s.name} maxLength={60} onChange={(ev) => change({ name: ev.target.value })} />
          </label>
          {!s.actors.length && (
            <p className="empty">Ninguém ainda. O elenco sai do roteiro, ou adicione um personagem aqui.</p>
          )}
          {s.actors.map((a, i) => (
            <details key={i}>
              <summary>{a.name || 'Personagem ' + (i + 1)}</summary>
              <label>
                Personagem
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
                    rows={j === 0 ? 7 : 2}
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
              <Button
                onClick={() => task('Criando ' + a.name + '…', () => shoot(actorKey(a), '/personagem', { ...a, visual: visual(s) }), true)}
              >
                {shots[actorKey(a)] ? 'Refazer personagem' : 'Criar personagem'}
              </Button>
              {shots[actorKey(a)] && (
                <figure className="shot">
                  <img src={shots[actorKey(a)].image} alt={'Personagem ' + a.name} />
                  <figcaption>Entendi: {shots[actorKey(a)].lido}</figcaption>
                </figure>
              )}
              <Button
                variant="danger"
                onClick={() => change({ actors: s.actors.filter((_, k) => k !== i) })}
              >
                Remover
              </Button>
            </details>
          ))}
          <div className="actions">
            <Button
              variant="secondary"
              disabled={s.actors.length >= 20}
              onClick={() =>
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
              }
            >
              + Personagem
            </Button>
            <Button variant="secondary" onClick={() => go('roteiro')}>
              Ir para o roteiro
            </Button>
          </div>
        </TabsContent>
        <TabsContent value="roteiro" className="step">
          <div className="storyHeading">
            <h3>Como você quer começar?</h3>
            <p>
              {method === 'ai'
                ? 'Descreva o conflito. A IA sugere título, personagens, lugares e cenas para você revisar.'
                : method === 'manual'
                  ? 'Escreva do seu jeito. O Studio tira do texto o visual, o elenco, as cenas, os lugares e as falas.'
                  : 'Copie o gabarito, cole em qualquer IA com a sua ideia e cole a resposta aqui. Vem tudo: elenco, episódios e cenas.'}
            </p>
          </div>
          <div className="pathChoice" role="group" aria-label="Como criar o roteiro">
            {[
              ['manual', 'Escrever'],
              ['ai', 'Com IA'],
              ['import', 'Importar'],
            ].map(([id, title]) => (
              <Button variant="ghost" key={id} aria-pressed={method === id} onClick={() => setMethod(id)}>
                {title}
              </Button>
            ))}
          </div>
          {num > 0 && (
            <p>Anterior · {s.episodes[num - 1].memory || s.episodes[num - 1].idea || 'Sem resumo'}</p>
          )}
          {method === 'ai' && (
            <label>
              O que acontece neste episódio?
              <Textarea
                rows={6}
                value={e.idea}
                placeholder="Desenho 2D infantil sobre uma coelha detetive que procura a lua perdida…"
                maxLength={2000}
                onChange={(ev) => update({ idea: ev.target.value })}
              />
            </label>
          )}
          {method === 'ai' && models.length > 0 && (
            <>
              <label>
                OpenCode · modelos gratuitos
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
              <small>
                O modelo online recebe ideia, elenco e resumos. Uso limitado à cota gratuita.
              </small>
              <Button
                disabled={!e.idea.trim() || !!busy}
                onClick={() =>
                  task('Escrevendo…', async () => {
                    const { result } = await api<{ result: string }>(root + '/ia', {
                      provider: 'opencode',
                      model,
                      prompt: instruction(s, num),
                    })
                    setJson(result)
                    await parse(result)
                  }, true)
                }
              >
                Gerar roteiro com IA
              </Button>
            </>
          )}
          {method === 'ai' && (
            <>
              {!models.length && (
                <p>OpenCode indisponível. Escreva ou importe um roteiro.</p>
              )}
              {initial.gemini && (
                <details>
                  <summary>Usar Gemini</summary>
                  <Button
                    variant="secondary"
                    disabled={!e.idea.trim()}
                    onClick={async () => {
                      if (
                        (await ask('Enviar ideia, elenco e resumos ao Gemini? Pode consumir a cota da API.','Enviar ao Gemini'))
                      )
                        task('Escrevendo…', async () =>
                          parse(
                            (
                              await api<{ result: string }>(root + '/ia', {
                                prompt: instruction(s, num),
                              })
                            ).result,
                          ),
                          true,
                        )
                    }}
                  >
                    Gerar com Gemini
                  </Button>
                </details>
              )}
            </>
          )}
          {method === 'import' && (
            <>
              <Button
                onClick={() =>
                  task('Copiando…', async () => copy((await api<{ texto: string }>(root + '/gabarito')).texto))
                }
              >
                Copiar gabarito para IA
              </Button>
              <Textarea
                aria-label="Resposta JSON"
                rows={5}
                placeholder="Cole aqui o JSON que a IA respondeu"
                value={json}
                onChange={(ev) => setJson(ev.target.value)}
              />
              <Button variant="secondary" disabled={!json.trim()} onClick={() => parse(json)}>
                Importar JSON
              </Button>
              <small>
                Uma série completa entra como série nova. Um episódio só entra no episódio aberto.
              </small>
              <details>
                <summary>Continuar esta série com outra IA</summary>
                <label>
                  O que acontece neste episódio?
                  <Textarea
                    rows={4}
                    value={e.idea}
                    maxLength={2000}
                    onChange={(ev) => update({ idea: ev.target.value })}
                  />
                </label>
                <Button
                  variant="secondary"
                  disabled={!e.idea.trim()}
                  onClick={() => copy(instruction(s, num))}
                >
                  Copiar pedido deste episódio
                </Button>
              </details>
            </>
          )}
          {method === 'manual' && (
            <>
              <label>
                Roteiro
                <Textarea
                  rows={18}
                  maxLength={40000}
                  value={e.script ?? ''}
                  placeholder={
                    'Título: A lua sumiu\nEstilo: 2D infantil\nPersonagens:\nLia: coelha branca de vestido amarelo\nNico: robô azul de capa vermelha, voz grave\n\n' +
                    '[Cozinha azul à noite, chuva] Lia entra correndo. Câmera aproxima.\nLia (com medo): Tem alguém lá fora!\n[Floresta escura com vagalumes]\nN: Ninguém dormiu naquela noite.'
                  }
                  onChange={(ev) => update({ script: ev.target.value })}
                />
              </label>
              <small>
                [lugar] muda o cenário. Nome: é fala. N: é narração. O resto é ação e câmera. Escreva 2D ou 3D para
                escolher o visual, e Personagens: para descrever o elenco, um por linha.
              </small>
              <Button
                disabled={!e.script?.trim()}
                onClick={() => {
                  const text = e.script ?? ''
                  const { scenes, cast, title, name } = readScript(text, s.actors)
                  const asked = guess(text)
                  if (scenes.length > 100) toast.error('Use até 100 cenas por episódio.')
                  else if (cast.length > 20) toast.error('Use até 20 personagens por série.')
                  else if (scenes.some((c) => c.line.length > 300 || c.action.length > 1000 || (c.place?.length ?? 0) > 500))
                    toast.error('Há uma linha longa demais. Divida falas com mais de 300 caracteres.')
                  else void replace(
                      { scenes, title: title ?? e.title },
                      {
                        name: name ?? (s.name || (title ?? e.title).slice(0, 60)),
                        kind: asked.kind ?? s.kind,
                        style: asked.visual ? restyle(s.style, asked.visual) : s.style,
                        actors: cast,
                      },
                    )
                }}
              >
                Transformar em cenas
              </Button>
            </>
          )}
          <div className="pair">
            <label>
              Visual da série
              <Choice
                label="Visual da série"
                value={visual(s)}
                options={[
                  { value: '3d', label: '3D' },
                  { value: '2d', label: 'Desenho 2D' },
                ]}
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
          <small>O roteiro muda os dois quando diz, por exemplo, “2D infantil” ou “novela em 3D”.</small>
          {(method === 'manual' || scenes.length > 0 || e.title) && (
            <>
              <label>
                Título
                <Input
                  value={e.title}
                  maxLength={80}
                  onChange={(ev) => update({ title: ev.target.value })}
                />
              </label>
              <details>
                <summary>Continuidade da série · opcional</summary>
                <label>
                  Memória para os próximos episódios
                  <Textarea
                    value={e.memory}
                    placeholder="O que aconteceu e o que ficou em aberto?"
                    maxLength={600}
                    onChange={(ev) => update({ memory: ev.target.value })}
                  />
                </label>
              </details>
              <Button
                variant="secondary"
                onClick={() => {
                  if (!scenes.length) update({ scenes: [blank()] })
                  go('cenas')
                }}
              >
                {scenes.length ? 'Revisar cenas' : 'Criar primeira cena'}
              </Button>
            </>
          )}
        </TabsContent>
        <TabsContent value="cenas" className="step">
          <div className="line">
            <h3>Cenas · {scenes.length}</h3>
          </div>
          <p>Descreva o que acontece. O que ficar em automático o Studio lê da sua descrição.</p>
          {!c && (
            <p className="empty">Nenhuma cena ainda. Crie um roteiro ou adicione a primeira cena.</p>
          )}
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
                + Cena
              </Button>
            )}
          </div>
          {c && (
            <section key={at}>
              <div className="line">
                <strong>Cena {at + 1}</strong>
                {c.line.trim() ? (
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
                  onChange={(ev) => scene(at, { line: ev.target.value })}
                />
              </label>
              <div className="pair">
                {(
                  [
                    [
                      'Quem fala',
                      'who',
                      [
                        { value: '', label: 'Automático' },
                        { value: 'N', label: 'Narrador' },
                        ...s.actors.map((a) => ({ value: a.name, label: a.name })),
                      ],
                    ],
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
              {!s.actors.length && <small>Adicione um personagem ao elenco para ver a cena.</small>}
              <Button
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
              {shots[sceneKey] && (
                <figure className="shot">
                  <img src={shots[sceneKey].image} alt={'Prévia da cena ' + (at + 1)} />
                  <figcaption>Entendi: {shots[sceneKey].lido}</figcaption>
                </figure>
              )}
            </section>
          )}
          <Button variant="secondary" onClick={() => go('montar')}>
            Ir para a geração
          </Button>
        </TabsContent>
        <TabsContent value="montar" className="step">
          <h3>Gerar episódio {num + 1}</h3>
          <ul className="checks">
            {(
              [
                ['Título', !!e.title.trim(), 'roteiro'],
                ['Cenas no roteiro', scenes.length > 0, 'roteiro'],
                ['Personagem no elenco', s.actors.length > 0, 'elenco'],
              ] as const
            ).map(([label, ok, target]) => (
              <li key={target + label} data-ok={ok}>
                {ok ? <CircleCheck aria-hidden="true" /> : <Circle aria-hidden="true" />}
                <span>
                  {label}
                  <small>{ok ? 'Pronto' : 'Pendente'}</small>
                </span>
                {!ok && (
                  <Button
                    variant="secondary"
                    aria-label={'Resolver: ' + label}
                    onClick={() => go(target)}
                  >
                    Resolver
                  </Button>
                )}
              </li>
            ))}
          </ul>
          <label className="check">
            <Checkbox checked={subs} onChange={(ev) => setSubs(ev.target.checked)} />{' '}
            Colocar legendas
          </label>
          <Button
            disabled={!ready}
            onClick={() =>
              task('Enfileirando…', () =>
                starting(async () => {
                  await save()
                  await api(root + '/gerar', { titulo: e.title, nicho: s.kind, visual: visual(s), actors: s.actors, scenes, subs })
                  await client.invalidateQueries({ queryKey: ['projetos'] })
                }),
              )
            }
          >
            Gerar episódio
          </Button>
          <small>
            Vozes, animação e legendas são feitas neste PC. O vídeo fica na biblioteca até você decidir publicar.
          </small>
        </TabsContent>
      </Tabs>
    </fieldset>
  )
}
