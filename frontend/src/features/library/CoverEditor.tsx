import { Button } from '../../components/ui/button'
import { Textarea } from '../../components/ui/textarea'
import { useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Download, LoaderCircle, X } from 'lucide-react'
import { toast } from 'sonner'
import { AlertDialog, AlertDialogContent, AlertDialogDescription, AlertDialogTitle } from '../../components/ui/alert-dialog'
import { Slider } from '../../components/ui/slider'
import { Switch } from '../../components/ui/switch'
import { ask } from '../../components/Confirmation'
import { Choice } from '../../components/Choice'
import { Media, MediaImage } from '../../components/Media'
import { native } from '../../lib/native'
import { api, error, names, path, type Project } from '../../lib/api'
import { config, defaults, styles } from '../cuts/styles'
import './editors.css'

type Niche = keyof typeof names
type Style = { fonte: string; cor: string; contorno: string; posicao: number; tamanho: number }
type Cover = Style & { titulo: string; nicho: Niche; tempo: number }
type Data = {
  capa: Cover | null
  nicho: Niche
  duracao: number
  larga: boolean
  sugestoes: number[]
  predefinicoes: Partial<Record<Niche, Style>>
}
type Preview = { versao: string; alertas: string[]; rosto: boolean }
type Props = { project: Project; name: string; close: () => void }

const base: Style = { fonte: defaults.font, cor: defaults.color, contorno: '#000000', posicao: 65, tamanho: 96 }
const initial: Record<Niche, Style> = {
  chill: { ...base, cor: defaults.accent },
  animacoes: { ...base, cor: styles.Gameplay.accent ?? defaults.accent },
  novelas: { ...base, cor: styles.Podcast.accent ?? defaults.accent },
}
const style = ({ fonte, cor, contorno, posicao, tamanho }: Style): Style => ({ fonte, cor, contorno, posicao, tamanho })

export function CoverEditor({ project, name, close }: Props) {
  // Aplicar a vários: o estilo vai junto, mas cada vídeo é aberto e confirmado um a um.
  const [current, setCurrent] = useState(name)
  const [queue, setQueue] = useState<string[]>([])
  const [shared, setShared] = useState<Style>()
  const dirty = useRef(false)
  const src = path(project, current)
  const { data, error: failure } = useQuery({
    queryKey: ['capa', src],
    queryFn: () => api<Data>('/api/capas/' + src),
    gcTime: 0,
    retry: false,
    staleTime: Infinity,
  })
  const discard = async () => !dirty.current || (await ask('A capa tem alterações não salvas.', 'Descartar'))
  const leave = async () => {
    if (await discard()) close()
  }
  async function next(list: string[], chosen: Style) {
    if (!(await discard())) return
    dirty.current = false
    setShared(chosen)
    setCurrent(list[0])
    setQueue(list.slice(1))
  }
  return (
    <AlertDialog open onOpenChange={(open) => !open && void leave()}>
      <AlertDialogContent className="editorModal">
        <div className="line">
          <AlertDialogTitle>Capa · {project.sugestoes?.[current]?.titulo || current}</AlertDialogTitle>
          <Button variant="secondary" size="icon" aria-label="Fechar" onClick={leave}>
            <X />
          </Button>
        </div>
        <AlertDialogDescription>
          O título da capa não altera o texto da postagem. O Buffer não recebe a miniatura: envie o arquivo na própria
          rede.
        </AlertDialogDescription>
        {failure ? (
          <p role="alert">{failure.message}</p>
        ) : data ? (
          <Form
            key={current}
            project={project}
            name={current}
            data={data}
            shared={shared}
            queue={queue}
            next={next}
            dirty={dirty}
          />
        ) : (
          <p role="status">
            <LoaderCircle className="animate-spin" /> Abrindo capa…
          </p>
        )}
      </AlertDialogContent>
    </AlertDialog>
  )
}

