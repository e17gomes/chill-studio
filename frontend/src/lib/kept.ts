import { useCallback, useSyncExternalStore } from 'react'

const kept = new Map<string, unknown>()
const listeners = new Set<() => void>()
const listen = (f: () => void) => (listeners.add(f), () => void listeners.delete(f))

/** Como useState, mas o valor sobrevive à troca de tela até fechar o app. Quem responde depois da troca também grava. */
export function useKept<T>(key: string, initial: T | (() => T)) {
  if (!kept.has(key)) kept.set(key, initial instanceof Function ? initial() : initial)
  const value = useSyncExternalStore(listen, () => kept.get(key) as T)
  const set = useCallback((next: T | ((old: T) => T)) => {
    kept.set(key, next instanceof Function ? next(kept.get(key) as T) : next)
    listeners.forEach((f) => f())
  }, [key])
  return [value, set] as const
}
