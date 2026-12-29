import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { toast } from 'sonner'
import { ArrowDown, ArrowUp, Clapperboard, Lightbulb, PenLine, Save } from 'lucide-react'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Textarea } from '../../components/ui/textarea'
import { Checkbox } from '../../components/ui/checkbox'
import { Switch } from '../../components/ui/switch'
import { Choice } from '../../components/Choice'
import { ask } from '../../components/Confirmation'
import { api, client, copy, error, starting } from '../../lib/api'
import { dollars } from './AiVideo'
import { ChartEditor } from './ChartEditor'
import { Identity } from './Identity'
import { addAfter, clock, count, LONG, moveChapter, PACE, role, spoken, weakChapters, type Script, type Take, type Visual } from './darkScript'

type Skill = {
  id: string; nome: string; publico: string; promessa: string; tom: string; estruturas: string[]; cuidado: string; imagem: string; trilha: string
  narracao: string; cor: string; fonte: string; voz: string; tratamento: string; corte: number; fatos: boolean; propria: boolean; feitos: number
}
type Info = { receitas: Skill[]; gemini: boolean; fal: boolean; preco: number | null; precoReferencia: number | null; precoVoz: number; rascunhos: { id: string; titulo: string; data: number }[]; vozes: { value: string; label: string }[] }
type Topic = { tema: string; gancho?: string; pesquisa?: string }
type Written = { partes?: Script[]; pedido?: string; estrutura?: string; fontes?: [string, string][]; conta?: string }
type Draft = { receita: string; topic: Topic; partes: Script[]; origin: Written; segundos: number; tela: string; visual: Visual; referencias: string[] }
const blank: Visual = { estilo: '', fichas: [] }
const token = () => crypto.randomUUID().replaceAll('-', '')
const route = '/api/dark'

/** O que costuma derrubar a retenção e dá para ver no texto, antes de gastar tempo montando. */
function weak(s: Script, last: boolean) {
  const hook = s.cenas[0].fala.split(/(?<=[.!?…])\s/)[0]
  const long = s.cenas.flatMap((c, i) => (count(c.fala) > (s.capitulos?.length ? 34 : 26) ? [i + 1] : []))
  const turns = s.cenas.filter((c, i) => i && c.virada).length
  return [
    count(hook) > 12 && `O gancho tem ${count(hook)} palavras. Até 12 prende melhor.`,
    /^(olá|oi|hoje|neste vídeo|nesse vídeo|você sabia|bem-vind)/i.test(hook) && 'O gancho começa com aquecimento. Corte até a parte estranha.',
    !s.chamada.trim() && 'Falta a chamada na tela. Quem vê sem som pode passar direto.',
    count(s.chamada) > 6 && 'A chamada na tela tem mais de 6 palavras.',
    !turns && 'Nenhuma cena marcada como virada. Marque onde a história muda.',
    long.length > 0 && `Fala longa demais na cena ${long.join(', ')}. Divida ou corte.`,
    count(s.cta) > 18 && 'O fechamento está longo. Uma frase basta.',
    !last && !s.cta.trim() && 'Esta parte não diz o que a próxima responde.',
    /curt[ae]|deixa? o like|comente? (sim|eu|aqui)|marque? (um|seu)|compartilh/i.test(s.cta) && 'O fechamento pede curtida, comentário pronto ou compartilhamento. As redes reduzem o alcance disso.',
    ...weakChapters(s),
  ].filter((x) => typeof x === 'string')
}

export default function Dark() {
  const { data, isError } = useQuery({ queryKey: ['dark'], queryFn: () => api<Info>(route) })
  if (!data?.receitas)
    return (
      <p className="panel" role={isError ? 'alert' : 'status'}>
        {isError ? 'Não foi possível abrir o Canal dark.' : 'Abrindo canais…'}
      </p>
    )
  return <Factory info={data} />
}

