import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import {ask} from '../../components/Confirmation'
import {ProjectIcon} from './ProjectIcon'
import {native} from '../../lib/native'
import {Media} from '../../components/Media'
import { ArrowLeft, Captions, ChevronRight, Image as ImageIcon, Search, Star, X } from 'lucide-react'
import { useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { Download, Trash2, CalendarPlus, RotateCcw, FolderOpen, Film, LoaderCircle } from 'lucide-react'
import { api, client, discard, error, path, restore, update, type Project, type Waste } from '../../lib/api'
import { toast } from 'sonner'
import { Badge } from '../../components/ui/badge'
import { finished, useProjects } from './useProjects'
import { CaptionEditor } from './CaptionEditor'
import { CoverEditor } from './CoverEditor'
import { ReviewProject } from '../cuts/ReviewProject'
import { ScrollArea } from '../../components/ui/scroll-area'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '../../components/ui/tabs'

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
function ProgressChecklist({project:p}:{project:Project}){
 const sequence=p.tipo==='criacao'?creationSteps:cutSteps
 const progress=p.msg.match(/PROGRESS\s+(\S+)\s+([\d.]+)%/)
 const active=p.tipo==='criacao'?Math.max(0,sequence.findIndex(([key])=>p.estado.includes(key))):Math.max(0,sequence.findIndex(([key])=>progress?.[1]===key))
 return <ol className="processChecklist" aria-label={'Etapas: '+p.estado}>{sequence.map(([key,label],i)=><li key={key} data-state={i<active?'done':i===active?'current':'upcoming'}><i aria-hidden="true">{i<active?'✓':i===active?'•':''}</i><span>{label}</span>{i===active&&progress&&<b>{Math.round(Number(progress[2]))}%</b>}</li>)}</ol>
}
const steps: Record<string, string> = {
  loudness: 'Analisando áudio',
  transcribe: 'Transcrevendo',
  render: 'Renderizando',
  download: 'Baixando',
  faces: 'Localizando rostos',
  qa: 'Verificando',
  signals: 'Analisando cenas',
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
      toast.success('Confira os destinos na Agenda.')
      await go({ to: '/agenda' })
    } catch (e) {
      error(e)
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="clip">
      <Media src={'/video/' + src + '#t=0.2'} controls preload="metadata" playsInline />
      <div className="flex flex-col items-start gap-3 min-w-0">
        <h3>{copy?.titulo || name}</h3>
        <p>{copy?.texto}</p>
        <div className="flex flex-wrap gap-2 mt-auto">
          <Button disabled={busy} onClick={draft}>
            <CalendarPlus />
            Salvar na fila
          </Button>
          {p.tipo === 'corte' && (
            <Button variant="secondary" aria-haspopup="dialog" onClick={() => edit('legendas')}>
              <Captions />
              Editar legendas
            </Button>
          )}
          <Button variant="secondary" aria-haspopup="dialog" onClick={() => edit('capa')}>
            <ImageIcon />
            Capa
          </Button>
          <Button
            variant="secondary" size="icon"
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
  const limit = 3
  return (
    <>
      {project.clips.slice(0, all ? undefined : limit).map((name) => (
        <Clip key={name} project={project} name={name} />
      ))}
      {project.clips.length > limit && (
        <Button variant="secondary" className="w-full mt-4" aria-expanded={all} onClick={() => setAll(!all)}>
          {all ? 'Mostrar menos' : 'Mostrar todos os ' + project.clips.length + ' vídeos'}
        </Button>
      )}
    </>
  )
}

export function Library() {
  const [tab, setTab] = useState('todos')
  const { data, isError } = useProjects()
  const groups = [
    { id: 'todos', label: 'Todos', projects: data },
    { id: 'corte', label: 'Cortes', projects: data?.filter((p) => p.tipo === 'corte') },
    { id: 'criacao', label: 'Criações', projects: data?.filter((p) => p.tipo === 'criacao') },
  ]
  const [selected, choose] = useState('')
  const [search, find] = useState('')
  const [stars, setStars] = useState<string[]>(() => {
    try {
      const x = JSON.parse(localStorage.getItem('chill.favorites') || '[]')
      return Array.isArray(x) ? x : []
    } catch {
      return []
    }
  })
  const focus = useRef<HTMLDivElement>(null)
  function enter(id: string) {
    choose(id)
    requestAnimationFrame(() => {
      const el = focus.current
      if (!el) return
      el.focus({ preventScroll: true })
      el.querySelector('[data-slot=scroll-area-viewport]')?.scrollTo(0, 0)
      if (el.getBoundingClientRect().top < 78 || el.getBoundingClientRect().top > innerHeight * 0.5)
        el.scrollIntoView({ block: 'start' })
    })
  }
  const normalize = (t: string) => t.toLocaleLowerCase('pt-BR').normalize('NFD').replace(/\p{M}/gu, '')
  const results = groups
    .find((g) => g.id === tab)
    ?.projects?.filter((p) =>
      normalize([p.nome, ...Object.values(p.sugestoes ?? {}).map((x) => x.titulo)].join(' ')).includes(
        normalize(search.trim()),
      ),
    )
    .sort((a, b) => Number(stars.includes(b.id)) - Number(stars.includes(a.id)))
  const current = data?.find((p) => p.id === selected)
  const visible = current ? [current] : []
  return (
    <div className="shelf panel" tabIndex={-1} ref={focus}>
      <div className="line">
        <h2>
          <FolderOpen aria-hidden="true" /> Biblioteca
        </h2>
        <small>
          {data?.length ?? '–'} {data?.length === 1 ? 'projeto' : 'projetos'}
        </small>
      </div>
      <Tabs
        className="library"
        value={tab}
        onValueChange={(v) => {
          setTab(v)
          choose('')
          find('')
        }}
      >
        <TabsList aria-label="Filtrar biblioteca">
          {groups.map((g) => (
            <TabsTrigger key={g.id} value={g.id}>
              {g.label}
              <span className="text-xs opacity-75">{g.projects?.length ?? '–'}</span>
            </TabsTrigger>
          ))}
        </TabsList>
        <ScrollArea className="libraryScroll" key={tab} type="auto">
          <TabsContent value={tab} className="space-y-4 min-w-0">
            {isError && <p role="alert">Não foi possível consultar a biblioteca.</p>}
            {!data && !isError && (
              <div className="panel blank" role="status">
                <LoaderCircle className="animate-spin" />
                Carregando biblioteca…
              </div>
            )}
            {current ? (
              <Button variant="ghost" className="upFolder" onClick={() => enter('')}>
                <ArrowLeft />
                Voltar aos projetos
              </Button>
            ) : (
              <>
                <div className="projectSearch">
                  <Search aria-hidden="true" />
                  <Input
                    type="search"
                    aria-label="Buscar projeto ou vídeo"
                    placeholder="Buscar projeto ou vídeo"
                    value={search}
                    onChange={(ev) => find(ev.target.value)}
                  />
                  {search && (
                    <Button variant="ghost" size="icon" aria-label="Limpar busca" onClick={() => find('')}>
                      <X />
                    </Button>
                  )}
                </div>
                {results?.length === 0 && search && <p>Nenhum projeto encontrado. Tente outro nome.</p>}
                {!!results?.length && (
                  <div className="folderList">
                    {results.map((p) => {
                      const fav = stars.includes(p.id),
                        stage = p.msg.match(/PROGRESS\s+(\S+)\s+([\d.]+)%/)
                      return (
                        <div key={p.id} className="folderRow" data-error={p.estado==="Erro"} data-type={p.tipo}>
                          <button
                            className="folderOpen"
                            aria-label={'Abrir projeto ' + p.nome}
                            onClick={() => enter(p.id)}
                          >
                            <span className="folderIcon">
                              <ProjectIcon id={p.id} creation={p.tipo==="criacao"}/>
                            </span>
                            <span className="folderText">
                              <strong title={p.nome}>{p.nome}</strong>
                              <small>
                                {p.tipo === 'criacao' ? 'Criação' : 'Cortes'} · {p.clips.length}{' '}
                                {p.clips.length === 1 ? 'vídeo' : 'vídeos'}{' '}
                                 {p.bytes>0 && ' · '+(p.bytes/1048576).toLocaleString('pt-BR',{maximumFractionDigits:1})+' MB'} <span data-tone={tones[p.estado]}>
                                  {stage && !finished.includes(p.estado)
                                    ? Math.round(+stage[2]) + '%'
                                    : p.estado}
                                </span>
                              </small>
                            </span>
                            {!finished.includes(p.estado) && <ProgressChecklist project={p} />}
                            <ChevronRight />
                          </button>
                          <Button
                            variant="ghost" size="icon-sm" className="pin"
                            aria-label={(fav ? 'Desafixar ' : 'Fixar ') + p.nome}
                            title={fav ? 'Desafixar' : 'Fixar no topo'}
                            aria-pressed={fav}
                            onClick={() => {
                              const next = fav ? stars.filter((id) => id !== p.id) : [p.id, ...stars]
                              setStars(next)
                              localStorage.setItem('chill.favorites', JSON.stringify(next))
                            }}
                          >
                            <Star fill={fav ? 'currentColor' : 'none'} />
                          </Button>
                        </div>
                      )
                    })}
                  </div>
                )}
              </>
            )}
            {!current && !search && results?.length === 0 && (
              <div className="panel blank">
                <Film />
                {tab === 'todos'
                  ? 'Seus vídeos vão aparecer aqui.'
                  : tab === 'corte'
                    ? 'Nenhum corte por enquanto.'
                    : 'Nenhuma criação por enquanto.'}
              </div>
            )}
            {visible?.map((p) => {
              const done = finished.includes(p.estado),
                stage = p.msg.match(/PROGRESS\s+(\S+)\s+([\d.]+)%/)
              return (
                <article className="project" key={p.id}>
                  <div className="line">
                    <div className="min-w-0">
                      <div className="flex gap-2 items-center mb-2">
                        <FolderOpen />
                        <Badge variant={badges[tones[p.estado]] ?? 'secondary'}>
                          {p.estado}
                        </Badge>
                        <small>
                          {p.clips.length} {p.clips.length === 1 ? 'vídeo' : 'vídeos'}
                        </small>
                      </div>
                      <strong>{p.nome}</strong>
                    </div>
                    {done ? (
                      <Button
                        title="Excluir projeto"
                        aria-label="Excluir projeto"
                        variant="danger" size="icon"
                        onClick={() =>
                          discard(
                            '/excluir/projeto/' + p.id,
                            'Mover o projeto “' +
                              p.nome +
                              '” com todos os vídeos e arquivos de trabalho para a lixeira?',
                          )
                        }
                      >
                        <Trash2 />
                      </Button>
                    ) : (
                      <LoaderCircle className="animate-spin" />
                    )}
                  </div>
                  {p.estado === 'Pronto' ? (
                    <Clips project={p} />
                  ) : p.estado === 'Aguardando revisão' ? (
                    <ReviewProject project={p} />
                  ) : (
                    <>
                      <p className="mt-3">
                        {stage
                          ? (steps[stage[1]] || stage[1]) + ' · ' + Math.round(Number(stage[2])) + '%'
                          : p.msg}
                      </p>
                      {stage && !done && (
                        <progress
                          aria-label={'Progresso de ' + p.nome}
                          max={100}
                          value={Number(stage[2])}
                        />
                      )}
                    </>
                  )}
                  {p.estado === 'Pronto' && !p.clips.length && (
                    <p className="mt-4">Sem vídeos. Confira a lixeira para restaurar um corte.</p>
                  )}
                </article>
              )
            })}
          </TabsContent>
        </ScrollArea>
      </Tabs>
    </div>
  )
}

export function Trash() {
  const { data, isError } = useQuery({
    queryKey: ['lixeira'],
    queryFn: () => api<Waste[]>('/api/lixeira'),
  })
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
      {data?.map((x) => (
        <article className="panel line mb-3 flex-wrap" key={x.id}>
          <div className="min-w-0">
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
