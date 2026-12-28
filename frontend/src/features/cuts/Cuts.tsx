import { Choice } from '../../components/Choice'
import { useState, useRef, useEffect } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { toast } from 'sonner'
import { useNavigate } from '@tanstack/react-router'
import {
  Bookmark,
  Scissors,
  FileVideo,
  UploadCloud,
  RotateCcw,
  X,
  AudioLines,
} from 'lucide-react'
import { api, client, error, starting } from '../../lib/api'
import { config, defaults, styles, type Config } from './styles'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Slider } from '../../components/ui/slider'
import { Switch } from '../../components/ui/switch'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../../components/ui/select'
import { Accordion, AccordionItem, AccordionTrigger, AccordionContent } from '../../components/ui/accordion'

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
  .extend({ mode: z.enum(['auto', 'manual']), revisar: z.boolean(), start: stamp, end: stamp, url: z.string().trim() })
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
        {v.style !== 'off' && <div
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
        </div>}
      </div>
      <small>{v.style === 'off' ? 'Prévia aproximada, sem legenda' : 'Prévia aproximada. Arraste a legenda para mudar a altura.'}</small>
    </div>
  )
}
export default function Cuts() {
  const input = useRef<HTMLInputElement>(null)
  const [file, pick] = useState<File>()
  const [styleName, setStyleName] = useState('')
  const [opened, open] = useState<string[]>([])
  const go = useNavigate()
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
    defaultValues: { ...saved(), url: '', mode: 'auto', revisar: false, start: '', end: '' },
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
  function toggle(k: 'upper' | 'karaoke' | 'zoom' | 'normalize' | 'tighten' | 'revisar', label: string) {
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
      await starting(async () => {
        await api('/criar', body)
        await client.invalidateQueries({ queryKey: ['projetos'] })
      })
      await go({ to: '/' })
    } catch (e) {
      error(e)
    }
  }
  const times = (
    <div className="grid grid-cols-2 gap-3">
      <label>
        Início
        <Input {...register('start')} placeholder="00:00" />
      </label>
      <label>
        Fim
        <Input {...register('end')} placeholder={v.mode === 'manual' ? 'Ex. 00:45' : 'Até o fim'} />
      </label>
    </div>
  )
  return (
    <>
      <h1>Cortar vídeo</h1>
      <form
        className="cuts"
        onSubmit={handleSubmit(submit, () => {
          if (v.mode === 'auto') open((o) => [...new Set([...o, 'trecho'])])
        })}
      >
        <div className="cutsMain panel">
          <section>
            <h2>Qual vídeo?</h2>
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
          </section>
          <section>
            <h2>O que cortar?</h2>
            <div className="pathChoice" role="group" aria-label="Seleção de trechos">
              <Button variant="ghost" type="button" aria-pressed={v.mode === 'auto'} onClick={() => setValue('mode', 'auto')}>
                Melhores momentos
              </Button>
              <Button variant="ghost" type="button" aria-pressed={v.mode === 'manual'} onClick={() => setValue('mode', 'manual')}>
                Trecho exato
              </Button>
            </div>
            {v.mode === 'auto' && (
              <div className="durationControl">
                <div className="durationHeading"><span>Duração dos cortes</span><strong>{v.lo}–{v.hi} s</strong></div>
                <Controller
                  control={control}
                  name="lo"
                  render={({ field: minField }) => (
                    <Controller
                      control={control}
                      name="hi"
                      render={({ field: maxField }) => (
                        <Slider
                          aria-label="Faixa de duração dos cortes em segundos"
                          min={5}
                          max={180}
                          step={5}
                          minStepsBetweenThumbs={1}
                          value={[minField.value, maxField.value]}
                          onValueChange={([lo, hi]) => {
                            minField.onChange(lo)
                            maxField.onChange(hi)
                          }}
                        />
                      )}
                    />
                  )}
                />
                <div className="durationEnds"><span>5 s</span><span>3 min</span></div>
                <div className="durationCount">
                  <span>Quantidade</span>
                  <Controller
                    control={control}
                    name="n"
                    render={({ field }) => (
                      <Select value={String(field.value)} onValueChange={(x) => field.onChange(Number(x))}>
                        <SelectTrigger aria-label="Quantidade de cortes"><SelectValue /></SelectTrigger>
                        <SelectContent>{Array.from({ length: 10 }, (_, i) => <SelectItem key={i + 1} value={String(i + 1)}>{i + 1} {i === 0 ? 'corte' : 'cortes'}</SelectItem>)}</SelectContent>
                      </Select>
                    )}
                  />
                </div>
              </div>
            )}
            {v.mode === 'auto' && toggle('revisar', 'Quero escolher os trechos antes de gerar')}
            {v.mode === 'manual' && (
              <>
                {times}
                <small>Use mm:ss ou hh:mm:ss, de 2 segundos a 3 minutos. As pausas serão preservadas.</small>
              </>
            )}
          </section>
          <section>
            <h2>Como vai ficar?</h2>
            <div className="grid grid-cols-2 gap-3">
              <label>
                Estilo
          <Select value={styleName} onValueChange={(name) => {
            const custom = JSON.parse(localStorage.getItem('chill.styles') || '{}') as Record<string, Partial<Config>>
            const preset = {...styles, ...custom}[name]
            if (!preset) return
            apply({...defaults,...preset,n:v.n,lo:v.lo,hi:v.hi,filtro:v.filtro,aspect:v.aspect})
            setStyleName(name)
            toast.success('Estilo ' + name + ' aplicado.')
          }}>
            <SelectTrigger aria-label="Estilo do vídeo"><SelectValue placeholder="Padrão" /></SelectTrigger>
            <SelectContent>
              {Object.keys(styles).map((name)=><SelectItem key={name} value={name}>{name}</SelectItem>)}
              {Object.keys(JSON.parse(localStorage.getItem('chill.styles') || '{}') as Record<string,Partial<Config>>).map((name)=><SelectItem key={name} value={name}>{name} · salvo</SelectItem>)}
            </SelectContent>
          </Select>
              </label>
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
            </div>
          </section>
          <section>
            <h2>Ajustes finos</h2>
            <p>Opcional. Já vem pronto para usar.</p>
            <Accordion type="multiple" value={opened} onValueChange={open}>
              {v.mode === 'auto' && (
                <AccordionItem value="trecho">
                  <AccordionTrigger>Procurar só em uma parte do vídeo</AccordionTrigger>
                  <AccordionContent className="grid gap-4">
                    {times}
                    <small>Use mm:ss. Em branco, procura no vídeo inteiro.</small>
                  </AccordionContent>
                </AccordionItem>
              )}
              <AccordionItem value="quadro">
                <AccordionTrigger>Enquadramento</AccordionTrigger>
                <AccordionContent className="grid gap-4">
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
                        { value: 'interview', label: 'Entrevista' },
                      ]}
                    />
                  )}
                />
              </label>
            {v.frame === 'interview' && (
              <small>
                Para duas pessoas lado a lado: mostra quem fala, a dupla ou o quadro inteiro. Para corrigir por
                trecho, ative a revisão.
              </small>
            )}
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
                </AccordionContent>
              </AccordionItem>
              <AccordionItem value="legenda">
                <AccordionTrigger>Legendas</AccordionTrigger>
                <AccordionContent className="grid gap-4">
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
                      {slider('words', 'Palavras por linha', 1, 6)}
                      {slider('outline', 'Contorno', 0, 12, ' px')}
                      {toggle('upper', 'Letras maiúsculas')}
                      {toggle('karaoke', 'Destacar palavra falada')}
                    </>
                  )}
                </AccordionContent>
              </AccordionItem>
              <AccordionItem value="som">
                <AccordionTrigger>Som e ritmo</AccordionTrigger>
                <AccordionContent className="grid gap-4">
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
                </AccordionContent>
              </AccordionItem>
              <AccordionItem value="guardar">
                <AccordionTrigger>Guardar estes ajustes</AccordionTrigger>
                <AccordionContent className="grid gap-4">
          <div className="saveStyle">
            <Input aria-label="Nome do estilo" placeholder="Nome do estilo" value={styleName.startsWith('novo:')?styleName.slice(5):''} onChange={e=>setStyleName('novo:'+e.target.value)} />
            <Button type="button" variant="secondary" disabled={!styleName.startsWith('novo:')||!styleName.slice(5).trim()} onClick={()=>{
              const name=styleName.slice(5).trim().slice(0,32)
              const custom=JSON.parse(localStorage.getItem('chill.styles')||'{}') as Record<string,Partial<Config>>
              custom[name]=Object.fromEntries(Object.entries(v).filter(([key])=>key!=='url')) as Partial<Config>
              localStorage.setItem('chill.styles',JSON.stringify(custom))
              setStyleName(name)
              toast.success('Estilo salvo.')
            }}>Salvar estilo</Button>
          </div>
                  <div className="flex flex-wrap gap-2">
                    <Button
                      type="button"
                      variant="secondary"
                      onClick={() => {
                        const c = config.safeParse(v)
                        if (!c.success || v.lo > v.hi) return toast.error('Confira os ajustes.')
                        localStorage.setItem(storage, JSON.stringify(c.data))
                        toast.success('Os próximos cortes já abrem com estes ajustes.')
                      }}
                    >
                      <Bookmark />
                      Usar sempre
                    </Button>
                    <Button variant="ghost" type="button" onClick={() => apply(saved())}>
                      <RotateCcw /> Voltar ao meu padrão
                    </Button>
                  </div>
                </AccordionContent>
              </AccordionItem>
            </Accordion>
          </section>
        </div>
        <aside className="cutsSide">
          <Preview v={v} file={file} move={(x) => setValue('position', x)} />
          {Object.keys(errors).length > 0 && <p role="alert">{Object.values(errors)[0]?.message}</p>}
          <Button size="lg" disabled={isSubmitting}>
            <Scissors />
            {isSubmitting
              ? 'Enviando…'
              : v.mode === 'manual'
                ? 'Gerar trecho'
                : v.revisar
                  ? 'Procurar trechos'
                  : v.n === 1
                    ? 'Gerar 1 corte'
                    : `Gerar ${v.n} cortes`}
          </Button>
        </aside>
      </form>
    </>
  )
}