function Factory({ info }: { info: Info }) {
  const go = useNavigate()
  const [skill, setSkill] = useState(info.receitas[0].id)
  const [focus, setFocus] = useState('')
  const [topics, setTopics] = useState<Topic[]>([])
  const [marked, mark] = useState<string[]>([])
  const [topic, setTopic] = useState<Topic>({ tema: '', pesquisa: '' })
  const [scripts, setScripts] = useState<Script[]>([])
  const [part, setPart] = useState(0)
  const [cta, setCta] = useState('auto')
  const [parts, setParts] = useState('1')
  const script: Script | undefined = scripts[part]
  const setScript = (s: Script) => setScripts((all) => all.map((x, i) => (i === part ? s : x)))
  const reset = () => { setScripts([]); setPart(0); setOrigin({ conta: token() }); setDraft('') }
  const [origin, setOrigin] = useState<Written>(() => ({ conta: token() }))
  const [answer, setAnswer] = useState('')
  const [seconds, setSeconds] = useState('60')
  const [voice, setVoice] = useState('')
  const [images, setImages] = useState('')
  const [music, setMusic] = useState(true)
  const [busy, wait] = useState('')
  const [screen, setScreen] = useState('vertical')
  const [check, setCheck] = useState(false)
  const [visual, setVisual] = useState(blank)
  const [photos, setPhotos] = useState<string[]>([])
  const [draft, setDraft] = useState('')
  const [open, setOpen] = useState(0)
  const [limit, setLimit] = useState(() => localStorage.getItem('chill.limite') ?? '5')
  const rec = info.receitas.find((r) => r.id === skill) ?? info.receitas[0]
  const voices = [...(info.gemini ? [{ value: 'gemini', label: 'Gemini · ' + rec.voz + ', com emoção' }] : []), ...info.vozes]
  const voz = voices.some((v) => v.value === voice) ? voice : voices[0].value
  const imagens = info.preco === null ? 'aberto' : images || 'misto'
  const segundos = Number(seconds)
  const isLong = LONG.includes(segundos)
  const episodes = isLong ? 1 : Number(parts)
  const limite = limit.trim() && Number(limit) >= 0 ? Number(limit) : null
  const options = { receita: rec.id, segundos, voz, imagens, trilha: music, tela: screen, revisar: check, visual, referencias: photos, limite }
  const price = (photos.length ? info.precoReferencia : info.preco) ?? 0
  const scenes = scripts.length ? scripts.reduce((n, s) => n + s.cenas.filter((c) => !c.grafico).length, 0) : Math.round(segundos / (isLong ? 6 : 4)) * episodes
  const talk = scripts.length ? scripts.reduce((n, s) => n + spoken(s.cenas) + count(s.cta) / PACE, 0) : segundos * episodes
  const paid = (videos: number) => Math.ceil(videos * ((imagens === 'aberto' ? 0 : scenes * price) + (voz === 'gemini' ? talk * info.precoVoz : 0)) * 100 - 1e-6) / 100
  const sent = [
    voz === 'gemini' ? 'a narração vai para o Gemini' : voz !== 'local' && 'a narração vai para a voz online da Microsoft',
    imagens !== 'aberto' && 'a descrição das imagens vai para ' + (info.fal ? 'a fal' : 'o Gemini'),
    imagens !== 'ia' && 'os termos de busca vão para a Wikipédia e o Openverse',
  ].filter(Boolean).join('; ')

  async function work(label: string, action: () => Promise<unknown>) {
    wait(label)
    try {
      await action()
    } catch (e) {
      error(e)
    } finally {
      wait('')
    }
  }
  function choose(id: string) {
    setSkill(id)
    setTopics([])
    mark([])
    reset()
  }
  function receive(x: Written) {
    setOrigin((o) => ({ ...o, ...x }))
    if (x.partes) {
      setScripts(x.partes)
      setPart(0)
      setOpen(0)
      const fichas = x.partes[0].fichas ?? []
      // As fichas que a pessoa já escreveu valem mais que as da IA.
      if (fichas.length) setVisual((v) => (v.fichas.length ? v : { ...v, fichas }))
    }
  }
  const write = (extra: object) => api<Written>(route + '/roteiro', { receita: rec.id, segundos, cta, partes: episodes, conta: origin.conta, limite, ...topic, ...extra })
  const change = (i: number, value: Partial<Take>) =>
    script && setScript({ ...script, cenas: script.cenas.map((c, k) => (k === i ? { ...c, ...value } : c)) })
  const confirmed = (videos: number) =>
    !paid(videos) || ask(`Gasto máximo estimado: ${dollars(paid(videos))} entre imagens e voz, cobrado na sua conta ${info.fal ? 'da fal e do Google' : 'do Google'}.`, 'Gerar e aceitar o gasto')
  async function send(path: string, body: object, videos: number) {
    if (!(await confirmed(videos))) return
    localStorage.setItem('chill.limite', limit)
    await starting(() => api(route + path, { ...options, ...body }), videos > 1 ? `${videos} vídeos na fila. Acompanhe em Meus vídeos.` : undefined)
    await Promise.all(['projetos', 'dark'].map((k) => client.invalidateQueries({ queryKey: [k] })))
    await go({ to: '/' })
  }
  async function saveDraft() {
    const dados: Draft = { receita: rec.id, topic, partes: scripts, origin, segundos, tela: screen, visual, referencias: photos }
    const { id } = await api<{ id: string }>(route + '/rascunho', { id: draft || undefined, dados })
    setDraft(id)
    await client.invalidateQueries({ queryKey: ['dark'] })
    toast.success('Roteiro salvo.')
  }
  async function openDraft(id: string) {
    if (scripts.length && !(await ask('Abrir o roteiro salvo substitui o que está na tela.', 'Substituir'))) return
    await work('Abrindo roteiro…', async () => {
      const d = await api<Draft>(route + '/rascunho/' + id)
      if (info.receitas.some((r) => r.id === d.receita)) setSkill(d.receita)
      setTopic(d.topic)
      setScripts(d.partes)
      setPart(0)
      setOpen(0)
      setOrigin({ ...d.origin, conta: d.origin.conta ?? token() })
      setSeconds(String(d.segundos))
      setScreen(d.tela)
      setVisual(d.visual)
      setPhotos(d.referencias)
      setDraft(id)
    })
  }
  const words = script ? script.cenas.reduce((n, c) => n + count(c.fala), count(script.cta)) : 0
  const warnings = script ? weak(script, part === scripts.length - 1) : []

  const scene = (c: Take, i: number) => {
    const chapter = !!script?.capitulos?.length
    const few = chapter ? script!.cenas.filter((x) => x.capitulo === c.capitulo).length <= 3 : (script?.cenas.length ?? 0) <= 3
    return (
      <div key={i} className="grid gap-2 border border-border rounded-xl p-3">
        <label>
          {chapter ? `${role(script!.cenas, i)} · fala ${i + 1}` : `Fala ${i + 1}`}
          <Textarea rows={2} maxLength={500} value={c.fala} onChange={(e) => change(i, { fala: e.target.value })} />
        </label>
        {i > 0 && (
          <label className="flex! items-center gap-2 cursor-pointer">
            <Checkbox checked={!!c.virada} onChange={(e) => change(i, { virada: e.target.checked })} />
            Virada: impacto de som e imagem
          </label>
        )}
        <details>
          <summary className="cursor-pointer text-sm">{c.grafico ? 'Animação · ' + (c.grafico.titulo || 'sem título') : <>Imagem · {(c.tipo === 'real' && imagens !== 'ia') || imagens === 'aberto' ? c.busca || 'sem busca' : 'gerada por IA'}</>}</summary>
          <div className="grid gap-2 pt-2">
            <ChartEditor value={c.grafico} receita={rec.id} onChange={(grafico) => change(i, { grafico })} />
            {!c.grafico && (
              <>
                <Choice label={'Tipo da imagem ' + (i + 1)} value={c.tipo} onValueChange={(v) => change(i, { tipo: v as Take['tipo'] })}
                  options={[{ value: 'real', label: 'Foto real primeiro' }, { value: 'gerada', label: 'Imagem de IA primeiro' }]} />
                <label>
                  Artigos da Wikipédia com a foto, em inglês, separados por |
                  <Input value={c.busca} maxLength={160} onChange={(e) => change(i, { busca: e.target.value })} />
                </label>
                <label>
                  Descrição para a IA desenhar
                  <Textarea rows={2} maxLength={700} value={c.imagem} onChange={(e) => change(i, { imagem: e.target.value })} />
                </label>
              </>
            )}
            <div className="flex flex-wrap gap-2">
              {chapter && <Button type="button" variant="ghost" onClick={() => setScript(addAfter(script!, i))}>Adicionar cena depois</Button>}
              <Button type="button" variant="ghost" disabled={few} onClick={() => setScript({ ...script!, cenas: script!.cenas.filter((_, k) => k !== i) })}>Remover cena</Button>
            </div>
          </div>
        </details>
      </div>
    )
  }

  return (
    <fieldset className="quick panel border-solid m-0" disabled={!!busy} aria-busy={!!busy}>
      <div className="editor min-w-0">
        <label>
          Canal
          <Choice label="Canal" value={rec.id} onValueChange={choose}
            options={info.receitas.map((r) => ({ value: r.id, label: r.nome + (r.feitos ? ` · ${r.feitos} ${r.feitos === 1 ? 'vídeo' : 'vídeos'}` : '') }))} />
        </label>
        <p>{rec.promessa} {rec.publico}</p>
        <Skills rec={rec} info={info} work={work} choose={choose} />

        {info.rascunhos.length > 0 && (
          <details className="voicesBox">
            <summary>Roteiros salvos · {info.rascunhos.length}</summary>
            <ul className="grid gap-2 m-0 p-0 pt-3 list-none">
              {info.rascunhos.map((d) => (
                <li key={d.id} className="line">
                  <span className="flex-1 min-w-0 text-sm">{d.titulo} · {new Date(d.data * 1000).toLocaleDateString('pt-BR')}</span>
                  <Button type="button" variant="ghost" aria-label={'Abrir roteiro ' + d.titulo} onClick={() => void openDraft(d.id)}>Abrir</Button>
                  <Button type="button" variant="ghost" aria-label={'Apagar roteiro ' + d.titulo}
                    onClick={async () => {
                      if (!(await ask(`Apagar o roteiro salvo “${d.titulo}”?`, 'Apagar roteiro'))) return
                      await work('Apagando…', async () => { await api(`${route}/rascunho/${d.id}/apagar`, {}); if (draft === d.id) setDraft(''); await client.invalidateQueries({ queryKey: ['dark'] }) })
                    }}>
                    Apagar
                  </Button>
                </li>
              ))}
            </ul>
          </details>
        )}

        <div className="storyHeading"><h3>1. Tema</h3></div>
        {info.gemini && (
          <div className="saveStyle">
            <Input aria-label="Foco dos temas" placeholder="Foco opcional: Brasil, anos 80, mar…" maxLength={300} value={focus} onChange={(e) => setFocus(e.target.value)} />
            <Button type="button" variant="secondary"
              onClick={() => work('Buscando temas…', async () => { setTopics((await api<{ temas: Topic[] }>(route + '/temas', { receita: rec.id, foco: focus, conta: origin.conta })).temas); mark([]) })}>
              <Lightbulb />
              Sugerir temas
            </Button>
          </div>
        )}
        {topics.length > 0 && (
          <ul className="grid gap-2 m-0 p-0 list-none">
            {topics.map((t) => (
              <li key={t.tema} className="line border border-border rounded-xl px-3 py-2">
                <Checkbox aria-label={'Marcar ' + t.tema} checked={marked.includes(t.tema)}
                  onChange={(e) => mark(e.target.checked ? [...marked, t.tema] : marked.filter((x) => x !== t.tema))} />
                <div className="min-w-0 flex-1">
                  <strong className="text-sm">{t.tema}</strong>
                  {t.gancho && <p>“{t.gancho}”</p>}
                </div>
                <Button type="button" variant="ghost" onClick={() => { setTopic({ tema: t.tema, pesquisa: t.pesquisa }); reset() }}>Usar</Button>
              </li>
            ))}
          </ul>
        )}
        {marked.length > 0 && (
          <div className="line flex-wrap">
            <small>Em lote, a IA escreve e monta sem você revisar o roteiro. Assista antes de publicar.</small>
            <Button type="button" onClick={() => work('Enviando…', () => send('/lote', { temas: topics.filter((t) => marked.includes(t.tema)).map(({ tema, pesquisa }) => ({ tema, pesquisa })), cta, partes: episodes }, marked.length))}>
              Gerar {marked.length * episodes} {marked.length * episodes === 1 ? 'vídeo' : 'vídeos'}
            </Button>
          </div>
        )}
        <label>
          Tema do vídeo
          <Input value={topic.tema} maxLength={200} placeholder="O sumiço dos faroleiros das Ilhas Flannan" onChange={(e) => setTopic({ ...topic, tema: e.target.value })} />
        </label>
        {rec.fatos && (
          <label>
            Artigo da Wikipédia com os fatos{info.gemini && ' · opcional'}
            <Input value={topic.pesquisa ?? ''} maxLength={200} placeholder="Ilhas Flannan | Flannan Isles" onChange={(e) => setTopic({ ...topic, pesquisa: e.target.value })} />
          </label>
        )}

        <div className="storyHeading"><h3>2. Roteiro</h3></div>
        <div className="flex flex-wrap gap-2">
          {info.gemini && (
            <Button type="button" variant="secondary" disabled={!topic.tema.trim()} onClick={() => work('Escrevendo roteiro…', async () => receive(await write({ modo: 'ia' })))}>
              <PenLine />
              {script ? 'Escrever de novo' : 'Escrever roteiro'}
            </Button>
          )}
          <Button type="button" variant={info.gemini ? 'ghost' : 'secondary'} disabled={!topic.tema.trim()}
            onClick={() => work('Pesquisando fatos…', async () => { const x = await write({ modo: 'pedido' }); receive(x); await copy(x.pedido!) })}>
            Copiar pedido para outra IA
          </Button>
        </div>
        {!script && (
          <>
            <label>
              Resposta da outra IA
              <Textarea rows={3} maxLength={250000} placeholder="Cole aqui o que o ChatGPT, Claude ou Gemini respondeu" value={answer} onChange={(e) => setAnswer(e.target.value)} />
            </label>
            {answer.trim() && (
              <Button type="button" variant="secondary" onClick={() => work('Lendo resposta…', async () => { receive(await write({ modo: 'colar', resposta: answer })); setAnswer('') })}>
                Usar resposta
              </Button>
            )}
          </>
        )}
        {scripts.length > 1 && (
          <div className="pathChoice" role="group" aria-label="Parte da série">
            {scripts.map((_, i) => <Button key={i} type="button" variant={i === part ? 'secondary' : 'ghost'} aria-pressed={i === part} onClick={() => setPart(i)}>Parte {i + 1}</Button>)}
          </div>
        )}
        {script && (
          <>
            <div role="status">
              <strong className="text-sm">{warnings.length ? 'Pontos que podem fazer sair do vídeo' : 'Raio-x: gancho, viradas e fechamento no lugar'}</strong>
              {warnings.length > 0 && <ul className="list-disc pl-5 m-0">{warnings.map((x) => <li key={x}><p>{x}</p></li>)}</ul>}
            </div>
            {script.ganchos.length > 0 && (
              <details className="voicesBox" open>
                <summary>Trocar o gancho</summary>
                <ul className="grid gap-2 m-0 p-0 pt-3 list-none">
                  {script.ganchos.map((g, i) => (
                    <li key={g} className="line">
                      <p className="flex-1 min-w-0">{g}</p>
                      <Button type="button" variant="ghost" aria-label={'Usar gancho: ' + g}
                        onClick={() => setScript({ ...script, ganchos: script.ganchos.map((x, k) => (k === i ? script.cenas[0].fala : x)), cenas: script.cenas.map((c, k) => (k ? c : { ...c, fala: g })) })}>
                        Usar
                      </Button>
                    </li>
                  ))}
                </ul>
              </details>
            )}
            <label>
              Chamada na tela, no começo
              <Input value={script.chamada} maxLength={60} onChange={(e) => setScript({ ...script, chamada: e.target.value })} />
            </label>
            <label>
              Título
              <Input value={script.titulo} maxLength={100} onChange={(e) => setScript({ ...script, titulo: e.target.value })} />
            </label>
            {script.capitulos?.length ? (
              script.capitulos.map((titulo, k) => (
                <Chapter key={k} script={script} k={k} titulo={titulo} open={open === k} toggle={() => setOpen(open === k ? -1 : k)} setScript={setScript}
                  move={(step) => { setScript(moveChapter(script, k, step)); setOpen(k + step) }}>
                  {script.cenas.map((c, i) => c.capitulo === k && scene(c, i))}
                </Chapter>
              ))
            ) : script.cenas.map(scene)}
            <label>
              {part < scripts.length - 1 ? 'Gancho para a próxima parte' : 'Fechamento'}
              <Textarea rows={2} maxLength={200} value={script.cta} placeholder="Vazio termina na última cena" onChange={(e) => setScript({ ...script, cta: e.target.value })} />
            </label>
            {script.conferir.length > 0 && (
              <div role="note">
                <strong className="text-sm">Confira antes de publicar</strong>
                <ul className="list-disc pl-5 m-0">{script.conferir.map((x) => <li key={x}><p>{x}</p></li>)}</ul>
              </div>
            )}
          </>
        )}
        {origin.fontes && origin.fontes.length > 0 && (
          <small>
            Fatos de:{' '}
            {origin.fontes.map(([t, u]) => <a key={u} href={u} target="_blank" rel="noreferrer" className="text-primary hover:underline mr-3">{t} ↗</a>)}
          </small>
        )}
      </div>

      <div className="editor min-w-0 lg:sticky lg:top-4">
        <GeminiKey saved={info.gemini} work={work} />
        <label>
          Duração
          <Choice label="Duração" value={seconds} 
            onValueChange={(v) => {
              setSeconds(v)
              // Documentário nasce deitado e com conferência das cenas; os dois continuam editáveis.
              const next = LONG.includes(Number(v))
              if (next !== isLong) { setScreen(next ? 'horizontal' : 'vertical'); setCheck(next) }
            }} options={[...['30', '45', '60', '90'].map((v) => ({ value: v, label: v + ' segundos' })), ...LONG.map((v) => ({ value: String(v), label: `Documentário · ${v / 60} minutos` }))]} />
        </label>
        <label>
          Tela
          <Choice label="Tela" value={screen} onValueChange={setScreen}
            options={[{ value: 'vertical', label: 'Em pé · 1080 × 1920' }, { value: 'horizontal', label: 'Deitada · 1920 × 1080' }]} />
        </label>
        {isLong ? <small>O roteiro vem em capítulos que também servem de cortes.</small> : (
          <label>
            Formato
            <Choice label="Formato" value={parts} onValueChange={setParts}
              options={[{ value: '1', label: 'Vídeo único' }, { value: '2', label: 'Série em 2 partes' }, { value: '3', label: 'Série em 3 partes' }]} />
          </label>
        )}
        <label>
          Fechamento
          <Choice label="Fechamento" value={cta} onValueChange={setCta}
            options={[{ value: 'auto', label: 'A IA escolhe pelo final' }, { value: 'pergunta', label: 'Pergunta que divide opiniões' }, { value: 'seguir', label: 'Convite para seguir' }, { value: 'nenhum', label: 'Sem chamada' }]} />
        </label>
        {script && <small>Duração, formato e fechamento valem para o próximo roteiro escrito.</small>}
        <label>
          Voz
          <Choice label="Voz" value={voz} onValueChange={setVoice} options={voices} />
        </label>
        <label>
          Imagens
          <Choice label="Imagens" value={imagens} onValueChange={setImages}
            options={[{ value: 'aberto', label: 'Só fotos livres · grátis' }, ...(info.preco === null ? [] : [{ value: 'misto', label: 'Fotos livres e IA' }, { value: 'ia', label: 'Tudo gerado por IA' }])]} />
        </label>
        {imagens !== 'aberto' && <Identity value={visual} onChange={setVisual} photos={photos} setPhotos={setPhotos} gemini={info.gemini} />}
        <div className="line">
          <span id="dark-check" className="text-sm">Conferir as cenas antes de montar</span>
          <Switch aria-labelledby="dark-check" checked={check} onCheckedChange={setCheck} />
        </div>
        <div className="line">
          <span id="dark-music" className="text-sm">Trilha própria, composta na hora</span>
          <Switch aria-labelledby="dark-music" checked={music} onCheckedChange={setMusic} />
        </div>
        {script && <small>{words} palavras · cerca de {words / PACE < 120 ? Math.round(words / PACE) + ' segundos' : clock(words / PACE) + ' minutos'}</small>}
        {paid(1) > 0 && <p>Gasto máximo estimado{scripts.length || episodes === 1 ? '' : ' por série'}: <strong>{dollars(paid(1))}</strong> entre imagens e voz.</p>}
        <label>
          Limite de gasto por vídeo, em dólares
          <Input type="number" min={0} max={1000} step="0.5" value={limit} placeholder="Sem limite" onChange={(e) => setLimit(e.target.value)} />
        </label>
        <small>Acima dele, o Studio para de chamar serviços pagos.</small>
        <small>Ao gerar, {sent}.</small>
        {script && (
          <Button type="button" variant="secondary" onClick={() => work('Salvando…', saveDraft)}>
            <Save />
            {draft ? 'Salvar alterações' : 'Salvar roteiro'}
          </Button>
        )}
        <Button type="button" disabled={!script || !topic.tema.trim() && !script.titulo.trim()}
          onClick={() => work('Enviando…', () => send('/gerar', { tema: topic.tema.trim() || script!.titulo, estrutura: origin.estrutura ?? '', fontes: origin.fontes ?? [], conta: origin.conta, partes: scripts }, 1))}>
          <Clapperboard />
          {scripts.length > 1 ? `Gerar ${scripts.length} partes` : 'Gerar vídeo'}
        </Button>
        {busy && <p role="status">{busy}</p>}
      </div>
    </fieldset>
  )
}

