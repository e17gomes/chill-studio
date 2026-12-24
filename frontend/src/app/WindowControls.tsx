import { useEffect, useState, type MouseEvent } from 'react'
import { getCurrentWindow } from '@tauri-apps/api/window'
import { Copy, Minus, Square, X } from 'lucide-react'
import { toast } from 'sonner'

const desktop = (window as Window & { __CHILL_DESKTOP__?: boolean }).__CHILL_DESKTOP__ === true
const failed = () => toast.error('O Windows não conseguiu alterar a janela.')
export function dragHeader(e: MouseEvent<HTMLElement>) {
  if (!desktop || e.button !== 0 || (e.target as HTMLElement).closest('button,a,nav')) return
  e.preventDefault()
  const win = getCurrentWindow()
  if (e.detail === 2) void win.toggleMaximize().catch(failed)
  else void win.startDragging().catch(failed)
}
export function WindowControls() {
  const [ready, setReady] = useState(false)
  const [max, setMax] = useState(false)
  useEffect(() => {
    if (!desktop) return
    const win = getCurrentWindow()
    const sync = () => {
      void win.isMaximized().then(setMax).catch(failed)
    }
    void win
      .isMaximized()
      .then(async (value) => {
        setMax(value)
        await win.setDecorations(false)
        setReady(true)
      })
      .catch(failed)
    window.addEventListener('resize', sync)
    return () => window.removeEventListener('resize', sync)
  }, [])
  if (!ready) return null
  const win = getCurrentWindow()
  const label = max ? 'Restaurar' : 'Maximizar'
  return (
    <div className="windowControls" role="group" aria-label="Controles da janela">
      <button aria-label="Minimizar" title="Minimizar" onClick={() => void win.minimize().catch(failed)}>
        <Minus />
      </button>
      <button
        aria-label={label}
        title={label}
        onClick={() =>
          void win
            .toggleMaximize()
            .then(() => win.isMaximized())
            .then(setMax)
            .catch(failed)
        }
      >
        {max ? <Copy /> : <Square />}
      </button>
      <button
        aria-label="Fechar para a bandeja"
        title="Fechar para a bandeja"
        onClick={() => void win.hide().catch(failed)}
      >
        <X />
      </button>
    </div>
  )
}
