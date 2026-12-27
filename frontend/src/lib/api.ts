import {ask} from '../components/Confirmation'
import {api} from './native'
export {api}
import { QueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
export const client = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
})
export function error(e: unknown) {
  toast.error(e instanceof Error ? e.message : 'Falha na operação.')
}
/** Avisa na hora do clique; o mesmo aviso vira confirmação, ou sai de cena para o erro aparecer. */
export async function starting(action: () => Promise<unknown>, done = 'Começou! Acompanhe o progresso na biblioteca.') {
  const id = toast.loading('Enviando para a fila…')
  try {
    await action()
    toast.success(done, { id, duration: 6000 })
  } catch (e) {
    toast.dismiss(id)
    throw e
  }
}
export function update() {
  return Promise.all(
    ['agenda', 'projetos', 'lixeira'].map((key) => client.invalidateQueries({ queryKey: [key] })),
  )
}
export const names = {
  chill: 'Chill Entretenimento',
  animacoes: 'Clube dos blocos',
  novelas: 'Novela de frutas',
}
export type Project = {
  tipo: 'criacao' | 'corte'
  id: string
  nome: string
  estado: string
  msg: string
  bytes:number
  clips: string[]
  sugestoes?: Record<string, { titulo: string; texto: string }>
}
export type Waste = { id: string; nome: string; tipo: string; data: string }
export const path = (p: Project, name: string) => p.id + '/' + encodeURIComponent(name)
export async function restore(id: string) {
  try {
    await api('/restaurar/' + id, {})
    await update()
    toast.success('Item restaurado.')
  } catch (e) {
    error(e)
  }
}
export async function discard(url: string, message: string) {
  if (!(await ask(message + '\n\nOs rascunhos e as publicações no Buffer não serão alterados.','Mover para a lixeira'))) return
  try {
    const { id } = await api<{ id: string }>(url, {})
    await update()
    toast.success('Movido para a lixeira.', {
      action: { label: 'Desfazer', onClick: () => void restore(id) },
    })
  } catch (e) {
    error(e)
  }
}
