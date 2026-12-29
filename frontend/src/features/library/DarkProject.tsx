import { useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Clapperboard, RefreshCw, Scissors } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '../../components/ui/button'
import { Checkbox } from '../../components/ui/checkbox'
import { Input } from '../../components/ui/input'
import { Textarea } from '../../components/ui/textarea'
import { Slider } from '../../components/ui/slider'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../../components/ui/tabs'
import { Choice } from '../../components/Choice'
import { MediaImage } from '../../components/Media'
import { ask } from '../../components/Confirmation'
import { api, client, copy, error, type Project } from '../../lib/api'
import { dollars } from '../creations/AiVideo'
import { ChartEditor } from '../creations/ChartEditor'
import { clock, type Chart } from '../creations/darkScript'

type Frame = { modo: 'recorte' | 'inteiro'; foco: number }
type Picture = { arquivo: string; gerada: boolean; enquadro: Frame | null }
type Scene = { i: number; fala: string; capitulo: number | null; busca: string; imagem: string; grafico: Chart | null; inicio: number; imagens: Picture[] }
type Phrase = { inicio: number; fim: number; texto: string; cena: number }
type Cut = { inicio: number; fim: number; titulo: string; motivo?: string }
type Cost = { em: string; servico: string; etapa: string; quantidade: number; unidade: string; resultado: string; custo: number }
type Data = {
  tela: 'vertical' | 'horizontal'; ia: number | null; sujo: boolean; pronto: boolean; aviso: string
  custos: { limite: number | null; estimativa: number; total: number; itens: Cost[] }
  capitulos: { titulo: string; inicio: number; fim: number }[]
  cenas: Scene[]; frases: Phrase[]; sugestoes: Cut[]; cortes: Record<string, Cut>
}
type Run = (route: string, body: object) => Promise<void>

/** Vídeos, cenas, cortes e gastos de um projeto do Canal dark, um assunto por aba. `children` são os vídeos prontos. */
export function DarkProject({ project: p, children }: { project: Project; children?: ReactNode }) {
  const key = ['dark-projeto', p.id, p.estado]
  const { data, isError } = useQuery({ queryKey: key, queryFn: () => api<Data>('/api/dark/projeto/' + p.id), staleTime: 0 })
  const run: Run = async (route, body) => {
    try {
      await api(`/api/dark/projeto/${p.id}/${route}`, body)
      await Promise.all([client.invalidateQueries({ queryKey: ['dark-projeto', p.id] }), client.invalidateQueries({ queryKey: ['projetos'] })])
    } catch (e) {
      error(e)
    }
  }
  if (isError) return <p role="alert">Não foi possível abrir as cenas deste vídeo.</p>
  if (!data) return <p role="status">Abrindo cenas…</p>
  const waiting = !data.pronto && data.cenas.length > 0
  const pending = data.cenas.length > 0 && (waiting || data.sujo)
  const made = Object.keys(data.cortes).length
  return (
    <Tabs defaultValue={pending ? 'cenas' : children ? 'videos' : data.cenas.length ? 'cenas' : 'gastos'} className="gap-6">
      <TabsList variant="line" className="justify-start *:flex-none *:px-4" aria-label="Partes do projeto">
        {children && <TabsTrigger value="videos">Vídeos</TabsTrigger>}
        {data.cenas.length > 0 && <TabsTrigger value="cenas">Cenas</TabsTrigger>}
        {data.pronto && data.frases.length > 0 && <TabsTrigger value="cortes">Fazer cortes</TabsTrigger>}
        <TabsTrigger value="gastos">Gastos</TabsTrigger>
      </TabsList>
      {pending && (
        <div className="notice" role="status">
          <p>{waiting ? 'Confira as cenas abaixo. Montar não gasta com IA.' : 'Há cenas novas que ainda não estão no vídeo.'}</p>
          <Button onClick={() => run('montar', {})}><Clapperboard /> {waiting ? 'Montar vídeo' : 'Montar de novo'}</Button>
        </div>
      )}
      {children && <TabsContent value="videos">{children}</TabsContent>}
      <TabsContent value="cenas"><Scenes id={p.id} data={data} run={run} /></TabsContent>
      <TabsContent value="cortes" className="grid gap-5">
        {data.sujo ? <p>Monte o vídeo de novo antes de fazer os cortes.</p> : <Cuts data={data} run={run} made={made} />}
      {data.capitulos.length > 0 && (
        <details>
          <summary>Capítulos com os tempos reais</summary>
          <ol className="notes">{data.capitulos.map((c) => <li key={c.inicio}>{clock(c.inicio)} a {clock(c.fim)} · {c.titulo}</li>)}</ol>
          <Button variant="secondary" onClick={() => copy(data.capitulos.map((c) => `${clock(c.inicio)} - ${clock(c.fim)} ${c.titulo}`).join('\n'))}>Copiar intervalos</Button>
        </details>
      )}
      </TabsContent>
      <TabsContent value="gastos"><Costs data={data} run={run} /></TabsContent>
    </Tabs>
  )
}

