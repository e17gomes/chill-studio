import {ask} from '../../components/Confirmation'
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api, client, error } from '../../lib/api'
import { CircleCheck, Circle } from 'lucide-react'
import { Choice } from '../../components/Choice'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '../../components/ui/tabs'
import {
  cameras,
  episode,
  instruction,
  moods,
  moves,
  outline,
  readScript,
  schema,
  series,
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
  const [method, setMethod] = useState(models.length ? 'ai' : 'manual')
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
  const actorKey = (a: Actor) => JSON.stringify([a.name, a.look, a.voice])
  const sceneKey = JSON.stringify([s.actors, scenes.slice(0, at + 1)])
  const ready = !!e.title.trim() && scenes.length > 0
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
  async function task(label: string, fn: () => Promise<void>) {
    setBusy(label)
    try {
      await fn()
    } catch (err) {
      error(err)
    } finally {
      setBusy('')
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
  async function replace({ actors = [], ...p }: Partial<Episode> & { actors?: Actor[] }) {
    if (scenes.length && !(await ask('Substituir as cenas deste episódio?','Substituir cenas'))) return
    const fresh = actors.filter((a) => !s.actors.some((b) => b.name.toLowerCase() === a.name.toLowerCase()))
    change({
      actors: [...s.actors, ...fresh].slice(0, 20),
      episodes: s.episodes.map((v, i) => (i === num ? { ...e, ...p } : v)),
    })
    if (fresh.length) toast.message('Novos no elenco: ' + fresh.map((a) => a.name).join(', '))
    reset()
    go('cenas')
  }
  async function parse(text: string) {
    try {
      await replace(
        schema.parse(
          JSON.parse(
            text
              .trim()
              .replace(/^```(?:json)?/i, '')
              .replace(/```$/, ''),
          ),
        ),
      )
    } catch {
      toast.error('Confira o JSON. Use title, memory e scenes com action e line.')
    }
  }
  function add(kids: boolean) {
    edit([...all, series(kids)], all.length, 0)
    reset()
    setStep('elenco')
  }
  const opts = (items: string[]) => items.map((label, i) => ({ label, value: String(i) }))
  return (
    <fieldset className="director panel" disabled={!!busy}>
      <div className="line head">
        <h2>Diretor</h2>
        <small role="status" data-dirty={dirty || !!busy}>
          {busy || (dirty ? 'Alterações pendentes' : version ? 'Salvo neste PC' : 'Exemplo local')}
        </small>
        <button
          className={dirty ? 'primary' : 'secondary'}
          onClick={() => task('Salvando…', () => save())}
        >
          Salvar série
        </button>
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
          <span>Trocar ou criar</span>
        </summary>
        <div className="pair">
          <div>
            <label>
              Série
              <Choice
                label="Série"
                value={String(index)}
                options={opts(all.map((a, i) => i + 1 + ' · ' + a.name))}
                onValueChange={(v) => {
                  setIndex(+v)
                  setNum(all[+v].episodes.length - 1)
                  setStep(all[+v].episodes.at(-1)?.scenes.length ? 'cenas' : 'roteiro')
                  reset()
                }}
              />
            </label>
            <div className="new">
              <button onClick={() => add(false)}>+ Novela</button>
              <button onClick={() => add(true)}>+ Infantil</button>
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
              <button
                onClick={() => {
                  change({ episodes: [...s.episodes, episode()] }, s.episodes.length)
                  reset()
                  setStep('roteiro')
                }}
              >
                + Episódio
              </button>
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
            <input value={s.name} maxLength={60} onChange={(ev) => change({ name: ev.target.value })} />
          </label>
          {s.actors.map((a, i) => (
            <details key={i}>
              <summary>{a.name || 'Personagem ' + (i + 1)}</summary>
              <label>
                Personagem
                <input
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
                  <textarea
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
              <button
                className="primary"
                onClick={() => task('Criando ' + a.name + '…', () => shoot(actorKey(a), '/personagem', a))}
              >
                {shots[actorKey(a)] ? 'Refazer personagem' : 'Criar personagem'}
              </button>
              {shots[actorKey(a)] && (
                <figure className="shot">
                  <img src={shots[actorKey(a)].image} alt={'Personagem ' + a.name} />
                  <figcaption>Entendi: {shots[actorKey(a)].lido}</figcaption>
                </figure>
              )}
              {i >= 2 && (
                <button
                  className="secondary"
                  onClick={() => change({ actors: s.actors.filter((_, k) => k !== i) })}
                >
                  Remover
                </button>
              )}
            </details>
          ))}
          <div className="actions">
            <button
              className="secondary"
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
            </button>
            <button className="secondary" onClick={() => go('roteiro')}>
              Ir para o roteiro
            </button>
          </div>
        </TabsContent>
        <TabsContent value="roteiro" className="step">
          <div className="storyHeading">
            <h3>Como você quer começar?</h3>
            <p>
              {method === 'ai'
                ? 'Descreva o conflito. A IA sugere título, personagens, lugares e cenas para você revisar.'
                : method === 'manual'
                  ? 'Escreva como um roteiro. O Studio separa as cenas, os lugares e as falas.'
                  : 'Cole um roteiro em JSON ou copie um pedido para usar em outra IA.'}
            </p>
          </div>
          <div className="pathChoice" role="group" aria-label="Como criar o roteiro">
            {[
              ['ai', 'Com IA'],
              ['manual', 'Escrever'],
              ['import', 'Importar'],
            ].map(([id, title]) => (
              <button key={id} aria-pressed={method === id} onClick={() => setMethod(id)}>
                {title}
              </button>
            ))}
          </div>
          {num > 0 && (
            <p>Anterior · {s.episodes[num - 1].memory || s.episodes[num - 1].idea || 'Sem resumo'}</p>
          )}
          {method !== 'manual' && (
            <label>
              O que acontece neste episódio?
              <textarea
                rows={6}
                value={e.idea}
                placeholder={
                  s.kind === 'novelas'
                    ? 'Amora encontra uma fotografia escondida na casa de Bento…'
                    : 'Uma ponte vira um quebra-cabeça…'
                }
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
              <button
                className="primary"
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
                  })
                }
              >
                Gerar roteiro com IA
              </button>
            </>
          )}
          {method === 'ai' && (
            <>
              {!models.length && (
                <p>OpenCode indisponível. Use o exemplo local ou importe um roteiro.</p>
              )}
              <button
                className="secondary"
                onClick={() => {
                  const demo = outline(s, num)
                  replace({
                    ...demo,
                    title:
                      demo.title || (s.kind === 'novelas' ? 'A foto escondida' : 'A ponte misteriosa'),
                  })
                }}
              >
                Experimentar com 4 cenas de exemplo
              </button>
              <small>O exemplo usa uma história fixa e funciona sem internet.</small>
              {initial.gemini && (
                <details>
                  <summary>Usar Gemini</summary>
                  <button
                    className="secondary"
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
                        )
                    }}
                  >
                    Gerar com Gemini
                  </button>
                </details>
              )}
            </>
          )}
          {method === 'import' && (
            <>
              <button
                className="secondary"
                disabled={!e.idea.trim()}
                onClick={() => copy(instruction(s, num))}
              >
                Copiar pedido para IA
              </button>
              <small>
                A resposta deve conter title, memory e scenes. Cada cena precisa de action e line.
              </small>
              <textarea
                aria-label="Resposta JSON"
                rows={5}
                placeholder="Cole aqui o JSON da IA"
                value={json}
                onChange={(ev) => setJson(ev.target.value)}
              />
              <button className="secondary" disabled={!json.trim()} onClick={() => parse(json)}>
                Importar roteiro
              </button>
            </>
          )}
          {method === 'manual' && (
            <>
              <label>
                Roteiro
                <textarea
                  rows={18}
                  maxLength={40000}
                  value={e.script ?? ''}
                  placeholder={
                    '[Cozinha azul à noite, chuva] ' + s.actors[0].name + ' entra correndo. Câmera aproxima.\n' +
                    s.actors[0].name + ' (com medo): Tem alguém lá fora!\n[Floresta escura com vagalumes]\nN: Ninguém dormiu naquela noite.'
                  }
                  onChange={(ev) => update({ script: ev.target.value })}
                />
              </label>
              <small>
                [lugar] muda o cenário. Nome: é fala. N: é narração. O resto é ação e câmera. Nomes novos entram no
                elenco.
              </small>
              <button
                className="primary"
                disabled={!e.script?.trim()}
                onClick={() => {
                  const { scenes, added } = readScript(e.script ?? '', s.actors)
                  if (scenes.length > 100) toast.error('Use até 100 cenas por episódio.')
                  else if (s.actors.length + added.length > 20) toast.error('Use até 20 personagens por série.')
                  else if (scenes.some((c) => c.line.length > 300 || c.action.length > 1000 || (c.place?.length ?? 0) > 500))
                    toast.error('Há uma linha longa demais. Divida falas com mais de 300 caracteres.')
                  else void replace({ scenes, actors: added })
                }}
              >
                Transformar em cenas
              </button>
            </>
          )}
          {(method === 'manual' || scenes.length > 0 || e.title) && (
            <>
              <label>
                Título
                <input
                  value={e.title}
                  maxLength={80}
                  onChange={(ev) => update({ title: ev.target.value })}
                />
              </label>
              <details>
                <summary>Continuidade da série · opcional</summary>
                <label>
                  Memória para os próximos episódios
                  <textarea
                    value={e.memory}
                    placeholder="O que aconteceu e o que ficou em aberto?"
                    maxLength={600}
                    onChange={(ev) => update({ memory: ev.target.value })}
                  />
                </label>
              </details>
              <button
                className="secondary"
                onClick={() => {
                  if (!scenes.length) update({ scenes: [blank()] })
                  go('cenas')
                }}
              >
                {scenes.length ? 'Revisar cenas' : 'Criar primeira cena'}
              </button>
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
              <button
                key={i}
                aria-pressed={i === at}
                onClick={() => setCur(i)}
              >
                Cena {i + 1}
                <small>{v.place || v.line || v.action || 'Vazia'}</small>
              </button>
            ))}
            {scenes.length < 100 && (
              <button
                className="add"
                onClick={() => {
                  update({ scenes: [...scenes, blank()] })
                  setCur(scenes.length)
                }}
              >
                + Cena
              </button>
            )}
          </div>
          {c && (
            <section key={at}>
              <div className="line">
                <strong>Cena {at + 1}</strong>
                <Choice
                  label={'Duração da cena ' + (at + 1)}
                  value={String(c.seconds)}
                  options={[0, 4, 6, 8].map((n) => ({
                    value: String(n),
                    label: n ? 'Mínimo ' + n + ' s' : 'Pela fala',
                  }))}
                  onValueChange={(v) => scene(at, { seconds: +v })}
                />
                <button
                  className="secondary"
                  aria-label="Remover cena"
                  onClick={async () => {
                    if ((await ask('Retirar esta cena do episódio?','Retirar cena')))
                      update({ scenes: scenes.filter((_, k) => at !== k) })
                  }}
                >
                  ×
                </button>
              </div>
              <label>
                Lugar
                <input
                  value={c.place ?? ''}
                  maxLength={500}
                  placeholder={at ? 'Mesmo lugar da cena anterior' : 'Cozinha com paredes azuis, noite de chuva'}
                  onChange={(ev) => scene(at, { place: ev.target.value })}
                />
              </label>
              <label>
                O que acontece
                <textarea
                  rows={5}
                  maxLength={1000}
                  value={c.action}
                  placeholder={s.actors[0].name + ' entra correndo, assustada. Câmera aproxima.'}
                  onChange={(ev) => scene(at, { action: ev.target.value })}
                />
              </label>
              <label>
                Fala ou narração
                <textarea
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
                      <input
                        type="checkbox"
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
              <button
                className="primary"
                onClick={() =>
                  task('Montando o quadro…', () =>
                    shoot(sceneKey, '/previa', { actors: s.actors, scenes: scenes.slice(0, at + 1), index: at }),
                  )
                }
              >
                Ver esta cena
              </button>
              {shots[sceneKey] && (
                <figure className="shot">
                  <img src={shots[sceneKey].image} alt={'Prévia da cena ' + (at + 1)} />
                  <figcaption>Entendi: {shots[sceneKey].lido}</figcaption>
                </figure>
              )}
            </section>
          )}
          <button className="secondary" onClick={() => go('montar')}>
            Ir para a geração
          </button>
        </TabsContent>
        <TabsContent value="montar" className="step">
          <h3>Gerar episódio {num + 1}</h3>
          <ul className="checks">
            {(
              [
                ['Título', !!e.title.trim(), 'roteiro'],
                ['Cenas no roteiro', scenes.length > 0, 'roteiro'],
              ] as const
            ).map(([label, ok, target]) => (
              <li key={target + label} data-ok={ok}>
                {ok ? <CircleCheck aria-hidden="true" /> : <Circle aria-hidden="true" />}
                <span>
                  {label}
                  <small>{ok ? 'Pronto' : 'Pendente'}</small>
                </span>
                {!ok && (
                  <button
                    className="secondary"
                    aria-label={'Resolver: ' + label}
                    onClick={() => go(target)}
                  >
                    Resolver
                  </button>
                )}
              </li>
            ))}
          </ul>
          <label className="check">
            <input type="checkbox" checked={subs} onChange={(ev) => setSubs(ev.target.checked)} />{' '}
            Colocar legendas
          </label>
          <button
            className="primary"
            disabled={!ready}
            onClick={() =>
              task('Enfileirando…', async () => {
                await save()
                await api(root + '/gerar', { titulo: e.title, nicho: s.kind, actors: s.actors, scenes, subs })
                await client.invalidateQueries({ queryKey: ['projetos'] })
                toast.success('Episódio na fila. Acompanhe na biblioteca.')
              })
            }
          >
            Gerar episódio
          </button>
          <small>
            Vozes, animação e legendas são feitas neste PC. O vídeo fica na biblioteca até você decidir publicar.
          </small>
        </TabsContent>
      </Tabs>
    </fieldset>
  )
}
