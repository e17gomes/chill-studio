import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { toast } from 'sonner'
import { Clapperboard, Lightbulb, PenLine } from 'lucide-react'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Textarea } from '../../components/ui/textarea'
import { Checkbox } from '../../components/ui/checkbox'
import { Switch } from '../../components/ui/switch'
import { Choice } from '../../components/Choice'
import { ask } from '../../components/Confirmation'
import { api, client, copy, error, starting } from '../../lib/api'
import { dollars } from './AiVideo'

type Skill = {
  id: string; nome: string; publico: string; promessa: string; tom: string; estruturas: string[]; cuidado: string; imagem: string; trilha: string
  narracao: string; cor: string; fonte: string; voz: string; tratamento: string; corte: number; fatos: boolean; propria: boolean; feitos: number
}
type Info = { receitas: Skill[]; gemini: boolean; fal: boolean; preco: number | null; vozes: { value: string; label: string }[] }
type Topic = { tema: string; gancho?: string; pesquisa?: string }
type Take = { fala: string; virada?: boolean; tipo: 'real' | 'gerada'; busca: string; imagem: string }
type Script = { titulo: string; chamada: string; ganchos: string[]; cta: string; descricao: string; hashtags: string[]; cenas: Take[]; conferir: string[] }
type Written = { partes?: Script[]; pedido?: string; estrutura?: string; fontes?: [string, string][] }
const route = '/api/dark'
const count = (s: string) => s.split(/\s+/).filter(Boolean).length