function Costs({ data: { custos }, run }: { data: Data; run: Run }) {
  const [limit, setLimit] = useState(custos.limite === null ? '' : String(custos.limite))
  const value = limit.trim() ? Number(limit) : null
  return (
    <section className="grid gap-4">
        <h2>{dollars(custos.total)} de {dollars(custos.estimativa)} estimados</h2>
        <p>Valores de tabela. Texto e voz do Gemini no uso grátis não são cobrados pelo Google. Os cortes são feitos neste PC, sem custo.</p>
        <form className="saveStyle max-w-md" onSubmit={(e) => { e.preventDefault(); void run('limite', { limite: value }).then(() => toast.success('Limite salvo.')) }}>
          <Input aria-label="Limite de gasto em dólares" type="number" min={0} max={1000} step="0.5" placeholder="Sem limite" value={limit} onChange={(e) => setLimit(e.target.value)} />
          <Button type="submit" variant="secondary">Salvar limite</Button>
        </form>
        {custos.itens.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead><tr>{['Quando', 'Serviço', 'Etapa', 'Quantidade', 'Resultado', 'Custo'].map((x) => <th key={x} scope="col" className="text-left p-1">{x}</th>)}</tr></thead>
              <tbody>
                {custos.itens.map((x, i) => (
                  <tr key={i}>
                    <td className="p-1">{new Date(x.em).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' })}</td>
                    <td className="p-1">{x.servico}</td>
                    <td className="p-1">{x.etapa}</td>
                    <td className="p-1">{x.quantidade} {x.unidade}</td>
                    <td className="p-1">{x.resultado}</td>
                    <td className="p-1">US$ {x.custo.toLocaleString('pt-BR', { maximumFractionDigits: 4 })}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
    </section>
  )
}

/** Cenas em ordem, lado a lado: é assim que se vê se a aparência muda de uma para a outra. */
function Scenes({ id, data, run }: { id: string; data: Data; run: Run }) {
  const [chapter, setChapter] = useState(0)
  const [editing, edit] = useState<number>()
  const shown = data.capitulos.length ? data.cenas.filter((c) => c.capitulo === chapter) : data.cenas
  const scene = data.cenas.find((c) => c.i === editing)
  return (
    <div className="grid gap-5">
        {data.capitulos.length > 0 && (
          <Choice label="Capítulo" value={String(chapter)} onValueChange={(v) => { setChapter(Number(v)); edit(undefined) }}
            options={data.capitulos.map((c, k) => ({ value: String(k), label: `${k + 1}. ${c.titulo}` }))} />
        )}
        <ol className="grid grid-flow-dense gap-x-3 gap-y-5" style={{ gridTemplateColumns: `repeat(auto-fill,minmax(${data.tela === 'horizontal' ? 220 : 140}px,1fr))` }}>
          {shown.map((c) => (
            <li key={c.i} className="sceneCard" data-editing={editing === c.i}>
              {c.imagens.length ? <MediaImage className="w-full rounded-lg" src={`/midia/dark/${id}/${c.imagens[0].arquivo}`} alt={`Cena ${c.i + 1}`} /> : <small>Sem imagem própria: repete a da cena vizinha.</small>}
              <small>{c.i + 1} · {clock(c.inicio)}{c.imagens.length > 1 && ` · ${c.imagens.length} imagens`}</small>
              <p className="text-sm">{c.fala}</p>
              <Button variant="ghost" size="sm" aria-expanded={editing === c.i} onClick={() => edit(editing === c.i ? undefined : c.i)}>Ajustar cena {c.i + 1}</Button>
              {scene?.i === c.i && <SceneEditor key={c.imagens[0]?.arquivo ?? ''} id={id} scene={scene} data={data} run={run} />}
            </li>
          ))}
        </ol>
    </div>
  )
}

function SceneEditor({ id, scene, data, run }: { id: string; scene: Scene; data: Data; run: Run }) {
  const [imagem, setImagem] = useState(scene.imagem)
  const [busca, setBusca] = useState(scene.busca)
  const [grafico, setGrafico] = useState(scene.grafico)
  async function redo(modo: 'ia' | 'foto') {
    if (modo === 'ia' && !scene.grafico && !(await ask(`Gerar uma imagem nova para a cena ${scene.i + 1} custa até ${dollars(data.ia ?? 0)}. As outras cenas não mudam.`, 'Gerar imagem'))) return
    await run('cena', { i: scene.i, modo, imagem, busca, grafico })
  }
  return (
    <div className="grid gap-3 reveal" role="group" aria-label={'Ajustes da cena ' + (scene.i + 1)}>
      {scene.grafico ? (
        <>
          <ChartEditor value={grafico} onChange={(g) => setGrafico(g ?? scene.grafico)} />
          <Button className="justify-self-start" onClick={() => redo('foto')}><RefreshCw /> Refazer só esta animação</Button>
        </>
      ) : (
        <>
          <label>Descrição para a IA desenhar <Textarea rows={2} maxLength={700} value={imagem} onChange={(e) => setImagem(e.target.value)} /></label>
          <label>Artigos da Wikipédia com a foto, em inglês, separados por | <Input value={busca} maxLength={160} onChange={(e) => setBusca(e.target.value)} /></label>
          <div className="flex flex-wrap gap-2">
            {data.ia !== null && <Button onClick={() => redo('ia')}><RefreshCw /> Gerar outra imagem</Button>}
            <Button variant="secondary" disabled={!busca.trim()} onClick={() => redo('foto')}><RefreshCw /> Buscar outra foto livre</Button>
          </div>
          {data.tela === 'horizontal' && scene.imagens.map((x) => x.enquadro && <Framing key={x.arquivo} id={id} picture={x} frame={x.enquadro} run={run} />)}
        </>
      )}
    </div>
  )
}

/** Mesma conta do recorte em cortes.py: `object-position` e `crop` deslocam a sobra na mesma proporção. */
function Framing({ id, picture, frame, run }: { id: string; picture: Picture; frame: Frame; run: Run }) {
  const [value, setValue] = useState(frame)
  const changed = value.modo !== frame.modo || value.foco !== frame.foco
  return (
    <div className="flex flex-wrap items-start gap-4">
      <div className="w-32 overflow-hidden rounded-lg bg-black" style={{ aspectRatio: '9 / 16' }}>
        <MediaImage src={`/midia/dark/${id}/${picture.arquivo}`} alt="Como fica nos cortes" className="h-full w-full"
          style={{ objectFit: value.modo === 'recorte' ? 'cover' : 'contain', objectPosition: value.modo === 'recorte' ? value.foco * 100 + '% 50%' : '50% 40%' }} />
      </div>
      <div className="grid gap-3 flex-1 min-w-52">
        <strong className="text-sm">Quadro nos cortes em pé</strong>
        <Choice label="Quadro nos cortes" value={value.modo} onValueChange={(modo) => setValue({ ...value, modo: modo as Frame['modo'] })}
          options={[{ value: 'recorte', label: 'Recortar no assunto' }, { value: 'inteiro', label: 'Imagem inteira com fundo desfocado' }]} />
        {value.modo === 'recorte' && <Slider aria-label="Posição do recorte" min={0} max={1} step={0.01} value={[value.foco]} onValueChange={([foco]) => setValue({ ...value, foco })} />}
        <Button variant="secondary" className="justify-self-start" disabled={!changed} onClick={() => run('enquadro', { arquivo: picture.arquivo, ...value })}>Salvar quadro</Button>
      </div>
    </div>
  )
}

function Cuts({ data, run, made }: { data: Data; run: Run; made: number }) {
  const [list, setList] = useState<(Cut & { on: boolean })[]>(() => data.sugestoes.map((c) => ({ ...c, on: true })))
  const set = (i: number, patch: Partial<Cut & { on: boolean }>) => setList(list.map((c, k) => (k === i ? { ...c, ...patch } : c)))
  const chosen = list.filter((c) => c.on)
  const label = (t: number, f: Phrase) => `${clock(t)} · ${f.texto.slice(0, 60)}`
  const starts = data.frases.map((f) => ({ value: String(f.inicio), label: label(f.inicio, f) }))
  const ends = data.frases.map((f) => ({ value: String(f.fim), label: label(f.fim, f) }))
  const repeated = (c: Cut) => chosen.some((o) => o !== c && o.inicio < c.fim && c.inicio < o.fim)
  const bad = chosen.some((c) => c.fim - c.inicio < 15 || c.fim - c.inicio > 180 || !c.titulo.trim() || repeated(c))
  function add() {
    // Começa depois do último corte, na primeira frase que ainda couber.
    const from = data.frases.find((f) => !list.some((c) => f.inicio < c.fim && f.fim > c.inicio)) ?? data.frases[0]
    const to = [...data.frases].reverse().find((f) => f.fim - from.inicio <= 90 && f.fim > from.inicio) ?? from
    setList([...list, { inicio: from.inicio, fim: to.fim, titulo: '', on: true }])
  }
  return (
    <section className="grid gap-4">
        <h2>Cortes para Shorts e TikTok{made > 0 && ` · ${made} ${made === 1 ? 'pronto' : 'prontos'}`}</h2>
        <p>Cada corte é remontado em 1080 × 1920, com legenda própria. Ele começa e termina em frases inteiras.</p>
        {data.aviso && <p role="status">⚠ {data.aviso}</p>}
        <div className="rows">
        {list.map((c, i) => {
          const d = Math.round(c.fim - c.inicio)
          return (
            <div key={i} className="cutRow">
              <label className="flex! items-center gap-2 cursor-pointer">
                <Checkbox checked={c.on} onChange={(e) => set(i, { on: e.target.checked })} />
                Corte {i + 1} · {d} segundos{c.motivo && ` · ${c.motivo}`}
              </label>
              {c.on && <div className="cutFields">
              <label>Título <Input value={c.titulo} maxLength={100} onChange={(e) => set(i, { titulo: e.target.value })} /></label>
                <label className="min-w-0">Começa em <Choice label={'Começo do corte ' + (i + 1)} value={String(c.inicio)} options={starts} onValueChange={(v) => set(i, { inicio: Number(v), motivo: undefined })} /></label>
                <label className="min-w-0">Termina em <Choice label={'Fim do corte ' + (i + 1)} value={String(c.fim)} options={ends} onValueChange={(v) => set(i, { fim: Number(v), motivo: undefined })} /></label>
              </div>}
              {c.on && (d < 65 || d > 90) && <small>⚠ {d < 15 || d > 180 ? 'Precisa ter de 15 a 180 segundos.' : 'Fora da faixa de 65 a 90 segundos.'}</small>}
              {c.on && repeated(c) && <small>⚠ Repete conteúdo de outro corte marcado.</small>}
            </div>
          )
        })}
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" disabled={list.length >= 5} onClick={add}>Adicionar trecho</Button>
          <Button disabled={!chosen.length || bad} onClick={() => run('cortes', { trechos: chosen.map(({ inicio, fim, titulo }) => ({ inicio, fim, titulo })) })}>
            <Scissors /> Gerar {chosen.length} {chosen.length === 1 ? 'corte' : 'cortes'}
          </Button>
        </div>
    </section>
  )
}
