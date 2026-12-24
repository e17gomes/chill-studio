import { Choice } from '../../components/Choice'
import { useState, useRef, useEffect } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { toast } from 'sonner'
import {
  Bookmark,
  Scissors,
  FileVideo,
  UploadCloud,
  RotateCcw,
  X,
  AudioLines,
  Captions,
  Frame,
} from 'lucide-react'
import { api, client, error } from '../../lib/api'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Card } from '../../components/ui/card'
import { Badge } from '../../components/ui/badge'
import { Slider } from '../../components/ui/slider'
import { Switch } from '../../components/ui/switch'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../../components/ui/tabs'
import { Accordion, AccordionItem, AccordionTrigger, AccordionContent } from '../../components/ui/accordion'

const rgb = z.string().regex(/^#[0-9a-f]{6}$/i)
const config = z.object({
  aspect: z.enum(['9:16', '4:5', '1:1']),
  frame: z.enum(['face', 'blur', 'split']),
  camera: z.enum(['left', 'right']),
  share: z.number().min(25).max(55),
  style: z.enum(['green', 'off']),
  preset: z.enum(['bold', 'minimal', 'boxed']),
  font: z.enum(['Arial', 'Impact', 'Verdana', 'Georgia']),
  size: z.number().min(40).max(110),
  position: z.number().min(15).max(82),
  words: z.number().min(1).max(6),
  outline: z.number().min(0).max(12),
  accent: rgb,
  color: rgb,
  karaoke: z.boolean(),
  upper: z.boolean(),
  normalize: z.boolean(),
  zoom: z.boolean(),
  tighten: z.boolean(),
  pause: z.number().min(20).max(150),
  filtro: z.enum(['mute', 'mask', 'off']),
  n: z.number().int().min(1).max(10),
  lo: z.number().int().min(5).max(180),
  hi: z.number().int().min(5).max(180),
})
type Config = z.infer<typeof config>
const defaults: Config = {
  aspect: '9:16',
  frame: 'face',
  camera: 'left',
  share: 35,
  style: 'green',
  preset: 'bold',
  font: 'Arial',
  size: 82,
  position: 58,
  words: 3,
  outline: 7,
  accent: '#72ff26',
  color: '#ffffff',
  karaoke: true,
  upper: true,
  normalize: true,
  zoom: false,
  tighten: true,
  pause: 45,
  filtro: 'mute',
  n: 3,
  lo: 20,
  hi: 50,
}
const styles: Record<string, Partial<Config>> = {
  Chill: {},
  Podcast: { position: 65, accent: '#ffcf32', words: 4, size: 74 },
  Minimalista: {
    preset: 'minimal',
    position: 72,
    size: 56,
    outline: 2,
    upper: false,
    karaoke: false,
    words: 5,
    frame: 'blur',
    tighten: false,
  },
  Gameplay: { preset: 'boxed', frame: 'split', size: 65, accent: '#65ecff', position: 43, zoom: true },
}
const storage = 'chill.cuts.v1'
function saved() {
  try {
    return config.parse(JSON.parse(localStorage.getItem(storage) || 'null'))
  } catch {
    return defaults
  }
}
function seconds(s: string) {
  return s.split(':').reduce((acc, t) => acc * 60 + Number(t), 0)
}
const stamp = z
  .string()
  .trim()
  .regex(/^(?:\d{1,5}(?::[0-5]\d){0,2})?$/, 'Use segundos, mm:ss ou hh:mm:ss.')
const schema = config
  .extend({ mode: z.enum(['auto', 'manual']), start: stamp, end: stamp, url: z.string().trim() })
  .refine((x) => x.lo <= x.hi, { path: ['lo'], message: 'A duração mínima excede a máxima.' })
  .refine(
    (x) =>
      x.mode === 'manual'
        ? seconds(x.end) - seconds(x.start) >= 2 && seconds(x.end) - seconds(x.start) <= 180
        : !x.end || seconds(x.end) - seconds(x.start) >= x.lo,
    {
      path: ['end'],
      message:
        'Confira o início e o fim. No modo manual, selecione de 2 a 180 segundos. No automático, respeite a duração mínima.',
    },
  )
type Values = z.infer<typeof schema>
function Preview({ v, file, move }: { v: Values; file?: File; move: (value: number) => void }) {
  function reposition(e: React.PointerEvent<HTMLDivElement>) {
    const rect = e.currentTarget.getBoundingClientRect()
    move(Math.min(82, Math.max(15, Math.round((100 * (e.clientY - rect.top)) / rect.height))))
  }
  const [url, set] = useState('')
  useEffect(() => {
    if (!file) {
      set('')
      return
    }
    const u = URL.createObjectURL(file)
    set(u)
    return () => URL.revokeObjectURL(u)
  }, [file])
  const text = 'Esse é o seu próximo corte'.split(' ').slice(0, v.words)
  return (
    <div className="mockbox">
      <div
        className="mock"
        style={{ aspectRatio: v.aspect.replace(':', '/') }}
        onPointerDown={(e) => {
          e.currentTarget.setPointerCapture(e.pointerId)
          reposition(e)
        }}
        onPointerMove={(e) => {
          if (e.currentTarget.hasPointerCapture(e.pointerId)) reposition(e)
        }}
      >
        {url ? (
          <video
            muted
            playsInline
            preload="metadata"
            src={url + '#t=0.3'}
            style={{ objectFit: v.frame === 'blur' ? 'contain' : 'cover' }}
          />
        ) : (
          <div className="illustration">
            <AudioLines />
          </div>
        )}
        <div
          className="sampleText"
          style={{
            fontFamily: v.font,
            fontSize: v.size / 10.8 + 'cqw',
            top: v.position + '%',
            fontWeight: v.preset === 'minimal' ? 400 : 800,
            textTransform: v.upper ? 'uppercase' : 'none',
            color: v.color,
            WebkitTextStroke: v.preset === 'boxed' ? '0' : v.outline / 5.4 + 'cqw black',
            background: v.preset === 'boxed' ? 'black' : 'transparent',
          }}
        >
          {text.map((word, i) => (
            <span
              key={word}
              style={{ color: v.karaoke && i === Math.min(1, v.words - 1) ? v.accent : undefined }}
            >
              {word}{' '}
            </span>
          ))}
        </div>
      </div>
      <small>Prévia aproximada · Arraste para posicionar</small>
    </div>
  )
}
export default function Cuts() {
  const input = useRef<HTMLInputElement>(null)
  const [file, pick] = useState<File>()
  const [tab, open] = useState('video')
  const {
    register,
    control,
    handleSubmit,
    setValue,
    reset,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { ...saved(), url: '', mode: 'auto', start: '', end: '' },
  })
  const v = watch()
  function apply(c: Config) {
    reset({ ...v, ...c })
  }
  function select(f?: File) {
    if (input.current) input.current.value = ''
    if (f && (!/\.(mp4|mov|mkv|webm)$/i.test(f.name) || f.size >= 3 * 1024 ** 3))
      return toast.error('Escolha MP4, MOV, MKV ou WebM menor que 3 GB.')
    pick(f)
    if (f) setValue('url', '')
  }
  function toggle(k: 'upper' | 'karaoke' | 'zoom' | 'normalize' | 'tighten', label: string) {
    return (
      <div className="toggle">
        {label}
        <Switch aria-label={label} checked={v[k]} onCheckedChange={(x) => setValue(k, x)} />
      </div>
    )
  }
  function slider(
    k: 'share' | 'pause' | 'words' | 'size' | 'outline' | 'position',
    label: string,
    lo: number,
    hi: number,
    unit = '',
  ) {
    return (
      <div className="control">
        <div className="line">
          {label}
          <output>
            {k === 'pause' ? (v[k] / 100).toFixed(2).replace('.', ',') : v[k]}
            {unit}
          </output>
        </div>
        <Slider
          min={lo}
          max={hi}
          value={[v[k]]}
          aria-label={label}
          onValueChange={([x]) => setValue(k, x)}
        />
      </div>
    )
  }
  async function submit(data: Values) {
    if (
      !file &&
      !/^https:\/\/(?:(?:www|m)\.)?(?:youtube\.com\/(?:watch\?v=|shorts\/)|youtu\.be\/)[\w-]{11}(?:[?&].*)?$/.test(
        data.url,
      )
    )
      return toast.error('Escolha um arquivo ou informe um link do YouTube.')
    const body = new FormData()
    for (const [k, x] of Object.entries(data)) body.append(k, String(x))
    if (file) body.append('file', file)
    try {
      await api('/criar', body)
      reset({ ...data, url: '', start: '', end: '' })
      select()
      open('video')
      await client.invalidateQueries({ queryKey: ['projetos'] })
      toast.success('Projeto adicionado à biblioteca.')
    } catch (e) {
      error(e)
    }
  }
  return (
    <Card className="cutCard">
      <form className="cuts" onSubmit={handleSubmit(submit, () => open('video'))}>
        <div className="line">
          <h2>1. Escolha o vídeo</h2>
          <Badge variant="secondary">{v.aspect} · PT-BR</Badge>
        </div>
        <input
          type="file"
          hidden
          ref={input}
          accept=".mp4,.mov,.mkv,.webm"
          onChange={(e) => select(e.target.files?.[0])}
        />
        <Button
          variant="outline"
          type="button"
          className="drop"
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault()
            select(e.dataTransfer.files[0])
          }}
          onClick={() => input.current?.click()}
        >
          {file ? <FileVideo /> : <UploadCloud />}
          <span>{file?.name || 'Escolher ou arrastar vídeo'}</span>
          <small>
            {file ? (file.size / 1048576).toFixed(1) + ' MB' : 'MP4, MOV, MKV ou WebM · até 3 GB'}
          </small>
        </Button>
        {file ? (
          <Button variant="secondary" type="button" onClick={() => select()}>
            <X />
            Remover arquivo
          </Button>
        ) : (
          <label>
            Ou cole um link do YouTube
            <Input {...register('url')} placeholder="https://youtu.be/…" aria-label="Link do YouTube" />
          </label>
        )}
        <div className="line">
          <strong>2. Escolha o estilo</strong>
          <Button variant="ghost" type="button" size="sm" onClick={() => apply(saved())}>
            <RotateCcw />
            Meu padrão
          </Button>
        </div>
        <div className="styles">
          {Object.entries(styles).map(([name, c]) => (
            <Button
              key={name}
              variant="secondary"
              type="button"
              size="sm"
              onClick={() => {
                apply({
                  ...defaults,
                  ...c,
                  n: v.n,
                  lo: v.lo,
                  hi: v.hi,
                  filtro: v.filtro,
                  aspect: v.aspect,
                })
                toast.success('Estilo ' + name + ' aplicado.')
              }}
            >
              {name}
            </Button>
          ))}
        </div>
        <strong className="formSection">3. Ajuste os cortes</strong>
        <Tabs value={tab} onValueChange={open}>
          <TabsList className="w-full">
            <TabsTrigger value="video">
              <Frame />
              Vídeo
            </TabsTrigger>
            <TabsTrigger value="text">
              <Captions />
              Legendas
            </TabsTrigger>
            <TabsTrigger value="audio">
              <AudioLines />
              Ritmo
            </TabsTrigger>
          </TabsList>
          <TabsContent value="video">
            <div className="pathChoice" role="group" aria-label="Seleção de trechos">
              <button
                type="button"
                aria-pressed={v.mode === 'auto'}
                onClick={() => setValue('mode', 'auto')}
              >
                Melhores momentos
              </button>
              <button
                type="button"
                aria-pressed={v.mode === 'manual'}
                onClick={() => setValue('mode', 'manual')}
              >
                Trecho exato
              </button>
            </div>
            <small>
              {v.mode === 'auto'
                ? 'Escolha quantos cortes gerar e a duração de cada um.'
                : 'Defina onde seu único corte começa e termina.'}
            </small>
            {v.mode === 'auto' && (
              <div className="grid grid-cols-3 gap-3">
                {(['n', 'lo', 'hi'] as const).map((k, i) => (
                  <label key={k}>
                    {['Cortes', 'Mín. (s)', 'Máx. (s)'][i]}
                    <Input
                      type="number"
                      min={i ? 5 : 1}
                      max={i ? 180 : 10}
                      required
                      {...register(k, { valueAsNumber: true })}
                    />
                  </label>
                ))}
              </div>
            )}
            <div className="grid grid-cols-2 gap-3">
              <label>
                Início
                <Input {...register('start')} placeholder="00:00" />
              </label>
              <label>
                Fim
                <Input
                  {...register('end')}
                  placeholder={v.mode === 'manual' ? 'Ex. 00:45' : 'Até o fim'}
                />
              </label>
            </div>
            <small>
              {v.mode === 'manual'
                ? 'Use mm:ss ou hh:mm:ss. As pausas serão preservadas.'
                : 'Opcional · limite a busca a uma parte do vídeo (mm:ss).'}
            </small>
            <div className="grid grid-cols-2 gap-3">
              <label>
                Formato
                <Controller
                  control={control}
                  name="aspect"
                  render={({ field }) => (
                    <Choice
                      label="Formato"
                      name={field.name}
                      value={field.value}
                      onValueChange={field.onChange}
                      options={[
                        { value: '9:16', label: '9:16' },
                        { value: '4:5', label: '4:5' },
                        { value: '1:1', label: '1:1' },
                      ]}
                    />
                  )}
                />
              </label>
              <label>
                Enquadramento
                <Controller
                  control={control}
                  name="frame"
                  render={({ field }) => (
                    <Choice
                      label="Enquadramento"
                      name={field.name}
                      value={field.value}
                      onValueChange={field.onChange}
                      options={[
                        { value: 'face', label: 'Seguir rosto' },
                        { value: 'blur', label: 'Fundo desfocado' },
                        { value: 'split', label: 'Tela dividida' },
                      ]}
                    />
                  )}
                />
              </label>
            </div>
            {v.frame === 'split' && (
              <>
                <label>
                  Câmera na fonte
                  <Controller
                    control={control}
                    name="camera"
                    render={({ field }) => (
                      <Choice
                        label="Câmera na fonte"
                        name={field.name}
                        value={field.value}
                        onValueChange={field.onChange}
                        options={[
                          { value: 'left', label: 'Superior esquerda' },
                          { value: 'right', label: 'Superior direita' },
                        ]}
                      />
                    )}
                  />
                </label>
                {slider('share', 'Espaço da câmera', 25, 55, '%')}
              </>
            )}
          </TabsContent>
          <TabsContent value="text">
            <div className="toggle">
              Incluir legendas
              <Switch
                aria-label="Incluir legendas"
                checked={v.style !== 'off'}
                onCheckedChange={(x) => setValue('style', x ? 'green' : 'off')}
              />
            </div>
            {v.style === 'off' ? (
              <small>O arquivo SRT continua disponível no projeto.</small>
            ) : (
              <>
                <Preview v={v} file={file} move={(x) => setValue('position', x)} />
                <div className="grid grid-cols-2 gap-3">
                  <label>
                    Estilo
                    <Controller
                      control={control}
                      name="preset"
                      render={({ field }) => (
                        <Choice
                          label="Estilo"
                          name={field.name}
                          value={field.value}
                          onValueChange={field.onChange}
                          options={[
                            { value: 'bold', label: 'Negrito' },
                            { value: 'boxed', label: 'Caixa preta' },
                            { value: 'minimal', label: 'Leve' },
                          ]}
                        />
                      )}
                    />
                  </label>
                  <label>
                    Fonte
                    <Controller
                      control={control}
                      name="font"
                      render={({ field }) => (
                        <Choice
                          label="Fonte"
                          name={field.name}
                          value={field.value}
                          onValueChange={field.onChange}
                          options={['Arial', 'Impact', 'Georgia', 'Verdana'].map((value) => ({
                            value,
                            label: value,
                          }))}
                        />
                      )}
                    />
                  </label>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  {(['color', 'accent'] as const).map((k, i) => (
                    <label key={k} className="swatch">
                      <input type="color" {...register(k)} />
                      {i ? 'Destaque' : 'Texto'}
                    </label>
                  ))}
                </div>
                {slider('size', 'Tamanho', 40, 110, ' px')}
                {slider('position', 'Posição vertical', 15, 82, '%')}
                <Accordion type="single" collapsible>
                  <AccordionItem value="mais">
                    <AccordionTrigger>Ajustes de texto</AccordionTrigger>
                    <AccordionContent className="grid gap-4">
                      {slider('words', 'Palavras por linha', 1, 6)}
                      {slider('outline', 'Contorno', 0, 12, ' px')}
                      {toggle('upper', 'Letras maiúsculas')}
                      {toggle('karaoke', 'Destacar palavra falada')}
                    </AccordionContent>
                  </AccordionItem>
                </Accordion>
              </>
            )}
          </TabsContent>
          <TabsContent value="audio">
            {v.mode === 'auto' ? (
              <>
                {toggle('tighten', 'Encurtar pausas')}
                {v.tighten && slider('pause', 'Pausa máxima', 20, 150, ' s')}
              </>
            ) : (
              <small>O corte manual preserva o tempo original.</small>
            )}
            {toggle('zoom', 'Zoom em momentos de ênfase')}
            {toggle('normalize', 'Nivelar volume')}
            <label>
              Palavrões
              <Controller
                control={control}
                name="filtro"
                render={({ field }) => (
                  <Choice
                    label="Palavrões"
                    name={field.name}
                    value={field.value}
                    onValueChange={field.onChange}
                    options={[
                      { value: 'mute', label: 'Silenciar e mascarar nas legendas' },
                      { value: 'mask', label: 'Mascarar só nas legendas' },
                      { value: 'off', label: 'Manter áudio e texto originais' },
                    ]}
                  />
                )}
              />
            </label>
            <small>Confira a prévia antes de publicar. O filtro depende da transcrição.</small>
          </TabsContent>
        </Tabs>
        {Object.keys(errors).length > 0 && <p role="alert">{Object.values(errors)[0]?.message}</p>}
        <div className="footerCut">
          <Button
            type="button"
            variant="outline"
            onClick={() => {
              const c = config.safeParse(v)
              if (!c.success || v.lo > v.hi) return toast.error('Confira os ajustes.')
              localStorage.setItem(storage, JSON.stringify(c.data))
              toast.success('Preferências salvas neste navegador.')
            }}
          >
            <Bookmark />
            Salvar padrão
          </Button>
          <Button disabled={isSubmitting}>
            <Scissors />
            {isSubmitting ? 'Enviando…' : v.mode === 'manual' ? 'Gerar trecho' : 'Gerar cortes'}
          </Button>
        </div>
      </form>
    </Card>
  )
}
