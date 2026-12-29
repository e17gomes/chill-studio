import { Choice } from '../../components/Choice'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Textarea } from '../../components/ui/textarea'
import { Controller, useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { toast } from 'sonner'
import { useNavigate } from '@tanstack/react-router'
import { Clapperboard } from 'lucide-react'
import { api, client, error, starting } from '../../lib/api'
import Dark from '../creations/Dark'
import Director from '../creations/Director'
import { looks } from '../creations/directorPlan'
import './workspace.css'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '../../components/ui/tabs'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../../components/ui/select'

const voices = [
  { value: 'F1', label: 'Feminina 1 · média' },
  { value: 'F2', label: 'Feminina 2 · aguda' },
  { value: 'F3', label: 'Feminina 3 · média' },
  { value: 'F4', label: 'Feminina 4 · aguda' },
  { value: 'F5', label: 'Feminina 5 · grave' },
  { value: 'M1', label: 'Masculina 1 · aguda' },
  { value: 'M2', label: 'Masculina 2 · grave' },
  { value: 'M3', label: 'Masculina 3 · grave' },
  { value: 'M4', label: 'Masculina 4 · média' },
  { value: 'M5', label: 'Masculina 5 · grave' },
]
const episode = z.object({
  visual: z.enum(['2d', 'roblox', 'minecraft']),
  dupla: z.enum(['amigos', 'bichos', 'floresta', 'espaco']),
  cenario: z.enum(['auto', 'dia', 'floresta', 'noite', 'praia', 'cidade']),
  mode: z.string(),
  voiceN: z.string(),
  voiceA: z.string(),
  voiceB: z.string(),
  speed: z.string(),
  titulo: z.string().trim().min(1).max(36),
  script: z
    .string()
    .trim()
    .min(1)
    .max(10000)
    .refine((x) => x.split('\n').filter((s) => s.trim()).length <= 100, 'Use até 100 falas.'),
})
const pairs = [
  { value: 'amigos', label: 'Bia e Leo · crianças' },
  { value: 'bichos', label: 'Mel e Tobi · gata e cachorro' },
  { value: 'floresta', label: 'Nina e Rui · coelha e raposa' },
  { value: 'espaco', label: 'Zuri e Pino · alien e robô' },
]
function Stories() {
  const go = useNavigate()
  const {
    register,
    control,
    handleSubmit,
    setValue,
    getValues,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<z.infer<typeof episode>>({
    resolver: zodResolver(episode),
    defaultValues: {
      visual: '2d',
      dupla: 'amigos',
      cenario: 'auto',
      mode: 'auto',
      voiceN: 'M2',
      voiceA: 'F1',
      voiceB: 'M4',
      speed: '1',
      script: '',
    },
  })
  const mode = watch('mode')
  const script = watch('script')
  const dupla = watch('dupla')
  const visual = watch('visual')
  const cenario = watch('cenario')
  const previewScene = cenario === 'auto' ? 'dia' : cenario
  const pair = pairs.find((p) => p.value === dupla)!.label
  const narrator =
    mode === 'narrator' ||
    (mode === 'auto' &&
      (/^\s*(n|narrador)\s*:/im.test(script) ||
        (!!script.trim() && !script.trim().includes('\n') && !/^\s*[ab]\s*:/i.test(script))))
  const dialogue =
    mode === 'dialogue' ||
    (mode === 'auto' &&
      (!narrator ||
        (script.trim().includes('\n') &&
          script.split('\n').some((s) => s.trim() && !/^\s*(n|narrador)\s*:/i.test(s)))))
  function select(name: 'mode' | 'visual', label: string, options: { value: string; label: string }[]) {
    return (
      <label>
        {label}
        <Controller
          control={control}
          name={name}
          render={({ field }) => (
            <Choice label={label} value={field.value} onValueChange={field.onChange} options={options} />
          )}
        />
      </label>
    )
  }
  function sample() {
    setValue('titulo', 'A ponte quebrada')
    setValue(
      'script',
      getValues('mode') === 'narrator'
        ? 'A ponte sumiu. Só sobrou uma tábua.\nFoi então que os amigos ouviram um pedido de socorro.'
        : (mode === 'auto' ? 'N: A ponte desabou antes do pôr do sol.\n' : '') +
            'A: Como vamos atravessar o rio?\nB: Temos três tábuas e uma corda!\nA: Espera. Tem alguém lá embaixo!',
    )
  }
  return (
    <form
      className="panel quick"
      onSubmit={handleSubmit(async (j) => {
        try {
          await starting(async () => {
          const payload: typeof j & { scenePlan?: string[] } = { ...j }
          if (j.cenario === 'auto') {
            try {
              const config = await api<{ gemini: boolean; opencode: Record<string, string> }>('/api/diretor')
              const provider = config.gemini ? 'gemini' : 'opencode'
              const model = localStorage.getItem('director.model') || Object.keys(config.opencode)[0]
              const lines = j.script.split('\n').map((line) => line.trim()).filter(Boolean)
                .map((line) => line.replace(/^(?:a|b|n|narrador)\s*:\s*/i, ''))
              const result = await api<{ scenes: string[] }>('/api/diretor/cenarios', { lines, provider, model })
              payload.scenePlan = result.scenes
              toast.message('A IA definiu os cenários a partir das falas.')
            } catch {
              toast.warning('IA de cenários indisponível; usando leitura local das falas.')
            }
          }
          await api('/episodio', payload)
          await client.invalidateQueries({ queryKey: ['projetos'] })
          })
          await go({ to: '/' })
        } catch (e) {
          error(e)
        }
      })}
    >
      <div className="editor">
      <div className="line flex-wrap">
        <p>Escreva só as falas. Os personagens já vêm prontos.</p>
        <Button type="button" variant="secondary" onClick={sample}>
          Carregar exemplo
        </Button>
      </div>
      <label>
        Título do episódio
        <Input {...register('titulo')} required maxLength={36} />
      </label>
      <label>
        Roteiro · uma fala por linha
        <Textarea
          {...register('script')}
          rows={12}
          placeholder={'A: Onde está o mapa?\nB: Olha atrás da porta!'}
          required
          maxLength={10000}
        />
      </label>
      {Object.keys(errors).length > 0 && <p role="alert">Confira o título e escreva de 1 a 100 falas.</p>}
      <small>
        {mode === 'auto'
          ? 'Use N: para narrar e A: ou B: para diálogo. Sem marcação, uma linha vira narração e várias alternam A e B.'
          : mode === 'dialogue'
            ? 'As falas alternam entre A e B. Use A: ou B: para definir a ordem.'
            : 'Uma voz lê todo o texto.'}{' '}
        Até 100 linhas. Para criar seus próprios personagens e lugares, use “Com roteiro”.
      </small>
      </div>
      <div className="editor">
        <figure className="lookPreview" aria-live="polite">
          <img
            src={`/previews/${visual}-${dupla}-${previewScene}.webp`}
            alt={`Prévia de ${pair} em cenário de ${previewScene}`}
          />
          <figcaption className="lookCaption">
            {cenario === 'auto' ? 'O cenário muda com as falas' : pair}
          </figcaption>
        </figure>
      {select('visual', 'Visual', looks.filter((l) => l.value !== '3d'))}
      <label>
        Personagens
        <Controller
          control={control}
          name="dupla"
          render={({ field }) => (
            <Choice
              label="Personagens"
              name={field.name}
              value={field.value}
              onValueChange={field.onChange}
              options={pairs}
            />
          )}
        />
      </label>
      <label>Cenário
        <Controller control={control} name="cenario" render={({ field }) => <Select value={field.value} onValueChange={field.onChange}>
          <SelectTrigger aria-label="Cenário"><SelectValue /></SelectTrigger>
          <SelectContent>
            <SelectItem value="auto">Automático · acompanha as falas</SelectItem>
            <SelectItem value="dia">Dia · céu claro</SelectItem>
            <SelectItem value="floresta">Floresta · verde</SelectItem>
            <SelectItem value="noite">Noite · azul escuro</SelectItem>
            <SelectItem value="praia">Praia · oceano</SelectItem>
            <SelectItem value="cidade">Cidade · prédios</SelectItem>
          </SelectContent>
        </Select>} />
      </label>
      <details className="voicesBox">
        <summary>Vozes e velocidade</summary>{' '}
        {select('mode', 'Interpretação', [
          { value: 'auto', label: 'Automática pelo roteiro' },
          { value: 'dialogue', label: 'Diálogo entre personagens' },
          { value: 'narrator', label: 'Só narrador' },
        ])}
        {(['voiceA', 'voiceB', 'voiceN', 'speed'] as const).map((name, i) => {
          if ((i < 2 && !dialogue) || (i === 2 && !narrator)) return null
          const label = ['Voz A · esquerda', 'Voz B · direita', 'Voz do narrador', 'Velocidade da fala'][
            i
          ]
          return (
            <label key={name}>
              {label}
              <Controller
                control={control}
                name={name}
                render={({ field }) => (
                  <Choice
                    label={label}
                    name={name}
                    value={field.value}
                    onValueChange={field.onChange}
                    options={
                      i === 3
                        ? [
                            { value: '0.9', label: '0,9×' },
                            { value: '1', label: 'Normal' },
                            { value: '1.1', label: '1,1×' },
                          ]
                        : voices
                    }
                  />
                )}
              />
            </label>
          )
        })}
      </details>{' '}
      <Button disabled={isSubmitting}>
        <Clapperboard />
        Gerar episódio
      </Button>
      </div>
    </form>
  )
}
export default function Studio() {
  return (
    <Tabs className="creationModes gap-6 min-w-0" defaultValue="director">
      <div className="line flex-wrap">
        <h1>Criar episódio</h1>
        <TabsList aria-label="Modo de criação" className="w-auto">
          <TabsTrigger value="director" className="px-4">Com roteiro</TabsTrigger>
          <TabsTrigger value="dark" className="px-4">Canal dark</TabsTrigger>
          <TabsTrigger value="local" className="px-4">Diálogo rápido</TabsTrigger>
        </TabsList>
      </div>
      <TabsContent value="director" forceMount>
        <Director />
      </TabsContent>
      <TabsContent value="dark" forceMount>
        <Dark />
      </TabsContent>
      <TabsContent value="local">
        <Stories />
      </TabsContent>
    </Tabs>
  )
}
