import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Download, LoaderCircle, Undo2, X } from 'lucide-react'
import { toast } from 'sonner'
import { AlertDialog, AlertDialogContent, AlertDialogDescription, AlertDialogTitle } from '../../components/ui/alert-dialog'
import { ask } from '../../components/Confirmation'
import { Media } from '../../components/Media'
import { native } from '../../lib/native'
import { api, client, error, path, starting, type Project } from '../../lib/api'
import './editors.css'

type Word = { i: number; inicio: number; fim: number; original: string; texto: string }
type Status = { estado: string; arquivo?: string; msg?: string }
type Captions = Status & { palavras: Word[]; fonte: boolean }
type Props = { project: Project; name: string; close: () => void }

const time = (s: number) =>
  Math.floor(s / 60) + ':' + (s % 60).toFixed(1).padStart(4, '0').replace('.', ',')
const download = (route: string) =>
  native<string>({ route, download: true }).then((file) => toast.success(file + ' salvo em Downloads'))

export function CaptionEditor({ project, name, close }: Props) {
  const src = path(project, name)
  const { data, error: failure } = useQuery({
    queryKey: ['legendas', src],
    queryFn: () => api<Captions>('/api/legendas/' + src),
    gcTime: 0,
    retry: false,
    staleTime: Infinity,
  })
  const dirty = useRef(false)
  async function leave() {
    if (!dirty.current || (await ask('Há correções não salvas.', 'Descartar'))) close()
  }
  return (
    <AlertDialog open onOpenChange={(open) => !open && void leave()}>
      <AlertDialogContent className="editorModal">
        <div className="line">
          <AlertDialogTitle>Editar legendas</AlertDialogTitle>
          <Button variant="secondary" size="icon" aria-label="Fechar" onClick={leave}>
            <X />
          </Button>
        </div>
        <AlertDialogDescription>
          Selecione uma palavra para ir ao trecho e corrija o texto. O áudio e os cortes não mudam.
        </AlertDialogDescription>
        {failure ? (
          <p role="alert">{failure.message}</p>
        ) : data ? (
          <Editor src={src} project={project} data={data} dirty={dirty} />
        ) : (
          <p role="status">
            <LoaderCircle className="animate-spin" /> Carregando transcrição…
          </p>
        )}
      </AlertDialogContent>
    </AlertDialog>
  )
}

function Editor({
  src,
  project,
  data,
  dirty,
}: {
  src: string
  project: Project
  data: Captions
  dirty: React.RefObject<boolean>
}) {
  const initial = () => Object.fromEntries(data.palavras.map((w) => [w.i, w.texto]))
  const [texts, setTexts] = useState<Record<number, string>>(initial)
  const [saved, setSaved] = useState(() => JSON.stringify(initial()))
  const [history, setHistory] = useState<[number, string][]>([])
  const [now, setNow] = useState(0)
  const [busy, setBusy] = useState(false)
  const [started, setStarted] = useState(false)
  const video = useRef<HTMLVideoElement>(null)
  const typing = useRef(-1)
  const status = useQuery({
    queryKey: ['legendas-estado', src],
    queryFn: () => api<Status>('/api/legendas/' + src + '/estado'),
    enabled: started || data.estado === 'Renderizando',
    refetchInterval: (q) => (q.state.data?.estado === 'Renderizando' ? 2000 : false),
    gcTime: 0,
  }).data ?? (data as Status)
  const rendering = status.estado === 'Renderizando'
  dirty.current = JSON.stringify(texts) !== saved
  useEffect(() => {
    if (status.estado === 'Pronto') void client.invalidateQueries({ queryKey: ['projetos'] })
  }, [status.estado])

  function type(i: number, value: string) {
    if (typing.current !== i) {
      typing.current = i
      setHistory((h) => [...h, [i, texts[i]]])
    }
    setTexts((t) => ({ ...t, [i]: value }))
  }
  function undo() {
    const last = history[history.length - 1]
    if (!last) return
    typing.current = -1
    setHistory(history.slice(0, -1))
    setTexts((t) => ({ ...t, [last[0]]: last[1] }))
  }
  async function save() {
    const snapshot = JSON.stringify(texts)
    await api('/api/legendas/' + src, { texto: texts })
    setSaved(snapshot)
  }
  async function run(action: () => Promise<unknown>) {
    setBusy(true)
    try {
      await save()
      await action()
    } catch (e) {
      error(e)
    } finally {
      setBusy(false)
    }
  }
  async function generate() {
    await starting(() => api('/api/legendas/' + src + '/gerar', {}), 'Começou! A nova versão vai aparecer na biblioteca.')
    setStarted(true)
    await client.resetQueries({ queryKey: ['legendas-estado', src] })
  }

  return (
    <div
      className="editorBody"
      onKeyDown={(e) => {
        if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') {
          e.preventDefault()
          undo()
        }
      }}
    >
      <Media
        ref={video}
        src={'/video/' + src}
        controls
        preload="metadata"
        playsInline
        onTimeUpdate={(e) => setNow(e.currentTarget.currentTime)}
      />
      <div className="editorFields">
        <div className="editorRow captionWords">
          {data.palavras.map((w, n) => (
            <Input
              key={n}
              value={texts[w.i]}
              size={Math.max(3, texts[w.i].length)}
              maxLength={80}
              aria-label={'Palavra aos ' + time(w.inicio)}
              title={time(w.inicio) + ' · original: ' + w.original}
              data-now={now >= w.inicio && now < w.fim}
              data-changed={texts[w.i] !== w.original}
              onFocus={() => {
                typing.current = -1
                if (video.current) video.current.currentTime = w.inicio
              }}
              onChange={(e) => type(w.i, e.target.value)}
            />
          ))}
        </div>
        <div className="editorRow">
          <Button variant="secondary" disabled={!history.length} onClick={undo}>
            <Undo2 /> Desfazer
          </Button>
          <Button variant="secondary" disabled={busy} onClick={() => run(async () => toast.success('Legendas salvas.'))}>
            Salvar
          </Button>
          <Button variant="secondary" disabled={busy} onClick={() => run(() => download('/midia/legendas/' + src))}>
            <Download /> Exportar SRT
          </Button>
          <Button disabled={busy || rendering || !data.fonte} onClick={() => run(generate)}>
            Gerar MP4 corrigido
          </Button>
        </div>
        {!data.fonte && (
          <p role="alert">
            A fonte original não está mais no projeto. Para gerar o MP4, importe o vídeo e corte novamente; o SRT
            continua disponível.
          </p>
        )}
        {rendering && (
          <p role="status">
            <LoaderCircle className="animate-spin" /> Gerando nova versão… você pode fechar o editor.
          </p>
        )}
        {(status.estado === 'Erro' || status.estado === 'Interrompido') && (
          <p role="alert">Não foi possível gerar o vídeo. {status.msg}</p>
        )}
        {status.estado === 'Pronto' && status.arquivo && (
          <div className="editorRow" role="status">
            Nova versão na Biblioteca: {status.arquivo}
            <Button
              variant="secondary"
              onClick={() => download('/video/' + path(project, status.arquivo!)).catch(error)}
            >
              <Download /> Baixar MP4
            </Button>
          </div>
        )}
      </div>
    </div>
  )
}
