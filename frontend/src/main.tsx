import { Button } from './components/ui/button'
import Modules, { Storage } from './features/modules/Modules'
import {Confirmation} from './components/Confirmation'
import { createRoot } from 'react-dom/client'
import { Fragment, useEffect, useState, type ReactNode } from 'react'
import { QueryClientProvider } from '@tanstack/react-query'
import {
  createRootRoute,
  createRoute,
  createRouter,
  Link,
  Outlet,
  RouterProvider,
  useLocation,
} from '@tanstack/react-router'
import { Toaster } from 'sonner'
import {
  CalendarDays,
  Clapperboard,
  Film,
  Moon,
  Scissors,
  Settings,
  Trash2,
  PanelLeftClose,
  PanelLeftOpen,
} from 'lucide-react'
import './app/style.css'
import Studio from './features/studio/Studio'
import Cuts from './features/cuts/Cuts'
import Dark from './features/creations/Dark'
import Agenda from './features/agenda/Agenda'
import Accounts from './features/accounts/Accounts'
import { Library, Trash } from './features/library/Library'
import { finished, useProjects } from './features/library/useProjects'
import { client } from './lib/api'
import { WindowControls, dragHeader } from './app/WindowControls'
import { ScrollArea } from './components/ui/scroll-area'
import './app/shell.css'

const pages = [
  ['/', 'Meus vídeos', Film, Library],
  ['/cortes', 'Cortar vídeo', Scissors, Cuts],
  ['/dark', 'Canal dark', Moon, Dark],
  ['/criacoes', 'Episódio animado', Clapperboard, Studio],
  ['/agenda', 'Publicar', CalendarDays, Agenda],
  ['/lixeira', 'Lixeira', Trash2, Trash],
  ['/contas', 'Ajustes', Settings, Accounts],
] as const
/** Ajustes é um item só no menu; as partes ficam lado a lado dentro dele. */
const settings = [
  ['/contas', 'Contas', Accounts],
  ['/modulos', 'Recursos', Modules],
  ['/espaco', 'Espaço em disco', Storage],
] as const
function SettingsPage({ children }: { children: ReactNode }) {
  return (
    <div className="settings">
      <h1>Ajustes</h1>
      <nav aria-label="Partes dos Ajustes">
        {settings.map(([path, label]) => (
          <Link key={path} to={path} activeProps={{ className: 'current' }}>{label}</Link>
        ))}
      </nav>
      {children}
    </div>
  )
}
function Shell() {
  // Aqui o progresso chega em qualquer tela, com um ouvinte só.
  const working = useProjects().data?.filter((p) => !finished.includes(p.estado)).length ?? 0
  const inSettings = useLocation({ select: (l) => settings.some(([path]) => path === l.pathname) })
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
      if (e.altKey && !e.ctrlKey && /^[1-7]$/.test(e.key)) {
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
        <WindowControls />
      </header>
      <nav id="navigation" className="studioRail" aria-label="Principal">
        {pages.map(([path, label, Icon], i) => (
          <Fragment key={path}>
          {path === '/cortes' && <small className="railGroup">Criar</small>}
          <Link
            to={path}
            className={path === '/contas' && inSettings ? 'current' : undefined}
            aria-label={path === '/' && working ? `${label}, ${working} em andamento` : label}
            title={label + ' (Alt+' + (i + 1) + ')'}
            aria-keyshortcuts={'Alt+' + (i + 1)}
            activeOptions={{ exact: true }}
            activeProps={{ className: 'current' }}
          >
            <Icon aria-hidden="true" />
            <span>{label}</span>
            {path === '/' && working > 0 && <b aria-hidden="true">{working}</b>}
          </Link>
          </Fragment>
        ))}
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
const routes = [
  ...pages.filter(([path]) => path !== '/contas').map(([path, , , Component]) =>
    createRoute({ getParentRoute: () => rootRoute, path, component: () => <Component /> }),
  ),
  ...settings.map(([path, , Component]) =>
    createRoute({ getParentRoute: () => rootRoute, path, component: () => <SettingsPage><Component /></SettingsPage> }),
  ),
]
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
