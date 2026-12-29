import { useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Download } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Choice } from '../../components/Choice'
import { api, native } from '../../lib/native'
import { REDES, type Rede } from './redes'

type Janela = '24h' | '7d'
type Campo = 'views' | 'duracao' | 'retencao' | 'conversoes'
export type Numeros = Record<Campo, number | null> & { fonte: string; em: string }
export interface Acompanhado {
  id: string
  rede: Rede
  titulo: string
  quando: string
  status?: string | null
  formato?: string | null
  bufferId?: string | null
  youtubeId?: string | null
  confirmado?: string | null
  pai?: string | null
  paiId?: string | null
  vinculo?: string | null
  metricas?: Partial<Record<Janela, Numeros>> | null
}

const JANELAS: Record<Janela, string> = { '24h': '24 horas', '7d': '7 dias' }
const CAMPOS: Record<Campo, string> = { views: 'Visualizações', duracao: 'Duração média (s)', retencao: 'Retenção (%)', conversoes: 'Conversões' }
const falha = (e: unknown) => void toast.error(e instanceof Error ? e.message : 'Algo deu errado.')
const saiu = (i: Acompanhado) => i.status === 'Agendado' || i.status === 'Publicado'

function useEnvio() {
  const cliente = useQueryClient()
  const [ocupado, setOcupado] = useState(false)
  async function enviar(rota: string, corpo: object, aviso: string) {
    setOcupado(true)
    try {
      await api(rota, corpo)
      await cliente.invalidateQueries({ queryKey: ['agenda'] })
      toast.success(aviso)
    } catch (e) {
      falha(e)
    } finally {
      setOcupado(false)
    }
  }
  return { ocupado, enviar }
}

/** O Buffer não publica vídeo longo no YouTube: o Studio entrega o pacote e guarda o link depois. */
export function EnvioManual({ item, quando }: { item: Acompanhado; quando: string }) {
  const { ocupado, enviar } = useEnvio()
  const [url, setUrl] = useState('')
  const [baixando, setBaixando] = useState(false)
  async function baixar() {
    setBaixando(true)
    try {
      toast.success((await native<string>({ route: '/midia/pacote/' + encodeURIComponent(item.id), download: true })) + ' salvo em Downloads')
    } catch (e) {
      falha(e)
    } finally {
      setBaixando(false)
    }
  }
  return (
    <section className="grid gap-3" aria-label="Envio manual ao YouTube">
      <p>O Buffer só publica Shorts no YouTube. Para este vídeo, baixe o pacote, envie pelo YouTube Studio e registre o link aqui.</p>
      <Button type="button" variant="secondary" disabled={baixando} onClick={() => void baixar()}><Download size={16} aria-hidden="true" /> {baixando ? 'Montando pacote…' : 'Baixar pacote'}</Button>
      <small>Leva o texto e o horário do último rascunho salvo, e a miniatura exportada em Editar capa.</small>
      <a className="text-primary hover:underline" href="https://studio.youtube.com" target="_blank" rel="noreferrer">Abrir YouTube Studio ↗</a>
      <label>Link do vídeo no YouTube <Input value={url} placeholder="https://youtu.be/…" onChange={(e) => setUrl(e.target.value)} /></label>
      <small>Será registrado para {quando.replace('T', ' às ') || 'a data escolhida acima'}, horário de Brasília (UTC−3).</small>
      <Button type="button" disabled={ocupado || !url.trim() || !quando} onClick={() => void enviar('/api/agenda/publicado', { id: item.id, url, quando }, 'Publicação registrada.')}>Registrar publicação</Button>
    </section>
  )
}

/** A API do YouTube não tem campo de vídeo relacionado; o vínculo fica pendente até a pessoa confirmar. */
export function Vinculo({ item }: { item: Acompanhado }) {
  const { ocupado, enviar } = useEnvio()
  const [url, setUrl] = useState('')
  const feito = item.vinculo === 'Confirmado'
  return (
    <details open={!feito && saiu(item)}>
      <summary>Vídeo completo · {feito ? 'vínculo confirmado' : 'vínculo pendente'}</summary>
      <div className="grid gap-3">
        {item.paiId ? (
          <a className="text-primary hover:underline" href={'https://youtu.be/' + item.paiId} target="_blank" rel="noreferrer">youtu.be/{item.paiId} ↗</a>
        ) : (
          <>
            <label>Link do vídeo completo <Input value={url} placeholder="https://youtu.be/…" onChange={(e) => setUrl(e.target.value)} /></label>
            <Button type="button" variant="secondary" disabled={ocupado || !url.trim()} onClick={() => void enviar('/api/agenda/vinculo', { id: item.id, url, confirmado: false }, 'Vídeo completo guardado.')}>Guardar link</Button>
          </>
        )}
        {!feito && (
          <ol className="pl-5 text-sm">
            <li>Quando o Short estiver no ar, abra-o em <a className="text-primary hover:underline" href="https://studio.youtube.com" target="_blank" rel="noreferrer">YouTube Studio ↗</a>, em Conteúdo.</li>
            <li>Em Vídeo relacionado, escolha o vídeo completo e salve.</li>
            <li>Volte aqui e confirme. O canal precisa dos recursos avançados do YouTube.</li>
          </ol>
        )}
        <Button type="button" variant="secondary" disabled={ocupado || !item.paiId} onClick={() => void enviar('/api/agenda/vinculo', { id: item.id, confirmado: !feito }, feito ? 'Vínculo voltou a pendente.' : 'Vínculo confirmado.')}>
          {feito ? 'Marcar como pendente' : 'Já associei no Studio'}
        </Button>
      </div>
    </details>
  )
}

