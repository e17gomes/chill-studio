import { Button } from './components/ui/button'
import Modules from './features/modules/Modules'
import {Boxes} from 'lucide-react'
import {Confirmation} from './components/Confirmation'
import { createRoot } from 'react-dom/client'
import { useEffect, useState } from 'react'
import { QueryClientProvider } from '@tanstack/react-query'
import {
  createRootRoute,
  createRoute,
  createRouter,
  Link,
  Outlet,
  RouterProvider,
  useRouterState,
} from '@tanstack/react-router'
import { Toaster } from 'sonner'
import {
  CalendarDays,
  Clapperboard,
  Scissors,
  Trash2,
  Users,
  PanelLeftClose,
  PanelLeftOpen,
  Monitor,
} from 'lucide-react'
import './app/style.css'
import Studio from './features/studio/Studio'
import Agenda from './features/agenda/Agenda'
import Accounts from './features/accounts/Accounts'
import { Trash } from './features/library/Library'
import { client } from './lib/api'
import { WindowControls, dragHeader } from './app/WindowControls'
import { ScrollArea } from './components/ui/scroll-area'
import './app/shell.css'

const pages = [
  ['/', 'Cortes', Scissors, () => <Studio />],
  ['/criacoes', 'Criações', Clapperboard, () => <Studio stories />],
  ['/agenda', 'Agenda', CalendarDays, Agenda],
  ['/contas', 'Contas', Users, Accounts],
  ['/lixeira', 'Lixeira', Trash2, Trash],
  ['/modulos', 'Módulos', Boxes, Modules],
] as const
function Shell() {
  const pathname = useRouterState({ select: (s) => s.location.pathname })
  const page = pages.find(([path]) => path === pathname)
  const [compact, setCompact] = useState(() => localStorage.getItem('chill.nav') === 'compact')
  const [narrow, setNarrow] = useState(() => matchMedia('(max-width: 1119px)').matches)
  useEffect(() => {
    const mq = matchMedia('(max-width: 1119px)')
    const resize = () => setNarrow(mq.matches)
    function key(e: KeyboardEvent) {
      if (
        e.defaultPrevented ||
        e.repeat ||
        e.isComposing ||
        e.shiftKey ||
        e.metaKey ||
        (e.target instanceof HTMLElement &&
          e.target.closest('input,textarea,select,[contenteditable=true],[role=dialog],[role=listbox]'))
      )
        return
      if (e.ctrlKey && !e.altKey && e.code === 'KeyB' && !mq.matches) {
        e.preventDefault()
        setCompact((v) => !v)
      }
      if (e.altKey && !e.ctrlKey && /^[1-6]$/.test(e.key)) {
        e.preventDefault()
        void router.navigate({ to: pages[Number(e.key) - 1][0] })
      }
    }
    mq.addEventListener('change', resize)
    window.addEventListener('keydown', key)
    return () => {
      mq.removeEventListener('change', resize)
      window.removeEventListener('keydown', key)
    }
  }, [])
  useEffect(() => {
    localStorage.setItem('chill.nav', compact ? 'compact' : 'expanded')
  }, [compact])
  const toggle = compact ? 'Expandir menu' : 'Recolher menu'
  return (
    <div className="studioFrame" data-compact={compact || narrow}>
      <a className="skip" href="#conteudo">
        Pular para o conteúdo
      </a>
      <header className="studioBar" onMouseDown={dragHeader}>
        <div className="studioBrand">
          <svg aria-hidden="true" viewBox="0 0 32 20" fill="currentColor">
            <path d="M0 19 14 1v18zm17 0L31 1v18z" />
          </svg>
          <strong>Chill Studio</strong>
        </div>
        <Button
          variant="ghost" size="icon" className="collapseRail"
          type="button"
          aria-expanded={!compact}
          aria-controls="navigation"
          aria-keyshortcuts="Control+B"
          aria-label={toggle}
          title={toggle + ' (Ctrl+B)'}
          onClick={() => setCompact((v) => !v)}
        >
          {compact ? <PanelLeftOpen /> : <PanelLeftClose />}
        </Button>
        <span className="sectionTitle">{page?.[1]}</span>
        <WindowControls />
      </header>
      <nav id="navigation" className="studioRail" aria-label="Principal">
        <div className="railHeading">Produção</div>
        {pages.map(([path, label, Icon], i) => (
          <Link
            key={path}
            to={path}
            aria-label={label}
            title={label + ' (Alt+' + (i + 1) + ')'}
            aria-keyshortcuts={'Alt+' + (i + 1)}
            activeOptions={{ exact: true }}
            activeProps={{ className: 'current' }}
          >
            <Icon aria-hidden="true" />
            <span>{label}</span>
              <kbd aria-hidden="true">Alt {i + 1}</kbd>
          </Link>
        ))}
        <div className="railStatus" title="Processamento local · CPU">
          <Monitor aria-hidden="true" />
          <span>Local · CPU</span>
          <i />
        </div>
      </nav>
      <ScrollArea className="appScroll" type="auto">
        <main id="conteudo" tabIndex={-1}>
          <Outlet />
        </main>
      </ScrollArea>
      <Toaster
        theme="dark"
        richColors
        position="bottom-center"
        offset={{ bottom: 'var(--toast)' }}
        mobileOffset={{ bottom: 'var(--toast)' }}
      />
    </div>
  )
}
const rootRoute = createRootRoute({ component: Shell })
const routes = pages.map(([path, , , Component]) =>
  createRoute({ getParentRoute: () => rootRoute, path, component: () => <Component /> }),
)
const legacyPath = location.hash.slice(1)
if (location.pathname === '/' && pages.some(([path]) => path === legacyPath)) {
  history.replaceState(history.state, '', legacyPath + location.search)
}
const router = createRouter({ routeTree: rootRoute.addChildren(routes) })
router.subscribe('onResolved', ({ pathChanged }) => {
  if (pathChanged)
    document.querySelector('.appScroll > [data-slot=scroll-area-viewport]')?.scrollTo(0, 0)
})
createRoot(document.getElementById('root')!).render(
  <QueryClientProvider client={client}>
    <RouterProvider router={router} /><Confirmation/>
  </QueryClientProvider>,
)
