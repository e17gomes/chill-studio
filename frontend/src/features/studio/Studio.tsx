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
import { api, client, error } from '../../lib/api'
import { Library } from '../library/Library'
import Director from '../creations/Director'
import './workspace.css'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '../../components/ui/tabs'

const voices = [
  { value: 'pf_dora', label: 'Dora' },
  { value: 'pm_alex', label: 'Alex' },
  { value: 'pm_santa', label: 'Santa' },
]
const episode = z.object({
  art: z.string(),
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
    .max(650)
    .refine((x) => x.split('\n').filter((s) => s.trim()).length <= 16, 'Use até 16 falas.'),
})
async function refresh() {
  await client.invalidateQueries({ queryKey: ['projetos'] })
  toast.success('Projeto adicionado à biblioteca.')
}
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
      mode: 'auto',
      voiceN: 'pm_santa',
      voiceA: 'pf_dora',
      voiceB: 'pm_alex',
      speed: '1',
      script: '',
    },
  })
  const kids = watch('nicho') === 'animacoes'
  const mode = watch('mode')
  const script = watch('script')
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
          await api('/episodio', j)
          await refresh()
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
      {kids ? (
        select('art', 'Arte infantil', [
          { value: 'voxel', label: 'Aventura · blocos cartoon' },
          { value: 'avatar', label: 'Avatares · bonecos 3D' },
          { value: 'robots', label: 'Robôs · clássico' },
        ])
      ) : (
        <small>Frutas · personagens com figurino e cabelo</small>
      )}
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
          rows={5}
          placeholder={'A: Onde está o mapa?\nB: Olha atrás da porta!'}
          required
          maxLength={650}
        />
      </label>
      {Object.keys(errors).length > 0 && <p role="alert">Confira o título e escreva de 1 a 16 falas.</p>}
      <small>
        {mode === 'auto'
          ? 'Use N: para narrar e A: ou B: para diálogo. Sem marcação, uma linha vira narração e várias alternam A e B.'
          : mode === 'dialogue'
            ? 'As falas alternam entre A e B. Use A: ou B: para definir a ordem.'
            : 'Uma voz lê todo o texto.'}{' '}
        Até 16 linhas.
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
      <small>3D local · 720 × 1280 · 24 fps · vozes em português e legendas</small>
      <Button className="primary" disabled={isSubmitting}>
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
        <button onClick={() => document.querySelector('.shelf')?.scrollIntoView({ block: 'start' })}>
          Ver projetos ↓
        </button>
      </div>
      <div className={stories ? 'workspace stories' : 'workspace'}>
        {stories ? (
          <Tabs className="creationModes min-w-0" defaultValue="director">
            <TabsList aria-label="Modo de criação">
              <TabsTrigger value="director">Diretor · por cenas</TabsTrigger>
              <TabsTrigger value="local">3D local</TabsTrigger>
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