function Form({
  project,
  name,
  data,
  shared,
  queue,
  next,
  dirty,
}: {
  project: Project
  name: string
  data: Data
  shared?: Style
  queue: string[]
  next: (list: string[], chosen: Style) => Promise<void>
  dirty: React.RefObject<boolean>
}) {
  const src = path(project, name)
  const [cover, setCover] = useState<Cover>(() => {
    const nicho = data.capa?.nicho ?? data.nicho
    return {
      titulo: (project.sugestoes?.[name]?.titulo || name.replace(/\.mp4$/, '')).slice(0, 120),
      nicho,
      tempo: data.sugestoes[1],
      ...(data.predefinicoes[nicho] ?? initial[nicho]),
      ...data.capa,
      ...shared,
    }
  })
  const [saved, setSaved] = useState(() => JSON.stringify(data.capa))
  const [presets, setPresets] = useState(data.predefinicoes)
  const [preview, setPreview] = useState<Preview>()
  const [shown, setShown] = useState('')
  const [chosen, setChosen] = useState<string[]>([])
  const [busy, setBusy] = useState(false)
  const video = useRef<HTMLVideoElement>(null)
  const snapshot = JSON.stringify(cover)
  dirty.current = snapshot !== saved
  const set = (patch: Partial<Cover>) => setCover((c) => ({ ...c, ...patch }))

  async function run(action: () => Promise<unknown>) {
    setBusy(true)
    try {
      await action()
    } catch (e) {
      error(e)
    } finally {
      setBusy(false)
    }
  }
  async function save() {
    const result = await api<Preview>('/api/capas/' + src, cover)
    setSaved(snapshot)
    setShown(snapshot)
    setPreview(result)
  }
  async function exportAs(formato: 'png' | 'jpg') {
    await save()
    await api('/api/capas/' + src + '/exportar', { formato })
    const file = await native<string>({ route: '/midia/capas/' + src + '/' + formato, download: true })
    toast.success(file + ' salvo em Downloads')
  }
  async function savePreset() {
    await api('/api/capas/predefinicoes/' + cover.nicho, style(cover))
    setPresets((p) => ({ ...p, [cover.nicho]: style(cover) }))
    toast.success('Predefinição de ' + names[cover.nicho] + ' salva.')
  }
  const slider = (key: 'posicao' | 'tamanho', label: string, min: number, max: number) => (
    <label>
      {label}: {cover[key]}
      <Slider aria-label={label} min={min} max={max} value={[cover[key]]} onValueChange={([v]) => set({ [key]: v })} />
    </label>
  )

  return (
    <div className="editorBody">
      <div className="editorFields">
        {preview ? (
          <div className="coverPreview" data-wide={data.larga}>
            <MediaImage src={'/midia/capas/' + src + '/previa'} version={preview.versao} alt={'Prévia da capa: ' + cover.titulo} />
            <div className="safeArea" aria-hidden="true" />
          </div>
        ) : (
          <p>Atualize a prévia para ver a capa e a área de segurança (tracejado).</p>
        )}
        {preview && data.larga && (
          <div>
            <small>Tamanho da lista do YouTube no celular</small>
            <MediaImage className="w-[168px] rounded" src={'/midia/capas/' + src + '/previa'} version={preview.versao} alt="Miniatura em tamanho reduzido" />
          </div>
        )}
        {preview && (
          <div role="status">
            {shown !== snapshot && <p>Prévia desatualizada.</p>}
            {preview.alertas.map((a) => (
              <p key={a}>⚠ {a}</p>
            ))}
            {!preview.rosto && <p>Sobreposição com rosto não verificada: detector local indisponível.</p>}
          </div>
        )}
      </div>
      <div className="editorFields">
        <Media ref={video} src={'/video/' + src} controls preload="metadata" playsInline />
        <div className="editorRow coverThumbs">
          <Button variant="secondary" onClick={() => set({ tempo: video.current?.currentTime ?? 0 })}>
            Usar quadro atual
          </Button>
          {data.sugestoes.map((t, n) => (
            <Button variant="outline" className="thumb" key={n} aria-label={'Usar sugestão ' + (n + 1)} aria-pressed={cover.tempo === t} onClick={() => set({ tempo: t })}>
              <MediaImage src={'/midia/capas/' + src + '/quadro/' + n} alt="" />
            </Button>
          ))}
          <small>Quadro em {cover.tempo.toFixed(1)} s</small>
        </div>
        <label>
          Título da capa
          <Textarea rows={2} maxLength={120} value={cover.titulo} onChange={(e) => set({ titulo: e.target.value })} />
        </label>
        <div className="editorRow">
          <Choice
            label="Nicho"
            value={cover.nicho}
            options={Object.entries(names).map(([value, label]) => ({ value, label }))}
            onValueChange={(v) => set({ nicho: v as Niche, ...(presets[v as Niche] ?? initial[v as Niche]) })}
          />
          <Choice
            label="Fonte"
            value={cover.fonte}
            options={config.shape.font.options.map((value) => ({ value, label: value }))}
            onValueChange={(fonte) => set({ fonte })}
          />
          <label>
            Texto <input type="color" value={cover.cor} onChange={(e) => set({ cor: e.target.value })} />
          </label>
          <label>
            Contorno <input type="color" value={cover.contorno} onChange={(e) => set({ contorno: e.target.value })} />
          </label>
        </div>
        {slider('posicao', 'Posição vertical (%)', 10, 90)}
        {slider('tamanho', 'Tamanho', 40, 180)}
        <div className="editorRow">
          <Button disabled={busy || !cover.titulo.trim()} onClick={() => run(save)}>
            {busy && <LoaderCircle className="animate-spin" />} Salvar e atualizar prévia
          </Button>
          <Button variant="secondary" disabled={busy} onClick={() => run(savePreset)}>
            Salvar como predefinição do nicho
          </Button>
          {(['png', 'jpg'] as const).map((f) => (
            <Button key={f} variant="secondary" disabled={busy || !cover.titulo.trim()} onClick={() => run(() => exportAs(f))}>
              <Download /> {f.toUpperCase()}
            </Button>
          ))}
        </div>
        {queue.length > 0 ? (
          <Button variant="secondary" disabled={busy} onClick={() => next(queue, style(cover))}>
            Revisar próximo ({queue.length})
          </Button>
        ) : (
          project.clips.length > 1 && (
            <fieldset className="editorFields">
              <legend>Aplicar este estilo a outros vídeos</legend>
              {project.clips
                .filter((c) => c !== name)
                .map((c) => (
                  <label key={c} className="editorRow">
                    <Switch
                      checked={chosen.includes(c)}
                      onCheckedChange={(on) => setChosen((l) => (on ? [...l, c] : l.filter((x) => x !== c)))}
                    />
                    {project.sugestoes?.[c]?.titulo || c}
                  </label>
                ))}
              <Button variant="secondary" disabled={!chosen.length || busy} onClick={() => next(chosen, style(cover))}>
                Revisar um a um
              </Button>
            </fieldset>
          )
        )}
      </div>
    </div>
  )
}
