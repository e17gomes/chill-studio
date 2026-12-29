import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import {ask} from '../../components/Confirmation'
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useBlocker } from '@tanstack/react-router'
import { toast } from 'sonner'
import { ArrowUpRight, Box, Cherry, Clapperboard, Layers, Plus, RefreshCw, Trash2 } from 'lucide-react'
import { api, client, error, names } from '../../lib/api'
import { Choice } from '../../components/Choice'
import { REDES, RedeIcone, TODAS } from '../agenda/redes'

type Data = {
  connected: boolean
  contas: { id: string; nome: string }[]
  map: Record<string, string>
  channels: { id: string; name: string; service: string; conta: string }[]
}
const icons = { chill: Clapperboard, animacoes: Box, novelas: Cherry }
export default function Accounts() {
  const { data: s, isError } = useQuery({
    queryKey: ['agenda'],
    queryFn: () => api<Data>('/api/agenda'),
  })
  // '' = fechado, 'nova' = outra conta, ou o id da conta que troca de chave.
  const [editing, edit] = useState(''),
    [key, setKey] = useState(''),
    [name, setName] = useState(''),
    [changes, set] = useState<Record<string, string>>({}),
    [busy, wait] = useState(false)
  const dirty = Object.keys(changes).length > 0
  useBlocker({
    shouldBlockFn: async () => busy || (dirty && !(await ask('Descartar as alterações não salvas?','Descartar alterações'))),
    enableBeforeUnload: dirty || busy,
  })
  if (!s) return <p>{isError ? 'Não foi possível consultar as contas.' : 'Carregando…'}</p>
  const linked = (net: string) => s.channels.some((c) => c.service === net)
  const nets = TODAS.filter((net) => net === 'tiktok' || net === 'youtube' || linked(net))
  const values = Object.fromEntries(Object.entries({ ...s.map, ...changes }).filter(([, v]) => v))
  const ids = Object.values(values),
    shared = new Set(ids).size < ids.length
  const many = s.contas.length > 1
  const owner = (id: string) => s.contas.find((a) => a.id === id)?.nome ?? ''
  function open(which: string) {
    edit(editing === which ? '' : which)
    setKey('')
    setName('')
  }
  async function remove(id: string) {
    const lost = Object.values(s!.map).filter((v) => s!.channels.some((c) => c.id === v && c.conta === id)).length
    if (
      !(await ask(
        `Remover a conta “${owner(id)}” deste Studio?` +
          (lost ? ` ${lost === 1 ? '1 destino fica' : lost + ' destinos ficam'} sem canal.` : '') +
          ' O que já está agendado no Buffer continua lá.',
        'Remover conta',
      ))
    )
      return
    wait(true)
    try {
      await api('/conta/' + id + '/remover', {})
      edit('')
      set({})
      await client.invalidateQueries({ queryKey: ['agenda'] })
      toast.success('Conta removida.')
    } catch (e) {
      error(e)
    } finally {
      wait(false)
    }
  }
  async function sync(replace: boolean) {
    if (replace && !key.trim()) return toast.error('Informe a chave pessoal.')
    const swap = replace && s!.contas.some((a) => a.id === editing)
    if (dirty && !(await ask('Descartar alterações e atualizar os canais?','Atualizar canais'))) return
    if (
      swap &&
      !(await ask(`Trocar a chave de “${owner(editing)}”? Os perfis ausentes na nova chave perderão o vínculo local.`,'Trocar chave'))
    )
      return
    wait(true)
    try {
      const { falhas } = await api<{ falhas: string[] }>('/conectar', replace ? { key: key.trim(), nome: name.trim(), conta: swap ? editing : '' } : { key: '' })
      setKey('')
      setName('')
      edit('')
      set({})
      await client.invalidateQueries({ queryKey: ['agenda'] })
      if (falhas.length) toast.error('Não foi possível atualizar: ' + falhas.join(', ') + '. Os canais anteriores foram mantidos.')
      else toast.success(replace && !swap ? 'Conta conectada.' : 'Canais atualizados.')
    } catch (e) {
      error(e)
    } finally {
      wait(false)
    }
  }
  async function save() {
    wait(true)
    try {
      await api('/mapa', values)
      await client.invalidateQueries({ queryKey: ['agenda'] })
      set({})
      toast.success('Contas salvas.')
    } catch (e) {
      error(e)
    } finally {
      wait(false)
    }
  }
  return (
    <div className="accounts space-y-6" inert={busy}>
      <div className="line flex-wrap">
        <div>
          <h1>Contas</h1>
          <p>O Studio publica pelo Buffer, um serviço que liga suas redes em um lugar só.</p>
        </div>
        {s.connected && (
        <Button variant="secondary" asChild>
          <a
          target="_blank"
          rel="noreferrer"
          href="https://account.buffer.com/channels"
        >
          Adicionar canal no Buffer <ArrowUpRight />
        </a>
        </Button>
        )}
      </div>
      <div className="panel">
        <div className="line flex-wrap">
          <div className="identity">
            <Layers />
            <div>
              <h2>
                Buffer <small className={s.connected ? undefined : 'text-warning!'}>{s.connected ? 'Conectado' : 'Não conectado'}</small>
              </h2>
              <p>
                {s.connected
                  ? (many ? s.contas.length + ' contas · ' : '') +
                    s.channels.length +
                    (s.channels.length === 1 ? ' canal disponível' : ' canais disponíveis')
                  : 'Leva uns minutos e só precisa ser feito uma vez.'}
              </p>
            </div>
          </div>
          {s.connected && (
            <div className="flex flex-wrap gap-2">
              <Button variant="ghost" onClick={() => open('nova')}>
                {editing === 'nova' ? 'Cancelar' : <><Plus /> Adicionar outra conta</>}
              </Button>
              <Button variant="secondary" onClick={() => sync(false)}>
                <RefreshCw />
                Atualizar canais
              </Button>
            </div>
          )}
        </div>
        {s.connected && (
          <ul className="mt-5 space-y-2" aria-label="Contas do Buffer">
            {s.contas.map((a) => {
              const n = s.channels.filter((c) => c.conta === a.id).length
              return (
                <li key={a.id} className="line flex-wrap">
                  <span className="min-w-0 break-words">
                    {a.nome} <small>{n === 1 ? '1 canal' : n + ' canais'}</small>
                  </span>
                  <span className="flex gap-1">
                    <Button variant="ghost" aria-label={'Trocar chave de ' + a.nome} onClick={() => open(a.id)}>
                      {editing === a.id ? 'Cancelar' : 'Trocar chave'}
                    </Button>
                    <Button variant="ghost" size="icon" aria-label={'Remover conta ' + a.nome} onClick={() => remove(a.id)}>
                      <Trash2 />
                    </Button>
                  </span>
                </li>
              )
            })}
          </ul>
        )}
        {(editing || !s.connected) && (
          <form
            className="mt-5 space-y-3"
            onSubmit={(e) => {
              e.preventDefault()
              sync(true)
            }}
          >
            {!s.connected && (
              <ol className="howto">
                <li>
                  Crie sua conta no Buffer e{' '}
                  <a href="https://account.buffer.com/channels" target="_blank" rel="noreferrer" className="text-primary hover:underline">
                    conecte suas redes ↗
                  </a>
                </li>
                <li>Gere uma chave de API no Buffer.</li>
                <li>Cole a chave aqui embaixo.</li>
              </ol>
            )}
            {editing && editing !== 'nova' && <h3>Nova chave de {owner(editing)}</h3>}
            {editing === 'nova' && (
              <label>
                Nome da conta
                <Input
                  value={name}
                  maxLength={40}
                  placeholder="Só para você reconhecer; vazio usa o nome do Buffer"
                  onChange={(e) => setName(e.target.value)}
                />
              </label>
            )}
            <label>
              Chave de API do Buffer
              <Input
                required
                id="key"
                type="password"
                autoComplete="off"
                value={key}
                onChange={(e) => setKey(e.target.value)}
              />
            </label>
            <p>
              A chave é protegida pelo Windows neste perfil.{' '}
              <a
                href="https://developers.buffer.com/guides/authentication.html"
                target="_blank"
                rel="noreferrer"
                className="text-primary hover:underline"
              >
                Como gerar minha chave ↗
              </a>
            </p>
            <Button>Buscar canais</Button>
          </form>
        )}
      </div>
      {s.connected && (
      <div className="panel !p-0 overflow-hidden">
        <div className="line p-5 flex-wrap">
          <div>
            <h2>Para onde vai cada tipo de vídeo</h2>
            <p>Depois de vincular uma conta no Buffer, clique em “Atualizar canais”.</p>
          </div>
          <small>
            {ids.length} {ids.length === 1 ? 'destino selecionado' : 'destinos selecionados'}
          </small>
        </div>
        {Object.entries(names).map(([n, name]) => {
          const Icon = icons[n as keyof typeof icons],
            count = Object.keys(values).filter((k) => k.startsWith(n + '-')).length
          return (
            <div key={n} className="matrix">
              <div className={'identity ' + n}>
                <Icon />
                <div>
                  <h3>{name}</h3>
                  <small>{count === 0 ? 'Sem destino' : count === 1 ? '1 rede selecionada' : count + ' redes selecionadas'}</small>
                </div>
              </div>
              <div className="matrixNets">
              {nets.map((net) => {
                const label = REDES[net].nome
                const id = n + '-' + net,
                  opts = s.channels.filter((c) => c.service === net)
                return (
                  <label key={net}>
                    <span className="flex items-center gap-2">
                      <RedeIcone rede={net} />
                      {label}
                    </span>
                    <Choice
                      label={`${label} · ${name}`}
                      name={id}
                      className={values[id] ? 'linked' : ''}
                      disabled={!opts.length}
                      value={values[id] || ''}
                      onValueChange={(v) => {
                        const c = { ...changes, [id]: v }
                        if (v === (s.map[id] || '')) delete c[id]
                        set(c)
                      }}
                      options={[
                        { value: '', label: opts.length ? 'Selecionar canal' : 'Sem canal disponível' },
                        ...opts.map((c) => ({
                          value: c.id,
                          label:
                            (net === 'tiktok' && !c.name.startsWith('@') ? '@' : '') +
                            c.name +
                            (opts.filter((x) => x.name === c.name).length > 1
                              ? ' · ' + c.id.slice(-5)
                              : '') +
                            (many ? ' · ' + owner(c.conta) : ''),
                        })),
                      ]}
                    />
                  </label>
                )
              })}
              </div>
            </div>
          )
        })}
        <div className="line flex-wrap p-5 bg-black/15">
          <p role="status">
            {shared
              ? 'Uma conta está selecionada em mais de um nicho.'
              : dirty
                ? 'Alterações ainda não salvas.'
                : 'Os vídeos já agendados mantêm o destino original.'}
          </p>
          <div className="flex gap-1">
            {dirty && <Button variant="ghost" onClick={() => set({})}>Desfazer</Button>}
            <Button disabled={!dirty} onClick={save}>
              Salvar contas por nicho
            </Button>
          </div>
        </div>
      </div>
      )}
      <details className="acceptedNets">
        <summary>Redes que o Studio publica</summary>
        <ul className="networks" aria-label="Redes aceitas">
          {TODAS.map((net) => (
            <li key={net} data-linked={linked(net)}>
              <RedeIcone rede={net} />
              {REDES[net].nome}
              <small>{linked(net) ? 'Conectada' : 'Sem canal'}</small>
            </li>
          ))}
        </ul>
      </details>
    </div>
  )
}