function Chapter({ script, k, titulo, open, toggle, setScript, move, children }: {
  script: Script; k: number; titulo: string; open: boolean; toggle: () => void; setScript: (s: Script) => void; move: (step: 1 | -1) => void; children: React.ReactNode
}) {
  const last = (script.capitulos?.length ?? 0) - 1
  return (
    <section className="grid gap-3 border border-border rounded-xl p-3" aria-label={'Capítulo ' + (k + 1)}>
      <div className="line">
        <Button type="button" variant="ghost" className="flex-1 min-w-0 justify-start whitespace-normal text-left" aria-expanded={open} onClick={toggle}>
          {k + 1}. {titulo} · {clock(spoken(script.cenas.filter((c) => c.capitulo === k)))}
        </Button>
        <Button type="button" variant="ghost" size="icon" aria-label={'Subir capítulo ' + (k + 1)} disabled={k === 0} onClick={() => move(-1)}><ArrowUp /></Button>
        <Button type="button" variant="ghost" size="icon" aria-label={'Descer capítulo ' + (k + 1)} disabled={k === last} onClick={() => move(1)}><ArrowDown /></Button>
      </div>
      {open && (
        <>
          <label>
            Nome do capítulo
            <Input value={titulo} maxLength={80} onChange={(e) => setScript({ ...script, capitulos: script.capitulos!.map((t, n) => (n === k ? e.target.value : t)) })} />
          </label>
          {children}
        </>
      )}
    </section>
  )
}