/** O que costuma derrubar a retenção e dá para ver no texto, antes de gastar tempo montando. */
function weak(s: Script, last: boolean) {
  const hook = s.cenas[0].fala.split(/(?<=[.!?…])\s/)[0]
  const long = s.cenas.flatMap((c, i) => (count(c.fala) > 26 ? [i + 1] : []))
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
  const reset = () => { setScripts([]); setPart(0); setOrigin({}) }
  const [origin, setOrigin] = useState<Written>({})
  const [answer, setAnswer] = useState('')
  const [seconds, setSeconds] = useState('60')
  const [voice, setVoice] = useState('')
  const [images, setImages] = useState('')
  const [music, setMusic] = useState(true)
  const [busy, wait] = useState('')
  const rec = info.receitas.find((r) => r.id === skill) ?? info.receitas[0]
  const voices = [...(info.gemini ? [{ value: 'gemini', label: 'Gemini · ' + rec.voz + ', com emoção' }] : []), ...info.vozes]
  const voz = voices.some((v) => v.value === voice) ? voice : voices[0].value
  const imagens = info.preco === null ? 'aberto' : images || 'misto'
  const segundos = Number(seconds)
  const options = { receita: rec.id, segundos, voz, imagens, trilha: music }
  const scenes = scripts.length ? scripts.reduce((n, s) => n + s.cenas.length, 0) : Math.round(segundos / 4) * Number(parts)
  const paid = (videos: number) => (imagens === 'aberto' ? 0 : Math.ceil(scenes * videos * (info.preco ?? 0) * 100) / 100)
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
    if (x.partes) { setScripts(x.partes); setPart(0) }
  }
  const write = (extra: object) => api<Written>(route + '/roteiro', { receita: rec.id, segundos, cta, partes: Number(parts), ...topic, ...extra })
  const change = (i: number, value: Partial<Take>) =>
    script && setScript({ ...script, cenas: script.cenas.map((c, k) => (k === i ? { ...c, ...value } : c)) })
  const confirmed = (videos: number) =>
    !paid(videos) || ask(`Gasto máximo estimado: ${dollars(paid(videos))} em imagens, cobrado na sua conta ${info.fal ? 'da fal' : 'do Google'}.`, 'Gerar com imagens de IA')
  async function send(path: string, body: object, videos: number) {
    if (!(await confirmed(videos))) return
    await starting(() => api(route + path, { ...options, ...body }), videos > 1 ? `${videos} vídeos na fila. Acompanhe em Meus vídeos.` : undefined)
    await Promise.all(['projetos', 'dark'].map((k) => client.invalidateQueries({ queryKey: [k] })))
    await go({ to: '/' })
  }
  const words = script ? script.cenas.reduce((n, c) => n + count(c.fala), count(script.cta)) : 0
  const warnings = script ? weak(script, part === scripts.length - 1) : []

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

        <div className="storyHeading"><h3>1. Tema</h3></div>
        {info.gemini && (
          <div className="saveStyle">
            <Input aria-label="Foco dos temas" placeholder="Foco opcional: Brasil, anos 80, mar…" maxLength={300} value={focus} onChange={(e) => setFocus(e.target.value)} />
            <Button type="button" variant="secondary"
              onClick={() => work('Buscando temas…', async () => { setTopics((await api<{ temas: Topic[] }>(route + '/temas', { receita: rec.id, foco: focus })).temas); mark([]) })}>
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
            <Button type="button" onClick={() => work('Enviando…', () => send('/lote', { temas: topics.filter((t) => marked.includes(t.tema)).map(({ tema, pesquisa }) => ({ tema, pesquisa })), cta, partes: Number(parts) }, marked.length))}>
              Gerar {marked.length * Number(parts)} {marked.length * Number(parts) === 1 ? 'vídeo' : 'vídeos'}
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
              <Textarea rows={3} maxLength={60000} placeholder="Cole aqui o que o ChatGPT, Claude ou Gemini respondeu" value={answer} onChange={(e) => setAnswer(e.target.value)} />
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
            {script.cenas.map((c, i) => (
              <div key={i} className="grid gap-2 border border-border rounded-xl p-3">
                <label>
                  Fala {i + 1}
                  <Textarea rows={2} maxLength={500} value={c.fala} onChange={(e) => change(i, { fala: e.target.value })} />
                </label>
                {i > 0 && (
                  <label className="flex! items-center gap-2 cursor-pointer">
                    <Checkbox checked={!!c.virada} onChange={(e) => change(i, { virada: e.target.checked })} />
                    Virada: impacto de som e imagem
                  </label>
                )}
                <details>
                  <summary className="cursor-pointer text-sm">Imagem · {c.tipo === 'real' && imagens !== 'ia' || imagens === 'aberto' ? c.busca || 'sem busca' : 'gerada por IA'}</summary>
                  <div className="grid gap-2 pt-2">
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
                    <Button type="button" variant="ghost" disabled={script.cenas.length <= 3} onClick={() => setScript({ ...script, cenas: script.cenas.filter((_, k) => k !== i) })}>Remover cena</Button>
                  </div>
                </details>
              </div>
            ))}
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
          <Choice label="Duração" value={seconds} onValueChange={setSeconds} options={['30', '45', '60', '90'].map((v) => ({ value: v, label: v + ' segundos' }))} />
        </label>
        <label>
          Formato
          <Choice label="Formato" value={parts} onValueChange={setParts}
            options={[{ value: '1', label: 'Vídeo único' }, { value: '2', label: 'Série em 2 partes' }, { value: '3', label: 'Série em 3 partes' }]} />
        </label>
        <label>
          Fechamento
          <Choice label="Fechamento" value={cta} onValueChange={setCta}
            options={[{ value: 'auto', label: 'A IA escolhe pelo final' }, { value: 'pergunta', label: 'Pergunta que divide opiniões' }, { value: 'seguir', label: 'Convite para seguir' }, { value: 'nenhum', label: 'Sem chamada' }]} />
        </label>
        {script && <small>Formato e fechamento valem para o próximo roteiro escrito.</small>}
        <label>
          Voz
          <Choice label="Voz" value={voz} onValueChange={setVoice} options={voices} />
        </label>
        <label>
          Imagens
          <Choice label="Imagens" value={imagens} onValueChange={setImages}
            options={[{ value: 'aberto', label: 'Só fotos livres · grátis' }, ...(info.preco === null ? [] : [{ value: 'misto', label: 'Fotos livres e IA' }, { value: 'ia', label: 'Tudo gerado por IA' }])]} />
        </label>
        <div className="line">
          <span id="dark-music" className="text-sm">Trilha própria, composta na hora</span>
          <Switch aria-labelledby="dark-music" checked={music} onCheckedChange={setMusic} />
        </div>
        {script && <small>{words} palavras · cerca de {Math.round(words / 2.45)} segundos</small>}
        {paid(1) > 0 && <p>Gasto máximo estimado{scripts.length || parts === '1' ? '' : ' por série'}: <strong>{dollars(paid(1))}</strong> em imagens.</p>}
        <small>Ao gerar, {sent}.</small>
        <Button type="button" disabled={!script || !topic.tema.trim() && !script.titulo.trim()}
          onClick={() => work('Enviando…', () => send('/gerar', { tema: topic.tema.trim() || script!.titulo, estrutura: origin.estrutura ?? '', fontes: origin.fontes ?? [], partes: scripts }, 1))}>
          <Clapperboard />
          {scripts.length > 1 ? `Gerar ${scripts.length} partes` : 'Gerar vídeo'}
        </Button>
        {busy && <p role="status">{busy}</p>}
      </div>
    </fieldset>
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
