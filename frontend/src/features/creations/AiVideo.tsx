import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { toast } from 'sonner'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Choice } from '../../components/Choice'
import { ask } from '../../components/Confirmation'
import { api, client, error } from '../../lib/api'
import type { Scene } from './directorPlan'

type Info = { chave: boolean; max: number; modelos: { value: string; label: string; preco: number }[] }
/** O que segue para a geração; null = tudo feito no Studio. */
export type AiPlan = { modelo: string; cenas: 'abertura' | 'todas'; limite: number }
const route = '/api/diretor/video-ia'
export const dollars = (n: number) => 'US$ ' + n.toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
/** Segundos cobrados por cena, com folga: a duração real só existe depois da voz. A IA faz de 3 a 15. */
const billed = (s: Scene) => Math.min(15, Math.max(3, s.line.trim() ? Math.ceil(s.line.trim().length / 11 + 1) : s.seconds || 4))

export function useAiVideo(scenes: Scene[]) {
  const { data: info } = useQuery({ queryKey: ['video-ia'], queryFn: () => api<Info>(route) })
  const [cenas, setCenas] = useState<'' | AiPlan['cenas']>('')
  const [modelo, setModelo] = useState('standard')
  const price = info?.modelos.find((m) => m.value === modelo)?.preco ?? 0
  const seconds = (cenas === 'abertura' ? scenes.slice(0, 1) : scenes).reduce((t, s) => t + billed(s), 0)
  const limite = Math.ceil(seconds * price * 100 - 1e-6) / 100
  const many = cenas === 'todas' && scenes.length > (info?.max ?? 30)
  const plan: AiPlan | null = cenas ? { modelo, cenas, limite } : null
  return { info, cenas, setCenas, modelo, setModelo, many, plan, ready: !cenas || (!!info?.chave && !many && limite > 0) }
}

export function AiVideo({ ai }: { ai: ReturnType<typeof useAiVideo> }) {
  const [key, setKey] = useState('')
  const [editing, edit] = useState(false)
  const [busy, wait] = useState(false)
  const { info } = ai
  async function send(value: string) {
    wait(true)
    try {
      client.setQueryData(['video-ia'], await api<Info>(route, { key: value }))
      setKey('')
      edit(false)
      toast.success(value ? 'Chave da fal salva.' : 'Chave da fal removida.')
    } catch (e) {
      error(e)
    } finally {
      wait(false)
    }
  }
  return (
    <fieldset className="grid gap-4 min-w-0 border-0 p-0 m-0" disabled={busy}>
      <div className="grid gap-4">
        <label>
          Imagem do vídeo
          <Choice
            label="Imagem do vídeo"
            value={ai.cenas}
            options={[
              { value: '', label: 'Animação do Studio · grátis' },
              { value: 'abertura', label: 'Primeira cena com IA' },
              { value: 'todas', label: 'Todas as cenas com IA' },
            ]}
            onValueChange={(v) => ai.setCenas(v as typeof ai.cenas)}
          />
        </label>
        {ai.cenas && info && (
          <label>
            Modelo de IA
            <Choice
              label="Modelo de IA"
              value={ai.modelo}
              options={info.modelos.map((m) => ({ value: m.value, label: m.label + ' · ' + dollars(m.preco * 5) + ' a cada 5 s' }))}
              onValueChange={ai.setModelo}
            />
          </label>
        )}
      </div>
      {ai.cenas && info && (!info.chave || editing) && (
        <form
          className="grid gap-3"
          onSubmit={(e) => {
            e.preventDefault()
            if (key.trim()) void send(key.trim())
          }}
        >
          <label>
            Chave de API da fal.ai
            <Input type="password" autoComplete="off" required value={key} onChange={(e) => setKey(e.target.value)} />
          </label>
          <small>
            A chave é protegida pelo Windows neste perfil e só vai para a fal.{' '}
            <a href="https://fal.ai/dashboard/keys" target="_blank" rel="noreferrer" className="text-primary hover:underline">
              Criar minha chave ↗
            </a>
          </small>
          <div className="flex flex-wrap gap-2">
            <Button type="submit" variant="secondary">Salvar chave</Button>
            {editing && <Button type="button" variant="ghost" onClick={() => edit(false)}>Cancelar</Button>}
          </div>
        </form>
      )}
      {ai.cenas && info?.chave && !editing && (
        <div className="line flex-wrap">
          <small>Chave da fal salva</small>
          <div className="flex flex-wrap gap-2 ml-auto">
            <Button type="button" variant="ghost" onClick={() => edit(true)}>Trocar chave</Button>
            <Button
              type="button"
              variant="ghost"
              onClick={async () => {
                if (await ask('Remover a chave da fal deste PC?', 'Remover chave')) void send('')
              }}
            >
              Remover chave
            </Button>
          </div>
        </div>
      )}
      {ai.many && <p role="alert">Com IA em todas as cenas, use até {info?.max} cenas.</p>}
      {ai.plan && !ai.many && (
        <p>
          Gasto máximo neste episódio: <strong>{dollars(ai.plan.limite)}</strong>, cobrado pela fal na sua conta. Uma imagem
          e a descrição de cada cena feita com IA são enviadas para lá. A boca se mexe, mas não acompanha a fala com exatidão.
        </p>
      )}
    </fieldset>
  )
}
