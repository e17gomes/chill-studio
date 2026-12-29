import type { ReactNode } from 'react'
import { ArrowLeft, ArrowRight, Check } from 'lucide-react'
import { Button } from './ui/button'
import { TabsList, TabsTrigger } from './ui/tabs'
import './steps.css'

type Step = readonly [id: string, label: string]

/** O botão clicado sai da tela com a etapa; o foco segue para a aba aberta. */
export function focusStep(id: string) {
  requestAnimationFrame(() => document.querySelector<HTMLElement>(`[data-step="${id}"]`)?.focus())
}

export function StepList({ steps, step, done, label }: { steps: readonly Step[]; step: string; done: Record<string, boolean>; label: string }) {
  return (
    <TabsList className="steps" aria-label={label}>
      {steps.map(([id, name], i) => (
        <TabsTrigger key={id} value={id} data-step={id} data-done={!!done[id]}>
          <i aria-hidden="true">{done[id] && step !== id ? <Check /> : i + 1}</i> {name}
        </TabsTrigger>
      ))}
    </TabsList>
  )
}

/** Voltar e avançar no mesmo lugar em todas as etapas. `children` é a ação própria da etapa. */
export function StepNav({ steps, step, go, next = true, children }: { steps: readonly Step[]; step: string; go: (id: string) => void; next?: boolean; children?: ReactNode }) {
  const here = steps.findIndex(([id]) => id === step)
  const after = next && steps[here + 1]
  return (
    <footer className="stepNav">
      {here > 0 && (
        <Button type="button" variant="ghost" onClick={() => go(steps[here - 1][0])}>
          <ArrowLeft aria-hidden="true" /> {steps[here - 1][1]}
        </Button>
      )}
      {children}
      {after && (
        <Button type="button" className="next" onClick={() => go(after[0])}>
          Próximo: {after[1]} <ArrowRight aria-hidden="true" />
        </Button>
      )}
    </footer>
  )
}