type Work = (label: string, action: () => Promise<unknown>) => Promise<void>

function GeminiKey({ saved, work }: { saved: boolean; work: Work }) {
  const [key, setKey] = useState('')
  const send = (value: string) =>
    work('Conferindo chave…', async () => {
      client.setQueryData(['dark'], await api<Info>(route + '/chave', { key: value }))
      setKey('')
      toast.success(value ? 'Chave do Gemini salva.' : 'Chave do Gemini removida.')
    })
  if (saved)
    return (
      <div className="line flex-wrap">
        <small>IA do Gemini ligada</small>
        <Button type="button" variant="ghost" onClick={async () => { if (await ask('Remover a chave do Gemini deste PC?', 'Remover chave')) void send('') }}>Remover chave</Button>
      </div>
    )
  return (
    <form className="grid gap-3" onSubmit={(e) => { e.preventDefault(); if (key.trim()) void send(key.trim()) }}>
      <label>
        Chave do Gemini
        <Input type="password" autoComplete="off" required value={key} onChange={(e) => setKey(e.target.value)} />
      </label>
      <small>
        Liga temas, roteiro, voz com emoção e produção em lote. Há uso grátis para texto e voz; imagens são pagas. No uso grátis, o
        Google pode usar o que você envia para melhorar os produtos dele.{' '}
        <a href="https://aistudio.google.com/apikey" target="_blank" rel="noreferrer" className="text-primary hover:underline">Criar minha chave ↗</a>
      </small>
      <Button type="submit" variant="secondary">Salvar chave</Button>
    </form>
  )
}

