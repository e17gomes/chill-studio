import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Checkbox } from '../../components/ui/checkbox'
import { SelectAll } from '../../components/SelectAll'
import {ask} from '../../components/Confirmation'
import {ProjectIcon} from './ProjectIcon'
import {native} from '../../lib/native'
import {Media} from '../../components/Media'
import { ArrowLeft, Captions, Check, Clapperboard, Image as ImageIcon, Moon, Scissors, Search, Star, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useLocation, useNavigate } from '@tanstack/react-router'
import { Download, Trash2, CalendarPlus, RotateCcw, LoaderCircle } from 'lucide-react'
import { api, batch, client, discard, discardMany, error, path, restore, restoreMany, update, type Project, type Waste } from '../../lib/api'
import { toast } from 'sonner'
import { Badge } from '../../components/ui/badge'
import { finished, projectsQuery } from './useProjects'
import { CaptionEditor } from './CaptionEditor'
import { CoverEditor } from './CoverEditor'
import { DarkProject } from './DarkProject'
import { ReviewProject } from '../cuts/ReviewProject'
import { Tabs, TabsList, TabsTrigger } from '../../components/ui/tabs'

const badges: Record<string, 'success' | 'danger' | 'warning'> = { ok: 'success', erro: 'danger', alerta: 'warning' }
const tones: Record<string, string> = {
  Pronto: 'ok',
  'Aguardando revisão': 'alerta',
  Erro: 'erro',
  'Sem cortes': 'alerta',
  Interrompido: 'alerta',
}
const cutSteps=[['download','Baixando'],['loudness','Analisando áudio'],['transcribe','Transcrevendo'],['signals','Escolhendo trechos'],['render','Renderizando'],['qa','Verificando']]
const creationSteps=[['Carregando vozes','Preparando falas'],['Renderizando em 3D','Renderizando animação'],['Adicionando legendas','Sincronizando legendas']]
const darkSteps=[['Escrevendo roteiro','Roteiro'],['Gravando narração','Narração'],['Buscando imagens','Imagens'],['Montando plano','Montagem'],['Adicionando legendas','Legendas e trilha']]
function progress(p: Project) {
  const sequence = p.tipo !== 'criacao' ? cutSteps : p.dark ? darkSteps : creationSteps
  const found = p.msg.match(/PROGRESS\s+(\S+)\s+([\d.]+)%/)
  const at = sequence.findIndex(([key]) => (p.tipo === 'criacao' ? p.estado.includes(key) : found?.[1] === key))
  return {
    sequence,
    active: Math.max(0, at),
    label: sequence[at]?.[1] ?? (p.estado === 'Processando' ? 'Fazendo' : p.estado),
    percent: found ? Math.round(Number(found[2])) : undefined,
  }
}
function ProgressChecklist({ project: p }: { project: Project }) {
  const { sequence, active, percent } = progress(p)
  // Refazer uma cena ou montar um corte é um passo só.
  if (p.dark && /^(Refazendo|Montando corte)/.test(p.estado)) return <p>{p.estado}</p>
  return (
    <ol className="processChecklist" aria-label={'Etapas: ' + p.estado}>
      {sequence.map(([key, label], i) => (
        <li key={key} data-state={i < active ? 'done' : i === active ? 'current' : 'upcoming'}>
          <i aria-hidden="true">{i < active && <Check />}</i>
          <span>{label}</span>
          {i === active && percent !== undefined && <b>{percent}%</b>}
        </li>
      ))}
    </ol>
  )
}
function Clip({ project: p, name }: { project: Project; name: string }) {
  const copy = p.sugestoes?.[name],
    src = path(p, name)
  const go = useNavigate()
  const [busy, setBusy] = useState(false)
  const [editor, edit] = useState<'legendas' | 'capa'>()
  async function draft() {
    setBusy(true)
    try {
      await api('/fila/' + src, {})
      await client.invalidateQueries({ queryKey: ['agenda'] })
      toast.success('Confira o texto e o horário antes de agendar.')
      // Publicar abre já neste vídeo: é o nome que o Studio dá à cópia na fila.
      await go({ to: '/agenda', hash: p.id + '-' + name.replace(/\.[^.]+$/, '').slice(0, 48) + '.mp4' })
    } catch (e) {
      error(e)
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="clip panel">
      <Media src={'/video/' + src + '#t=0.2'} controls preload="metadata" playsInline
        onLoadedMetadata={(e) => { const v = e.currentTarget; v.closest<HTMLElement>('.clip')!.dataset.wide = String(v.videoWidth > v.videoHeight) }} />
      <div className="flex flex-col items-start gap-3 min-w-0">
        <h3>{copy?.titulo || name}</h3>
        <p>{copy?.texto}</p>
        <div className="flex flex-wrap gap-2 mt-auto">
          <Button disabled={busy} onClick={draft}>
            <CalendarPlus />
            Preparar publicação
          </Button>
          {p.tipo === 'corte' && (
            <Button variant="ghost" aria-haspopup="dialog" onClick={() => edit('legendas')}>
              <Captions />
              Editar legendas
            </Button>
          )}
          <Button variant="ghost" aria-haspopup="dialog" onClick={() => edit('capa')}>
            <ImageIcon />
            Editar capa
          </Button>
          <Button
            variant="ghost" size="icon"
            onClick={()=>native<string>({route:'/video/'+src,download:true}).then(name=>toast.success(name+' salvo em Downloads')).catch(error)}
            aria-label="Baixar MP4"
            title="Baixar MP4"
          >
            <Download />
          </Button>
          <Button
            variant="danger" size="icon"
            disabled={busy}
            title="Excluir vídeo"
            aria-label="Excluir vídeo"
            onClick={() =>
              discard(
                '/excluir/video/' + src,
                'Mover “' + (copy?.titulo || name) + '” e a legenda para a lixeira?',
              )
            }
          >
            <Trash2 />
          </Button>
        </div>
      </div>
      {editor === 'legendas' && <CaptionEditor project={p} name={name} close={() => edit(undefined)} />}
      {editor === 'capa' && <CoverEditor project={p} name={name} close={() => edit(undefined)} />}
    </div>
  )
}

function Clips({ project }: { project: Project }) {
  const [all, setAll] = useState(false)
  const limit = 6
  return (
    <div className="clips">
      {project.clips.slice(0, all ? undefined : limit).map((name) => (
        <Clip key={name} project={project} name={name} />
      ))}
      {project.clips.length > limit && (
        <Button variant="secondary" aria-expanded={all} onClick={() => setAll(!all)}>
          {all ? 'Mostrar menos' : 'Mostrar todos os ' + project.clips.length + ' vídeos'}
        </Button>
      )}
    </div>
  )
}

type Mark = { on: boolean; set: (on: boolean) => void }
/** Marcados por id. Quem usa filtra pelo que está na tela, para nunca apagar algo escondido. */
function useMarks() {
  const [ids, setIds] = useState<ReadonlySet<string>>(new Set())
  const set = (list: string[], on: boolean) =>
    setIds((now) => {
      const next = new Set(now)
      for (const id of list) on ? next.add(id) : next.delete(id)
      return next
    })
  return { ids, set }
}

function Card({ project: p, fav, pin, mark }: { project: Project; fav: boolean; pin: () => void; mark: Mark }) {
  const go = useNavigate()
  const done = finished.includes(p.estado)
  const stage = progress(p)
  return (
    <div className="folderRow" data-error={p.estado === 'Erro'} data-type={p.tipo} data-marked={mark.on}>
      <button className="folderOpen" aria-label={'Abrir projeto ' + p.nome} onClick={() => void go({ to: '/', hash: p.id })}>
        <span className="folderThumb">
          {p.clips[0] ? (
            <Media src={'/video/' + path(p, p.clips[0]) + '#t=0.5'} preload="metadata" muted playsInline tabIndex={-1} aria-hidden="true" />
          ) : (
            <ProjectIcon id={p.id} creation={p.tipo === 'criacao'} />
          )}
        </span>
        <span className="folderText">
          <strong title={p.nome}>{p.nome}</strong>
          {done ? (
            <small>
              {p.tipo === 'criacao' ? 'Episódio' : 'Cortes'}
              {p.clips.length > 0 && ` · ${p.clips.length} ${p.clips.length === 1 ? 'vídeo' : 'vídeos'}`}
            </small>
          ) : (
            <small>
              {stage.label}
              {stage.percent !== undefined && ` · ${stage.percent}%`}
            </small>
          )}
          {!done && <progress aria-label={'Progresso de ' + p.nome} max={100} value={stage.percent} />}
          {done && p.estado !== 'Pronto' && <Badge variant={badges[tones[p.estado]] ?? 'secondary'}>{p.estado}</Badge>}
        </span>
      </button>
      {done && (
        <label className="mark">
          <Checkbox aria-label={'Selecionar ' + p.nome} checked={mark.on} onChange={(e) => mark.set(e.target.checked)} />
        </label>
      )}
      <Button
        variant="secondary" size="icon-sm" className="pin"
        aria-label={(fav ? 'Desafixar ' : 'Fixar ') + p.nome}
        title={fav ? 'Desafixar' : 'Fixar no topo'}
        aria-pressed={fav}
        onClick={pin}
      >
        <Star fill={fav ? 'currentColor' : 'none'} />
      </Button>
    </div>
  )
}

function OpenProject({ project: p }: { project: Project }) {
  const done = finished.includes(p.estado)
  const stage = progress(p)
  return (
    <article className="project">
      <Button variant="ghost" className="upFolder" asChild>
        <Link to="/">
          <ArrowLeft />
          Meus vídeos
        </Link>
      </Button>
      <div className="line">
        <h1 className="min-w-0 break-words">{p.nome}</h1>
        {p.estado !== 'Pronto' && done && <Badge variant={badges[tones[p.estado]] ?? 'secondary'}>{p.estado}</Badge>}
        {done && (
          <Button
            className="ml-auto"
            title="Excluir projeto"
            aria-label="Excluir projeto"
            variant="danger" size="icon"
            onClick={() =>
              discard(
                '/excluir/projeto/' + p.id,
                'Mover o projeto “' + p.nome + '” com todos os vídeos e arquivos de trabalho para a lixeira?',
              )
            }
          >
            <Trash2 />
          </Button>
        )}
      </div>
      {p.dark && done ? (
        <>
          {p.msg && <p>{p.msg}</p>}
          <DarkProject key={p.estado} project={p}>{p.clips.length > 0 && <Clips project={p} />}</DarkProject>
        </>
      ) : p.estado === 'Pronto' ? (
        <>
          {p.tipo === 'criacao' && p.msg && <p>{p.msg}</p>}
          <Clips project={p} />
          {!p.clips.length && <p>Sem vídeos. Confira a lixeira para restaurar um corte.</p>}
        </>
      ) : p.estado === 'Aguardando revisão' ? (
        <ReviewProject project={p} />
      ) : done ? (
        <p>{p.msg}</p>
      ) : (
        <div className="panel grid gap-4" role="status">
          <ProgressChecklist project={p} />
          <progress aria-label={'Progresso de ' + p.nome} max={100} value={stage.percent} />
          <p>Pode sair desta tela. O vídeo continua sendo feito.</p>
        </div>
      )}
    </article>
  )
}

/** Nomes para conferir antes de apagar; a lista longa é resumida. */
const listed = (items: { nome: string }[]) =>
  items.slice(0, 8).map((x) => '• ' + x.nome).join('\n') + (items.length > 8 ? `\n• e mais ${items.length - 8}` : '')

const page = 24
export function Library() {
  const [tab, setTab] = useState('todos')
  const { data, isError } = useQuery(projectsQuery)
  // O projeto aberto fica no endereço: o botão voltar e o menu trazem a lista de novo.
  const selected = useLocation({ select: (l) => l.hash })
  const [search, find] = useState('')
  const [shown, show] = useState(page)
  const marks = useMarks()
  const [stars, setStars] = useState<string[]>(() => {
    try {
      const x = JSON.parse(localStorage.getItem('chill.favorites') || '[]')
      return Array.isArray(x) ? x : []
    } catch {
      return []
    }
  })
  const current = data?.find((p) => p.id === selected)
  useEffect(() => {
    document.querySelector('.appScroll > [data-slot=scroll-area-viewport]')?.scrollTo(0, 0)
  }, [current?.id])
  if (current) return <OpenProject key={current.id} project={current} />
  const normalize = (t: string) => t.toLocaleLowerCase('pt-BR').normalize('NFD').replace(/\p{M}/gu, '')
  const results = (data ?? [])
    .filter((p) => tab === 'todos' || p.tipo === tab)
    .filter((p) =>
      normalize([p.nome, ...Object.values(p.sugestoes ?? {}).map((x) => x.titulo)].join(' ')).includes(
        normalize(search.trim()),
      ),
    )
    .sort((a, b) => Number(stars.includes(b.id)) - Number(stars.includes(a.id)))
  const onScreen = results.slice(0, shown)
  const free = onScreen.filter((p) => finished.includes(p.estado))
  const marked = free.filter((p) => marks.ids.has(p.id))
  return (
    <div className="shelf" data-picking={marked.length > 0}>
      <h1>Meus vídeos</h1>
      {isError && <p role="alert">Não foi possível consultar seus vídeos.</p>}
      {!data && !isError && (
        <p role="status" className="flex items-center gap-2">
          <LoaderCircle className="animate-spin" />
          Carregando…
        </p>
      )}
      {data?.length === 0 && (
        <>
          <p>Nada por aqui ainda. Por onde você quer começar?</p>
          <div className="starts">
            <Link to="/cortes" className="panel">
              <Scissors />
              <h2>Cortar um vídeo longo</h2>
              <p>Envie um arquivo ou um link do YouTube. O Studio acha os melhores trechos e entrega com legenda.</p>
            </Link>
            <Link to="/dark" className="panel">
              <Moon />
              <h2>Fazer um vídeo narrado</h2>
              <p>Escolha o canal e o tema. O Studio pesquisa, narra e monta, de 30 segundos a um documentário.</p>
            </Link>
            <Link to="/criacoes" className="panel">
              <Clapperboard />
              <h2>Criar um episódio animado</h2>
              <p>Escreva o roteiro. O Studio monta personagens, cenários, vozes e legendas.</p>
            </Link>
          </div>
        </>
      )}
      {!!data?.length && (
        <>
          <div className="shelfTools">
            <Tabs value={tab} onValueChange={(v) => { setTab(v); show(page) }}>
              <TabsList aria-label="Filtrar vídeos">
                <TabsTrigger value="todos">Todos</TabsTrigger>
                <TabsTrigger value="corte">Cortes</TabsTrigger>
                <TabsTrigger value="criacao">Episódios</TabsTrigger>
              </TabsList>
            </Tabs>
            <div className="projectSearch">
              <Search aria-hidden="true" />
              <Input
                type="search"
                aria-label="Buscar projeto ou vídeo"
                placeholder="Buscar pelo nome"
                value={search}
                onChange={(ev) => find(ev.target.value)}
              />
              {search && (
                <Button variant="ghost" size="icon" aria-label="Limpar busca" onClick={() => find('')}>
                  <X />
                </Button>
              )}
            </div>
          </div>
          {!results.length && (
            <p>{search ? 'Nenhum vídeo com esse nome.' : tab === 'corte' ? 'Nenhum corte por enquanto.' : 'Nenhum episódio por enquanto.'}</p>
          )}
          {free.length > 0 && (
            <div className="batchBar quiet" data-active={marked.length > 0}>
              <SelectAll total={free.length} marked={marked.length} onChange={(on) => marks.set(free.map((p) => p.id), on)} />
              {marked.length > 0 && (
                <Button
                  variant="danger"
                  onClick={() =>
                    discardMany(
                      marked.map((p) => '/excluir/projeto/' + p.id),
                      `Mover ${marked.length === 1 ? '1 projeto' : marked.length + ' projetos'} com todos os vídeos e arquivos de trabalho para a lixeira?\n\n${listed(marked)}`,
                    )
                  }
                >
                  <Trash2 /> Excluir selecionados
                </Button>
              )}
            </div>
          )}
          <div className="folderList">
            {onScreen.map((p) => {
              const fav = stars.includes(p.id)
              return (
                <Card
                  key={p.id}
                  project={p}
                  fav={fav}
                  mark={{ on: marked.includes(p), set: (on) => marks.set([p.id], on) }}
                  pin={() => {
                    const next = fav ? stars.filter((id) => id !== p.id) : [p.id, ...stars]
                    setStars(next)
                    localStorage.setItem('chill.favorites', JSON.stringify(next))
                  }}
                />
              )
            })}
          </div>
          {results.length > shown && (
            <Button variant="secondary" className="justify-self-center" onClick={() => show(shown + page)}>
              Mostrar mais
            </Button>
          )}
        </>
      )}
    </div>
  )
}

export function Trash() {
  const { data, isError } = useQuery({
    queryKey: ['lixeira'],
    queryFn: () => api<Waste[]>('/api/lixeira'),
  })
  const marks = useMarks()
  const marked = (data ?? []).filter((x) => marks.ids.has(x.id))
  async function purgeMany() {
    const n = marked.length === 1 ? '1 item' : marked.length + ' itens'
    if (!(await ask(`Apagar definitivamente ${n}? Esta ação não pode ser desfeita.\n\n${listed(marked)}`, 'Apagar definitivamente'))) return
    const done = await batch(marked, (x) => api('/apagar/' + x.id, { confirmar: x.id }))
    if (done.length) toast.success(done.length === 1 ? '1 item apagado definitivamente.' : done.length + ' itens apagados definitivamente.')
  }
  async function purge(x: Waste) {
    if (!(await ask('Apagar definitivamente “' + x.nome + '”? Esta ação não pode ser desfeita.','Apagar definitivamente'))) return
    try {
      await api('/apagar/' + x.id, { confirmar: x.id })
      await update()
      toast.success('Item apagado definitivamente.')
    } catch (e) {
      error(e)
    }
  }
  return (
    <>
      <h1>Lixeira</h1>
      <p className="mb-6">
        Os arquivos ficam neste computador até a exclusão definitiva. Nenhuma ação aqui altera o Buffer.
      </p>
      {isError && <p role="alert">Falha ao consultar a lixeira.</p>}
      {data?.length === 0 && (
        <div className="panel blank">
          <Trash2 />
          Lixeira vazia
        </div>
      )}
      {!!data?.length && (
        <div className="batchBar mb-4" data-active={marked.length > 0}>
          <SelectAll total={data.length} marked={marked.length} onChange={(on) => marks.set(data.map((x) => x.id), on)} />
          {marked.length > 0 && (
            <span className="flex flex-wrap gap-2">
              {/* Um vídeo só volta depois do projeto dele. */}
              <Button variant="secondary" onClick={() => restoreMany([...marked].sort((a, b) => Number(b.tipo === 'Projeto') - Number(a.tipo === 'Projeto')).map((x) => x.id))}>
                <RotateCcw /> Restaurar selecionados
              </Button>
              <Button variant="danger" onClick={purgeMany}>
                <Trash2 /> Apagar selecionados
              </Button>
            </span>
          )}
        </div>
      )}
      {data?.map((x) => (
        <article className="panel line mb-3 flex-wrap" key={x.id}>
          <Checkbox aria-label={'Selecionar ' + x.nome} checked={marks.ids.has(x.id)} onChange={(e) => marks.set([x.id], e.target.checked)} />
          <div className="mr-auto min-w-0">
            <small>
              {x.tipo} · {new Date(x.data).toLocaleString('pt-BR')}
            </small>
            <h3>{x.nome}</h3>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" onClick={() => restore(x.id)}>
              <RotateCcw />
              Restaurar
            </Button>
            <Button variant="danger" onClick={() => purge(x)}>
              <Trash2 />
              Apagar de vez
            </Button>
          </div>
        </article>
      ))}
    </>
  )
}
