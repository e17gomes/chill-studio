import { Choice } from '../../components/Choice'
import Cuts from '../cuts/Cuts'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Textarea } from '../../components/ui/textarea'
import { Controller, useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { toast } from 'sonner'
import { Clapperboard } from 'lucide-react'
import { api, client, error, starting } from '../../lib/api'
import { Library } from '../library/Library'
import Director from '../creations/Director'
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
  art: z.string(),
  cenario: z.enum(['auto', 'dia', 'floresta', 'noite', 'praia', 'cidade']),
  mode: z.string(),
  voiceN: z.string(),
  voiceA: z.string(),
  voiceB: z.string(),
  speed: z.string(),
  titulo: z.string().trim().min(1).max(36),
  nicho: z.enum(['novelas', 'animacoes']),
  script: z
    .string()
    .trim()
    .min(1)
    .max(10000)
    .refine((x) => x.split('\n').filter((s) => s.trim()).length <= 100, 'Use até 100 falas.'),
})
function Stories() {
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
      nicho: 'novelas',
      art: 'voxel',
      cenario: 'auto',
      mode: 'auto',
      voiceN: 'M2',
      voiceA: 'F1',
      voiceB: 'M4',
      speed: '1',
      script: '',
    },
  })
  const kids = watch('nicho') === 'animacoes'
  const mode = watch('mode')
  const script = watch('script')
  const art = watch('art')
  const cenario = watch('cenario')
  const previewArt = kids ? art : 'fruit'
  const previewScene = cenario === 'auto' ? 'dia' : cenario
  const styleNames: Record<string, string> = {
    voxel: 'Blocos cartoon',
    avatar: 'Avatares 3D',
    robots: 'Robôs clássicos',
    fruit: 'Personagens fruta',
    cartoon2d: 'Cartoon 2D',
  }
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
  function select(name: 'art' | 'mode', label: string, options: { value: string; label: string }[]) {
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
    if (getValues('mode') === 'narrator') {
      setValue('titulo', kids ? 'O último bloco' : 'O segredo da feira')
      setValue(
        'script',
        kids
          ? 'A ponte sumiu. Só sobrou um bloco.\nFoi então que os amigos ouviram um pedido de socorro.'
          : 'Moranga recebeu uma carta sem assinatura.\nDentro dela estava a foto que Limão tentou esconder.',
      )
      return
    }
    setValue('titulo', kids ? 'A ponte quebrada' : 'O recibo secreto')
    setValue(
      'script',
      (mode === 'auto'
        ? kids
          ? 'N: A ponte desabou antes do pôr do sol.\n'
          : 'N: Naquela manhã, alguém esvaziou o caixa.\n'
        : '') +
        (kids
          ? 'A: Como vamos atravessar o rio?\nB: Temos três blocos e uma corda!\nA: Espera. Tem alguém lá embaixo!'
          : 'A: O dinheiro da feira sumiu!\nB: Moranga, olha o recibo.\nA: Mas essa assinatura é minha!\nB: Então quem estava no caixa ontem?'),
    )
  }
  return (
    <form
      className="panel editor"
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
        } catch (e) {
          error(e)
        }
      })}
    >
      <h2>Anime um diálogo</h2>
      <label>
        Série
        <Controller
          control={control}
          name="nicho"
          render={({ field }) => (
            <Choice
              label="Série"
              name={field.name}
              value={field.value}
              onValueChange={field.onChange}
              options={[
                { value: 'novelas', label: 'Novela de frutas' },
                { value: 'animacoes', label: 'Clube dos blocos · infantil' },
              ]}
            />
          )}
        />
      </label>
      <div className="creationLook">
        {kids ? <label>Estilo visual
          <Controller control={control} name="art" render={({ field }) => <Select value={field.value} onValueChange={field.onChange}>
            <SelectTrigger aria-label="Estilo visual"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value="voxel">Aventura · blocos cartoon</SelectItem>
              <SelectItem value="cartoon2d">Cartoon 2D</SelectItem>
              <SelectItem value="avatar">Avatares · bonecos 3D</SelectItem>
              <SelectItem value="robots">Robôs · clássico</SelectItem>
            </SelectContent>
          </Select>} />
        </label> : <label>Estilo visual <div className="lookStatic">Frutas · personagens com figurino e cabelo</div></label>}
        <figure className="lookPreview" aria-live="polite">
          <img
            src={`/previews/3d-${previewArt}-${previewScene}.webp`}
            alt={`Prévia de ${styleNames[previewArt]} em cenário de ${previewScene}`}
          />
          <figcaption className="lookCaption">
            {styleNames[previewArt] || 'Aventura infantil'} · {cenario === 'auto' ? 'cenários pela fala' : previewScene}
          </figcaption>
        </figure>
      </div>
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
      <Button type="button" variant="secondary" onClick={sample}>
        Carregar exemplo
      </Button>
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
        Até 100 linhas. Para descrever seus próprios personagens e lugares, use a aba Diretor.
      </small>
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
      <small>Render local · 720 × 1280 · 24 fps · vozes em português e legendas</small>
      <Button disabled={isSubmitting}>
        <Clapperboard />
        Gerar episódio
      </Button>
    </form>
  )
}
export default function Studio({ stories = false }: { stories?: boolean }) {
  return (
    <>
      <div className="workHead">
        <h1>{stories ? 'Criar episódio' : 'Criar cortes'}</h1>
        <Button variant="ghost" onClick={() => document.querySelector('.shelf')?.scrollIntoView({ block: 'start' })}>
          Ver projetos ↓
        </Button>
      </div>
      <div className={stories ? 'workspace stories' : 'workspace'}>
        {stories ? (
          <Tabs className="creationModes min-w-0" defaultValue="director">
            <TabsList aria-label="Modo de criação">
              <TabsTrigger value="director">Diretor · por cenas</TabsTrigger>
              <TabsTrigger value="local">Animação local</TabsTrigger>
            </TabsList>
            <TabsContent value="director" forceMount>
              <Director />
            </TabsContent>
            <TabsContent value="local">
              <Stories />
            </TabsContent>
          </Tabs>
        ) : (
          <Cuts />
        )}
        <Library />
      </div>
    </>
  )
}
