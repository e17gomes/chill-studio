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
export async function copy(value: string) {
  try {
    await navigator.clipboard.writeText(value)
    toast.success('Copiado.')
  } catch {
    await ask('Selecione o texto e pressione Ctrl+C.', 'Copiar', value)
  }
}
/** Avisa na hora do clique; o mesmo aviso vira confirmação, ou sai de cena para o erro aparecer. */
export async function starting(action: () => Promise<unknown>, done = 'Começou! Acompanhe em Meus vídeos.') {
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
  dark?: boolean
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
/** Faz um de cada vez e segue adiante se algum falhar. Devolve o que deu certo. */
export async function batch<T, R>(items: T[], run: (item: T) => Promise<R>) {
  const done: R[] = []
  let failure: unknown
  const id = toast.loading(`Processando ${items.length} ${items.length === 1 ? 'item' : 'itens'}…`)
  for (const item of items) {
    try {
      done.push(await run(item))
    } catch (e) {
      failure ??= e
    }
  }
  await update()
  toast.dismiss(id)
  if (failure) toast.error(`${done.length} de ${items.length} concluídos. ${failure instanceof Error ? failure.message : 'Tente de novo nos que ficaram.'}`)
  return done
}
/** Move vários para a lixeira, com um só pedido de confirmação e um só Desfazer. */
export async function discardMany(urls: string[], message: string) {
  if (!(await ask(message + '\n\nAs publicações no Buffer não serão alteradas.', 'Mover para a lixeira'))) return
  const done = await batch(urls, (url) => api<{ id: string }>(url, {}))
  if (done.length)
    toast.success(done.length === 1 ? '1 item movido para a lixeira.' : done.length + ' itens movidos para a lixeira.', {
      action: { label: 'Desfazer', onClick: () => void restoreMany(done.map((x) => x.id)) },
    })
}
export async function restoreMany(ids: string[]) {
  const done = await batch(ids, (id) => api('/restaurar/' + id, {}))
  if (done.length) toast.success(done.length === 1 ? '1 item restaurado.' : done.length + ' itens restaurados.')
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