/** Skills são dados: criar por IA, copiar para vender ou trocar, colar a de outra pessoa. */
function Skills({ rec, info, work, choose }: { rec: Skill; info: Info; work: Work; choose: (id: string) => void }) {
  const [text, setText] = useState('')
  const pasted = text.trim().startsWith('{')
  async function add() {
    const { id } = await api<{ id: string }>(route + '/skill', pasted ? { skill: text } : { ideia: text })
    await client.invalidateQueries({ queryKey: ['dark'] })
    setText('')
    choose(id)
    toast.success('Skill de canal criada.')
  }
  function exported() {
    const { id: _id, propria: _own, feitos: _done, ...data } = rec
    return copy(JSON.stringify(data, null, 2))
  }
  return (
    <details className="voicesBox">
      <summary>Skill deste canal</summary>
      <div className="grid gap-3 pt-3">
        <p>Tom: {rec.tom}</p>
        <p>Cuidados: {rec.cuidado}</p>
        <div className="flex flex-wrap gap-2">
          <Button type="button" variant="secondary" onClick={exported}>Copiar skill</Button>
          {rec.propria && (
            <Button type="button" variant="ghost"
              onClick={async () => {
                if (await ask(`Apagar a skill “${rec.nome}” e o histórico de temas dela? Os vídeos prontos continuam.`, 'Apagar skill'))
                  await work('Apagando…', async () => { await api(`${route}/skill/${rec.id}/apagar`, {}); choose(info.receitas[0].id); await client.invalidateQueries({ queryKey: ['dark'] }) })
              }}>
              Apagar skill
            </Button>
          )}
        </div>
        <label>
          {info.gemini ? 'Nova skill: descreva o canal ou cole uma skill' : 'Nova skill: cole uma skill'}
          <Textarea rows={3} maxLength={30000} value={text} onChange={(e) => setText(e.target.value)}
            placeholder={info.gemini ? 'Canal sobre lendas do interior de Minas, para quem cresceu ouvindo causo' : '{ "nome": "…" }'} />
        </label>
        <Button type="button" variant="secondary" disabled={!text.trim() || (!pasted && !info.gemini)} onClick={() => work(pasted ? 'Conferindo skill…' : 'Criando skill…', add)}>
          {pasted ? 'Adicionar skill' : 'Criar com IA'}
        </Button>
      </div>
    </details>
  )
}
