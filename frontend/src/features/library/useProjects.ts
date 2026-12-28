import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { listen } from '@tauri-apps/api/event'
import { api, client, type Project } from '../../lib/api'

export const finished = ['Pronto', 'Erro', 'Sem cortes', 'Interrompido', 'Aguardando revisão']
const queryKey = ['projetos']
export const projectsQuery = { queryKey, queryFn: () => api<Project[]>('/lista') }

/** Um ouvinte para o app inteiro, montado na moldura; as telas leem `projectsQuery`. */
export function useProjects() {
  const [deaf, setDeaf] = useState(false)
  const query = useQuery(projectsQuery)

  useEffect(() => {
    let alive = true
    let stop: (() => void) | undefined
    listen<Pick<Project, 'id' | 'estado' | 'msg'>>('projeto', ({ payload }) => {
      if (!alive) return
      const known = client.getQueryData<Project[]>(queryKey)?.some((p) => p.id === payload.id)
      // A finished state is only shown together with its clips, so it comes from /lista.
      if (!known || finished.includes(payload.estado)) void client.invalidateQueries({ queryKey })
      else
        client.setQueryData<Project[]>(queryKey, (list) =>
          list?.map((p) => (p.id === payload.id ? { ...p, ...payload } : p)),
        )
    }).then(
      (off) => (alive ? (stop = off) : off()),
      () => alive && setDeaf(true),
    )
    return () => {
      alive = false
      stop?.()
    }
  }, [])

  // Recovery only: every event or fetch restarts the wait; nothing is scheduled at rest.
  const active = query.data?.some((p) => !finished.includes(p.estado))
  const { refetch, dataUpdatedAt, errorUpdatedAt } = query
  useEffect(() => {
    if (!active) return
    const timer = setTimeout(() => void refetch(), deaf ? 3000 : 30000)
    return () => clearTimeout(timer)
  }, [active, deaf, refetch, dataUpdatedAt, errorUpdatedAt])

  return query
}
