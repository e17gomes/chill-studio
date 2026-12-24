import {ask} from '../../components/Confirmation'
import {Media} from '../../components/Media'
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api, client, error } from '../../lib/api'
import { CircleCheck, Circle } from 'lucide-react'
import { Choice } from '../../components/Choice'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '../../components/ui/tabs'
import {
  brief,
  episode,
  instruction,
  outline,
  schema,
  series,
  styles,
  type Book,
  type Episode,
  type Scene,
  type Series,
} from './directorPlan'
import './director.css'

const root = '/api/diretor'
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
  const approved = scenes.filter((c) => c.approved && c.clip).length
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
    update({ scenes: scenes.map((v, k) => (i === k ? { ...v, approved: false, ...p } : v)) })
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
  async function replace(p: Partial<Episode>) {
    if (scenes.length && !(await ask('Substituir as cenas e desvincular os clipes deste episódio?','Substituir cenas'))) return
    update(p)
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
      toast.error('Confira o JSON. Use title, memory e scenes com action, line e seconds de 4, 6 ou 8.')
    }
  }
  function add(kids: boolean) {
    edit([...all, series(kids)], all.length, 0)
    reset()
    setStep('elenco')
  }
  async function upload(i: number, f: File) {
    const body = new FormData()
    body.append('file', f)
    const result = await api<Partial<Scene>>(root + '/clipe', body)
    const next = structuredClone(all)
    Object.assign(next[index].episodes[num].scenes[i], result, { approved: false })
    edit(next)
    await save(next)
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
              <small>
                {approved}/{scenes.length}
              </small>
            )}
          </TabsTrigger>
          <TabsTrigger value="montar" data-step="montar">
            Montar
          </TabsTrigger>
        </TabsList>
        <TabsContent value="elenco" className="step">
          <h3>Identidade e elenco · {s.actors.length} personagens</h3>
          <label>
            Nome da série
            <input value={s.name} maxLength={60} onChange={(ev) => change({ name: ev.target.value })} />
          </label>
          {s.kind === 'animacoes' && (
            <Choice
              label="Arte"
              options={styles.slice(1).map((label) => ({ label, value: label }))}
              value={s.style}
              onValueChange={(style) => change({ style })}
            />
          )}
          <label>
            Direção visual
            <input value={s.style} onChange={(ev) => change({ style: ev.target.value })} />
          </label>
          {s.actors.map((a, i) => (
            <details key={i}>
              <summary>{a.name || 'Personagem ' + (i + 1)}</summary>
              {(['name', 'look', 'voice'] as const).map((key, j) => (
                <label key={key}>
                  {['Personagem', 'Aparência, personalidade e relações', 'Voz e interpretação'][j]}
                  <textarea
                    rows={j === 1 ? 3 : 1}
                    value={a[key]}
                    maxLength={500}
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
                className="secondary"
                onClick={() =>
                  copy(
                    s.style +
                      '. Ficha de personagem original em fundo neutro, corpo inteiro, frente e perfil. ' +
                      a.name +
                      '. ' +
                      a.look,
                  )
                }
              >
                Copiar prompt do personagem
              </button>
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
              onClick={() =>
                change({ actors: [...s.actors, { name: 'Novo personagem', look: '', voice: '' }] })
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
                ? 'Descreva o conflito. A IA sugere título, falas e quatro cenas para revisar.'
                : method === 'manual'
                  ? 'Dê um título e escreva uma cena por vez. Você pode usar vídeos que já tem.'
                  : 'Cole um roteiro em JSON ou copie um pedido para usar em outra IA.'}
            </p>
          </div>
          <div className="pathChoice" role="group" aria-label="Como criar o roteiro">
            {[
              ['ai', 'Com IA'],
              ['manual', 'Manual'],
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
                rows={3}
                value={e.idea}
                placeholder={
                  s.kind === 'novelas'
                    ? 'Amora encontra uma fotografia escondida na casa de Bento…'
                    : 'Uma ponte vira um quebra-cabeça…'
                }
                maxLength={600}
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
                A resposta deve conter title, memory e scenes. Cada cena precisa de action, line e
                seconds (4, 6 ou 8).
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
                className={method === 'manual' ? 'primary' : 'secondary'}
                disabled={method === 'manual' && !e.title.trim()}
                onClick={() => {
                  if (!scenes.length) update({ scenes: [{ action: '', line: '', seconds: 8 }] })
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
            <h3>Cenas · {scenes.reduce((a, c) => a + c.seconds, 0)}s</h3>
            <small>
              {approved} de {scenes.length} aprovadas
            </small>
          </div>
          <p>
            Se já tem um vídeo, importe o MP4 abaixo. Para criar um, copie o prompt e use o{' '}
            <a target="_blank" rel="noreferrer" href="https://labs.google/fx/tools/flow">
              Google Flow
            </a>
            . O áudio original é mantido.
          </p>
          {!c && (
            <p className="empty">Nenhuma cena ainda. Crie um roteiro ou adicione a primeira cena.</p>
          )}
          <div className="scenes" role="group" aria-label="Escolher cena">
            {scenes.map((v, i) => (
              <button
                key={i}
                aria-pressed={i === at}
                data-state={v.clip ? (v.approved ? 'approved' : 'review') : 'empty'}
                onClick={() => setCur(i)}
              >
                Cena {i + 1}
                <small>{v.clip ? (v.approved ? 'Aprovada' : 'Revisar') : 'Sem clipe'}</small>
              </button>
            ))}
            {scenes.length < 16 && (
              <button
                className="add"
                onClick={() => {
                  update({ scenes: [...scenes, { action: '', line: '', seconds: 8 }] })
                  setCur(scenes.length)
                }}
              >
                + Cena
              </button>
            )}
          </div>
          {c && (
            <section key={at} className={c.approved ? 'approved' : ''}>
              <div className="line">
                <strong>Cena {at + 1}</strong>
                <Choice
                  label={'Duração da cena ' + (at + 1)}
                  value={String(c.seconds)}
                  options={[4, 6, 8].map((n) => ({ value: String(n), label: n + ' s' }))}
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
                Ação e câmera
                <textarea
                  rows={3}
                  maxLength={1000}
                  value={c.action}
                  onChange={(ev) => scene(at, { action: ev.target.value })}
                />
              </label>
              <label>
                Fala ou narração
                <textarea
                  maxLength={300}
                  value={c.line}
                  onChange={(ev) => scene(at, { line: ev.target.value })}
                />
              </label>
              <button
                className="secondary"
                onClick={() =>
                  copy(
                    brief(s, num) +
                      '\nCena ' +
                      (at + 1) +
                      ' vertical 9:16, ' +
                      c.seconds +
                      ' segundos, sem textos ou legendas. ' +
                      c.action +
                      '\n' +
                      (c.line
                        ? 'Áudio em português brasileiro: ' + c.line
                        : 'Sem falas, apenas som ambiente.'),
                  )
                }
              >
                Copiar prompt da cena
              </button>
              <label>
                {c.clip ? 'Trocar MP4' : 'Importar MP4'}
                <input
                  type="file"
                  accept="video/mp4"
                  onChange={(ev) => {
                    const f = ev.target.files?.[0]
                    ev.target.value = ''
                    if (f) task('Importando…', () => upload(at, f))
                  }}
                />
              </label>
              {c.clip && (
                <>
                  <Media controls preload="metadata" key={c.clip} src={root + '/clipe/' + c.clip} />
                  <small>
                    {c.duration?.toFixed(1)}s · {c.audio ? 'Áudio original' : 'Sem áudio'}
                  </small>
                  <label className="check">
                    <input
                      type="checkbox"
                      checked={!!c.approved}
                      onChange={(ev) => scene(at, { approved: ev.target.checked })}
                    />{' '}
                    Aprovar cena
                  </label>
                </>
              )}
            </section>
          )}
          <button className="secondary" onClick={() => go('montar')}>
            Ir para a montagem
          </button>
        </TabsContent>
        <TabsContent value="montar" className="step">
          <h3>Montagem do episódio {num + 1}</h3>
          <ul className="checks">
            {(
              [
                ['Título', !!e.title.trim(), 'roteiro'],
                ['Cenas no roteiro', scenes.length > 0, 'roteiro'],
                [
                  approved + ' de ' + scenes.length + ' cenas aprovadas',
                  scenes.length > 0 && approved === scenes.length,
                  'cenas',
                ],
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
            Legendar pelas falas do roteiro
          </label>
          <button
            className="primary"
            disabled={!e.title.trim() || !scenes.length || approved !== scenes.length}
            onClick={() =>
              task('Enfileirando…', async () => {
                await save()
                await api(root + '/montar', { titulo: e.title, nicho: s.kind, scenes, subs })
                await client.invalidateQueries({ queryKey: ['projetos'] })
                toast.success('Montagem adicionada à biblioteca.')
              })
            }
          >
            Montar episódio
          </button>
          <small>
            Preencha o título e aprove todos os clipes. A montagem fica na biblioteca até você decidir
            publicar.
          </small>
        </TabsContent>
      </Tabs>
    </fieldset>
  )
}