export function Desempenho({ item }: { item: Acompanhado }) {
  const [janela, setJanela] = useState<Janela>('24h')
  if (!saiu(item)) return null
  return (
    <details>
      <summary>Desempenho</summary>
      <div className="grid gap-3">
        <Choice label="Janela" value={janela} onValueChange={(v) => setJanela(v as Janela)} options={Object.entries(JANELAS).map(([value, label]) => ({ value, label: label + ' depois de publicar' }))} />
        <Formulario key={janela + (item.metricas?.[janela]?.em ?? '')} item={item} janela={janela} />
      </div>
    </details>
  )
}

function Formulario({ item, janela }: { item: Acompanhado; janela: Janela }) {
  const { ocupado, enviar } = useEnvio()
  const atual = item.metricas?.[janela]
  const [valores, setValores] = useState(() => Object.fromEntries((Object.keys(CAMPOS) as Campo[]).map((k) => [k, atual?.[k]?.toString() ?? ''])) as Record<Campo, string>)
  const corpo = Object.fromEntries(Object.entries(valores).map(([k, v]) => [k, v.trim() === '' ? null : Number(v)]))
  return (
    <form className="grid gap-3" onSubmit={(e) => { e.preventDefault(); void enviar('/api/agenda/metricas', { id: item.id, janela, valores: corpo }, 'Desempenho salvo.') }}>
      <div className="grid grid-cols-2 gap-3">
      {(Object.keys(CAMPOS) as Campo[]).map((k) => (
        <label key={k}>{CAMPOS[k]} <Input type="number" min={0} step="any" value={valores[k]} placeholder="Sem dado" onChange={(e) => setValores({ ...valores, [k]: e.target.value })} /></label>
      ))}
      </div>
      <small>Deixe vazio o que a rede não informa. Zero significa que ela informou zero. Conversões são os inscritos ou seguidores ganhos.</small>
      {atual && <small>Fonte: {atual.fonte} · {new Date(atual.em).toLocaleString('pt-BR')}</small>}
      <div className="acoes">
        {item.bufferId && <Button type="button" variant="secondary" disabled={ocupado} onClick={() => void enviar('/api/agenda/metricas/buscar', { id: item.id, janela }, 'Números trazidos do Buffer.')}>Buscar no Buffer</Button>}
        <Button type="submit" disabled={ocupado}>Salvar números</Button>
      </div>
    </form>
  )
}

const valor = (n: number | null | undefined) => (n === null || n === undefined ? <span title="A rede não informou">sem dado</span> : n.toLocaleString('pt-BR', { maximumFractionDigits: 1 }))

/** Documentário e cortes do mesmo projeto, lado a lado por rede. */
export function Comparacao({ itens }: { itens: Acompanhado[] }) {
  const [janela, setJanela] = useState<Janela>('24h')
  const projetos = new Map<string, Acompanhado[]>()
  for (const i of itens) if (saiu(i) && /^[0-9a-f]{32}-/.test(i.id)) projetos.set(i.id.slice(0, 32), [...(projetos.get(i.id.slice(0, 32)) ?? []), i])
  // Só há o que comparar quando existe um vídeo completo ou um corte dele.
  const grupos = [...projetos.values()].filter((g) => g.some((i) => i.formato === 'longo' || i.pai))
  if (!grupos.length) return null
  return (
    <details className="mt-6">
      <summary>Comparar documentários e cortes</summary>
      <div className="grid gap-3">
        <Choice label="Janela da comparação" value={janela} onValueChange={(v) => setJanela(v as Janela)} options={Object.entries(JANELAS).map(([value, label]) => ({ value, label: label + ' depois de publicar' }))} />
        {grupos.map((g) => (
          <div key={g[0].id} className="overflow-x-auto">
            <table className="w-full text-sm">
              <caption className="text-left font-semibold p-1">{g.find((i) => i.formato === 'longo')?.titulo ?? 'Cortes de um documentário'}</caption>
              <thead><tr>{['Publicação', 'Rede', ...Object.values(CAMPOS)].map((x) => <th key={x} scope="col" className="text-left p-1">{x}</th>)}</tr></thead>
              <tbody>
                {[...g].sort((a, b) => Number(b.formato === 'longo') - Number(a.formato === 'longo') || a.rede.localeCompare(b.rede)).map((i) => (
                  <tr key={i.id}>
                    <td className="p-1">{i.formato === 'longo' ? 'Vídeo completo' : i.titulo}</td>
                    <td className="p-1">{REDES[i.rede].curto}</td>
                    {(Object.keys(CAMPOS) as Campo[]).map((k) => <td key={k} className="p-1">{valor(i.metricas?.[janela]?.[k])}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
      </div>
    </details>
  )
}
