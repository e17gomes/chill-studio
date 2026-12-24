import {ask} from '../../components/Confirmation'
import {api} from '../../lib/native'
import {Media} from '../../components/Media'
import { useCallback, useEffect, useImperativeHandle, useRef, useState, type Ref } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm, useWatch } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { CalendarClock, Clock, Music2, Play, RefreshCw, Save, Send, Trash2 } from 'lucide-react'
import { toast } from 'sonner'
import { Choice } from '../../components/Choice'
import './agenda.css'
import { SchedulePicker } from './SchedulePicker'

type Nicho = 'chill' | 'animacoes' | 'novelas'
type Rede = 'tiktok' | 'youtube'
type Situacao = 'draft' | 'sent' | 'error'

interface Item {
  id: string
  rede: Rede
  arquivo: string
  nicho: Nicho
  titulo: string
  texto: string
  quando: string
  ia: boolean
  infantil: boolean
  status?: string | null
  aprovado?: boolean | null
  destino?: string | null
  bufferId?: string | null
  tagsAuto?: boolean | null
  tagsGeridas?: string[] | null
}

interface Canal {
  id: string
  name: string
  service: string
}

interface DadosAgenda {
  items: Item[]
  channels: Canal[]
  map: Record<string, string | undefined>
  connected: boolean
}

interface CartaoHandle {
  pronto: () => boolean
  resumo: () => string
  definirHorario: (quando: string) => void
  salvar: (enviar: boolean, lote?: boolean) => Promise<boolean>
}

const CHAVE = ['agenda']
const NICHOS: Record<Nicho, string> = {
  chill: 'Chill Entretenimento',
  animacoes: 'Clube dos blocos',
  novelas: 'Novela de frutas',
}
const REDES: Record<Rede, string> = { tiktok: 'TikTok', youtube: 'YouTube Shorts' }
const TAGS_POR_NICHO: Record<Nicho, string[]> = {
  chill: ['#mentalidade', '#mindset', '#viral'],
  animacoes: ['#AnimacaoInfantil', '#DesenhoAnimado', '#HistoriasInfantis', '#MundoDosBlocos'],
  novelas: ['#NovelaDeFrutas', '#FrutasFalantes', '#NovelaIA', '#MiniNovela'],
}

const esquema = z.object({
  nicho: z.enum(['chill', 'animacoes', 'novelas']),
  titulo: z.string().refine((s) => s.trim().length > 0, 'Informe um título.'),
  texto: z.string().max(2000, 'Reduza a descrição e as hashtags a 2.000 caracteres.'),
  quando: z.string(),
  ia: z.boolean(),
  infantil: z.boolean(),
  tagsAuto: z.boolean(),
  tagsGeridas: z.array(z.string()),
})
type Campos = z.infer<typeof esquema>

const esquemaLote = z.object({
  inicio: z.string().refine((s) => Number.isFinite(Date.parse(s + 'Z')) && s > brasilia(2 / 60)),
  intervalo: z.number().int().min(1).max(168),
})
type CamposLote = z.infer<typeof esquemaLote>

async function buscarAgenda() {
  const s = await api<DadosAgenda>('/api/agenda')
  if (!Array.isArray(s.items)) throw new Error('Resposta inválida do servidor.')
  return s
}

const mensagem = (e: unknown) => (e instanceof Error ? e.message : 'Algo deu errado.')

/** Data e hora de Brasília (UTC−3) no formato de datetime-local. */
function brasilia(horas = 1) {
  return new Date(Date.now() + (horas - 3) * 3600000).toISOString().slice(0, 16)
}

function tagsChill(texto: string, rede: Rede) {
  const assunto = texto.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().replace(/[_-]+/g, ' ')
  const regras: [RegExp, string][] = [
    [
      /\btoguro\b/,
      /\bestoque\b/.test(assunto)
        ? 'toguro cimed sabor mansaomaromba realoficial'
        : /\b(empresario|cimed|sabor)\b/.test(assunto)
          ? 'toguro realoficial sabor cimed humor'
          : 'toguro humor realoficial',
    ],
    [/\bnobru\b/, 'nobru free_fire humor'],
    [/\bfree fire\b/, 'free_fire'],
    [/\bcimed\b/, 'cimed sabor'],
    [/\bmansao ?maromba\b/, 'mansaomaromba'],
    [/\braiam( ?santos)?\b/, 'raiamsantos'],
    [/\bred ?cast\b/, 'redcast'],
    [/\bmedicina\b/, 'medicina mentalidade mindset'],
    [/\b(pablo ?)?marcal\b/, 'pablomarçal negocios mentalidade financas'],
    [/\bprimo ?pobre\b/, 'primopobre financas inteligenciafinanceira negocios'],
    [/\bflavio ?augusto\b/, 'flavioaugusto mentalidade mindset rico'],
    [/\b(cursos?|conhecimento)\b/, 'cursosonline conhecimento'],
    [/\b(ia|ai|inteligencia artificial)\b/, 'ia ai conhecimento'],
    [/\brenda ?extra\b/, 'rendaextra dinheiro educacaofinanceira mentalidade'],
    [
      /\b(dinheiro|renda ?extra|financas|investir|salario|pobre|rico|financeir[oa])\b/,
      'dinheiro financas educacaofinanceira mentalidade',
    ],
    [/\b(negocios?|empreend\w*|empresari\w*|empresa)\b/, 'negocios mentalidade'],
    [/\b(humor|piada|engracad\w*|risadas?)\b/, 'humor'],
    [/\breal ?oficial\b/, 'realoficial'],
  ]
  const achadas = regras.filter(([re]) => re.test(assunto)).flatMap(([, tags]) => tags.split(' '))
  const tags = achadas.length
    ? [...new Set([...achadas.map((t) => '#' + t), '#viral'])]
    : TAGS_POR_NICHO.chill
  return rede === 'youtube' ? [...tags.slice(0, 4), '#Shorts'] : tags.slice(0, 5)
}

/** Troca só as hashtags geridas pelo app; as digitadas pelo usuário ficam intactas. */
function aplicarTags(c: Campos, rede: Rede): Pick<Campos, 'texto' | 'tagsGeridas'> {
  const antigas = new Set(c.tagsGeridas)
  const corpo = c.texto
    .replace(/(^|\s)(#[\p{L}\p{N}_]+)/gu, (tudo: string, _espaco: string, tag: string) =>
      antigas.delete(tag) ? '' : tudo,
    )
    .trimEnd()
  const usadas = new Set((corpo.match(/#[\p{L}\p{N}_]+/gu) ?? []).map((t) => t.toLowerCase()))
  const padrao =
    c.nicho === 'chill'
      ? tagsChill(`${c.titulo} ${corpo}`, rede)
      : [...TAGS_POR_NICHO[c.nicho], rede === 'youtube' ? '#Shorts' : '#ParaVoce']
  const tagsGeridas = c.tagsAuto ? padrao.filter((t) => !usadas.has(t.toLowerCase())) : []
  return { texto: [corpo, tagsGeridas.join(' ')].filter(Boolean).join('\n\n'), tagsGeridas }
}

const estaBloqueado = (i: Item) =>
  ['Agendado', 'Enviando', 'Conferir'].includes(i.status ?? '') || !!i.aprovado

const situacao = (i: Item): Situacao =>
  i.status === 'Agendado' ? 'sent' : estaBloqueado(i) || i.status === 'Falha' ? 'error' : 'draft'

function valoresIniciais(item: Item): Campos {
  const bloqueado = estaBloqueado(item)
  const tagsAuto = item.tagsAuto ?? !/#\p{L}/u.test(item.texto)
  const tagsGeridas = item.tagsGeridas ?? []
  const campos: Campos = {
    nicho: item.nicho,
    titulo: item.titulo,
    texto: item.texto,
    quando: item.quando.slice(0, 16) || (bloqueado ? '' : brasilia()),
    ia: !!item.ia,
    infantil: !!item.infantil || item.nicho === 'animacoes',
    tagsAuto,
    tagsGeridas,
  }
  const recalcular =
    !bloqueado &&
    tagsAuto &&
    (item.tagsAuto == null || (item.nicho === 'chill' && tagsGeridas.includes('#CortesBrasil')))
  return recalcular ? { ...campos, ...aplicarTags(campos, item.rede) } : campos
}

interface CartaoProps {
  ref: Ref<CartaoHandle>
  item: Item
  agenda: DadosAgenda
  oculto: boolean
  marcado: boolean
  onMarcar: (marcado: boolean) => void
  onConexao: (id: string, conectado: boolean) => void
}

function Cartao({ ref, item, agenda, oculto, marcado, onMarcar, onConexao }: CartaoProps) {
  const cliente = useQueryClient()
  const bloqueado = estaBloqueado(item)
  const [iniciais] = useState(() => valoresIniciais(item))
  const {
    control,
    register,
    getValues,
    setValue,
    handleSubmit,
    reset,
    formState: { errors, isDirty },
  } = useForm<Campos>({ resolver: zodResolver(esquema), defaultValues: iniciais })
  const nicho = useWatch({ control, name: 'nicho' })
  const quando = useWatch({ control, name: 'quando' })
  const infantil = useWatch({ control, name: 'infantil' })
  const textoNoFoco = useRef('')

  // Dados novos do servidor não apagam edições ainda não salvas.
  const ultimoItem = useRef(item)
  useEffect(() => {
    if (ultimoItem.current === item) return
    ultimoItem.current = item
    if (!isDirty || bloqueado) reset(valoresIniciais(item))
  }, [item, isDirty, bloqueado, reset])

  const canal = agenda.channels.find(
    (c) => c.id === agenda.map[`${nicho}-${item.rede}`] && c.service === item.rede,
  )
  const conectado = !!canal && agenda.connected
  useEffect(() => onConexao(item.id, conectado), [onConexao, item.id, conectado])

  const gravacao = useMutation({
    mutationFn: (corpo: Campos & { enviar: boolean; canal: string | undefined }) =>
      api('/post/' + encodeURIComponent(item.id), corpo),
  })
  const exclusao = useMutation({
    mutationFn: () => api('/excluir/rascunho/' + encodeURIComponent(item.id), {}),
    onSuccess: () => {
      toast.success('Rascunho movido para a lixeira.')
      return Promise.all([
        cliente.invalidateQueries({ queryKey: CHAVE }),
        cliente.invalidateQueries({ queryKey: ['lixeira'] }),
      ])
    },
    onError: (e) => toast.error(mensagem(e)),
  })
  const pendente = gravacao.isPending || exclusao.isPending

  function atualizarTags() {
    const r = aplicarTags(getValues(), item.rede)
    setValue('texto', r.texto, { shouldDirty: true })
    setValue('tagsGeridas', r.tagsGeridas, { shouldDirty: true })
  }

  function aoSairDoTexto() {
    const c = getValues()
    if (c.texto === textoNoFoco.current || !c.tagsAuto || c.nicho !== 'chill') return
    const presentes = c.texto.split(/\s+/)
    if (c.tagsGeridas.some((t) => !presentes.includes(t))) {
      // O usuário mexeu nas tags automáticas: a edição dele passa a valer.
      setValue('tagsAuto', false, { shouldDirty: true })
      setValue('tagsGeridas', [], { shouldDirty: true })
    } else atualizarTags()
  }

  async function persistir(campos: Campos, enviar: boolean, lote: boolean) {
    if (enviar && (!campos.quando || !canal)) {
      toast.error('Confira o horário e o canal.')
      return false
    }
    if (
      enviar &&
      !lote &&
      !(await ask(`Agendar “${campos.titulo}” em ${REDES[item.rede]} · ${canal?.name} para ${campos.quando.replace('T', ' ')} (Brasília)? O vídeo será enviado agora ao Buffer.`,'Agendar vídeo'))
    )
      return false
    const presentes = campos.texto.split(/\s+/)
    const salvos = { ...campos, tagsGeridas: campos.tagsGeridas.filter((t) => presentes.includes(t)) }
    try {
      await gravacao.mutateAsync({ ...salvos, enviar, canal: canal?.id })
      // Atualiza o cache já: um envio aceito precisa travar o cartão mesmo se a releitura falhar.
      await cliente.cancelQueries({ queryKey: CHAVE })
      reset(salvos)
      cliente.setQueryData<DadosAgenda>(
        CHAVE,
        (atual) =>
          atual && {
            ...atual,
            items: atual.items.map((x) =>
              x.id === item.id
                ? {
                    ...x,
                    ...salvos,
                    status: enviar ? 'Agendado' : 'Rascunho',
                    destino: enviar ? canal?.name : x.destino,
                  }
                : x,
            ),
          },
      )
      if (!lote) toast.success(enviar ? 'Agendamento aceito pelo Buffer.' : 'Rascunho salvo neste PC.')
      return true
    } catch (e) {
      toast.error(mensagem(e))
      return false
    } finally {
      if (!lote) void cliente.invalidateQueries({ queryKey: CHAVE })
    }
  }

  async function salvar(enviar: boolean, lote = false) {
    let ok = false
    await handleSubmit(
      async (campos) => {
        ok = await persistir(campos, enviar, lote)
      },
      (e) => {
        toast.error(e.titulo?.message ?? e.texto?.message ?? 'Confira os dados e tente novamente.')
      },
    )()
    return ok
  }

  useImperativeHandle(ref, () => ({
    pronto: () => {
      const c = getValues()
      return conectado && !!c.titulo.trim() && Date.parse(c.quando + '-03:00') > Date.now() + 120000
    },
    resumo: () => {
      const c = getValues()
      return `${c.titulo} · ${REDES[item.rede]} · ${canal?.name} · ${c.quando.replace('T', ' ')}`
    },
    definirHorario: (valor) => setValue('quando', valor, { shouldDirty: true }),
    salvar,
  }))

  async function excluir() {
    if (
      (await ask(`Excluir o rascunho “${getValues('titulo') || 'Sem título'}” de ${REDES[item.rede]}? Ele será movido para a lixeira.`,'Mover para a lixeira'))
    )
      exclusao.mutate()
  }

  const estado = situacao(item)
  const destino = item.destino || canal?.name || 'Sem canal conectado'
  const dica = bloqueado
    ? item.status === 'Agendado'
      ? 'Alterações posteriores são feitas no Buffer.'
      : 'Confira a publicação no Buffer.'
    : conectado
      ? 'O envio requer confirmação.'
      : 'Para agendar, conecte esta rede na aba Contas.'

  return (
    <article className={`cartao ${item.rede} ${estado}${marcado ? ' marcado' : ''}`} hidden={oculto}>
      <header className="topo">
        <span className="rede">
          <i aria-hidden="true">{item.rede === 'tiktok' ? <Music2 size={15} /> : <Play size={14} />}</i>
          {REDES[item.rede]}
        </span>
        <span className="status">{item.status || 'Rascunho'}</span>
        <span className="destino">
          {destino}
          {bloqueado && ` · ${item.bufferId || 'Confira o status no Buffer.'}`}
        </span>
        {!bloqueado && (
          <div className="topo-acoes">
            <label className="marcar">
              <input
                type="checkbox"
                checked={marcado}
                disabled={pendente}
                onChange={(e) => onMarcar(e.target.checked)}
              />
              Incluir no lote
            </label>
            <button
              type="button"
              className="lixeira"
              title="Excluir rascunho"
              aria-label={`Excluir rascunho ${item.titulo}`}
              disabled={pendente}
              onClick={excluir}
            >
              <Trash2 size={17} aria-hidden="true" />
            </button>
          </div>
        )}
      </header>

      <Media
        controls
        playsInline
        preload="metadata"
        src={`/previa/${encodeURIComponent(item.id)}#t=0.2`}
        aria-label={`Prévia de ${item.titulo}`}
      />

      <fieldset disabled={bloqueado || pendente} aria-label="Dados da publicação">
        <div className="edicao">
          <label>
            {item.rede === 'tiktok' ? 'Título · primeira linha da legenda' : 'Título'}
            <input
              type="text"
              maxLength={100}
              aria-invalid={!!errors.titulo}
              {...register('titulo', {
                onChange: () => {
                  const c = getValues()
                  if (c.tagsAuto && c.nicho === 'chill') atualizarTags()
                },
              })}
            />
            {errors.titulo && <span className="erro">{errors.titulo.message}</span>}
          </label>
          <label>
            Descrição e hashtags
            <textarea
              rows={6}
              maxLength={2000}
              aria-invalid={!!errors.texto}
              onFocus={(e) => {
                textoNoFoco.current = e.target.value
              }}
              {...register('texto', { onBlur: aoSairDoTexto })}
            />
            {errors.texto && <span className="erro">{errors.texto.message}</span>}
          </label>
          {!bloqueado && (
            <label className="opcao">
              <input type="checkbox" {...register('tagsAuto', { onChange: atualizarTags })} />
              Hashtags automáticas por nicho
            </label>
          )}
        </div>

        <div className="programacao">
          <SchedulePicker
            label="Data e hora"
            value={quando}
            disabled={bloqueado || pendente}
            network={item.rede}
            change={(s) => setValue('quando', s, { shouldDirty: true, shouldValidate: true })}
          />
          <label>
            Nicho
            <Choice
              label="Nicho"
              name="nicho"
              value={nicho}
              disabled={bloqueado || pendente}
              onValueChange={(v) => {
                setValue('nicho', v as Nicho, { shouldDirty: true })
                if (v === 'animacoes') setValue('infantil', true, { shouldDirty: true })
                atualizarTags()
              }}
              options={Object.entries(NICHOS).map(([value, label]) => ({ value, label }))}
            />
          </label>
          <div className="opcoes">
            <label className="opcao">
              <input type="checkbox" {...register('ia')} />
              Gerado com IA
            </label>
            <label className="opcao" hidden={item.rede !== 'youtube'}>
              <input
                type="checkbox"
                checked={infantil}
                disabled={nicho === 'animacoes'}
                onChange={(e) => setValue('infantil', e.target.checked, { shouldDirty: true })}
              />
              Para crianças
            </label>
          </div>
          {!bloqueado && (
            <div className="acoes">
              <button type="button" className="secondary" onClick={() => void salvar(false)}>
                <Save size={16} aria-hidden="true" />
                Salvar rascunho
              </button>
              <button
                type="button"
                className="primary"
                disabled={!conectado}
                onClick={() => void salvar(true)}
              >
                <Send size={16} aria-hidden="true" />
                {gravacao.isPending && gravacao.variables.enviar ? 'Enviando…' : 'Agendar no Buffer'}
              </button>
            </div>
          )}
          <p className="dica">{dica}</p>
        </div>
      </fieldset>
    </article>
  )
}

export default function Agenda() {
  const cliente = useQueryClient()
  const { data, error, isFetching, refetch } = useQuery({ queryKey: CHAVE, queryFn: buscarAgenda })
  const [rede, setRede] = useState('')
  const [progresso, setProgresso] = useState('')
  const [marcados, setMarcados] = useState<ReadonlySet<string>>(new Set())
  const [conexoes, setConexoes] = useState<Record<string, boolean>>({})
  const [ocupado, setOcupado] = useState(false)
  const cartoes = useRef(new Map<string, CartaoHandle>())
  const [loteInicial] = useState<CamposLote>(() => ({ inicio: brasilia(), intervalo: 4 }))
  const lote = useForm<CamposLote>({ resolver: zodResolver(esquemaLote), defaultValues: loteInicial })

  const informarConexao = useCallback((id: string, conectado: boolean) => {
    setConexoes((p) => (p[id] === conectado ? p : { ...p, [id]: conectado }))
  }, [])

  const itens = [...(data?.items ?? [])].sort((a, b) => (a.quando || '9').localeCompare(b.quando || '9'))
  const passa = (i: Item, r: string, p: string) => (!r || r === i.rede) && (!p || p === situacao(i))
  const visiveis = itens.filter((i) => passa(i, rede, progresso))
  const disponiveis = visiveis.filter((i) => !estaBloqueado(i))
  const selecionados = disponiveis.filter((i) => marcados.has(i.id))
  const todos = disponiveis.length > 0 && selecionados.length === disponiveis.length

  function filtrar(r: string, p: string) {
    setRede(r)
    setProgresso(p)
    // O que sai da tela sai também do lote.
    setMarcados(new Set(selecionados.filter((i) => passa(i, r, p)).map((i) => i.id)))
  }

  function marcar(id: string, marcado: boolean) {
    setMarcados((atual) => {
      const novo = new Set(atual)
      if (marcado) novo.add(id)
      else novo.delete(id)
      return novo
    })
  }

  /** Salva um a um, para na primeira falha e devolve quantos foram aceitos. */
  async function processar(enviar: boolean, preparar?: (item: Item, cartao: CartaoHandle) => void) {
    let feitos = 0
    setOcupado(true)
    try {
      for (const item of selecionados) {
        const cartao = cartoes.current.get(item.id)
        if (!cartao) break
        preparar?.(item, cartao)
        if (!(await cartao.salvar(enviar, true))) break
        feitos++
      }
    } finally {
      setOcupado(false)
      void cliente.invalidateQueries({ queryKey: CHAVE })
    }
    return feitos
  }

  async function distribuir({ inicio, intervalo }: CamposLote) {
    if (!selecionados.length) return
    const primeiro = Date.parse(inicio + 'Z')
    const vagas = new Map<string, number>()
    const total = selecionados.length
    const feitos = await processar(false, (item, cartao) => {
      const vaga = vagas.get(item.arquivo) ?? vagas.size
      vagas.set(item.arquivo, vaga)
      cartao.definirHorario(new Date(primeiro + vaga * intervalo * 3600000).toISOString().slice(0, 16))
    })
    if (feitos === total) toast.success('Horários salvos. Revise antes de agendar.')
    else toast.warning(`${feitos} de ${total} horários salvos. Confira os itens restantes.`)
  }

  async function agendarSelecionados() {
    const alvos = selecionados.map((i) => cartoes.current.get(i.id))
    if (!alvos.length || alvos.some((c) => !c?.pronto())) {
      toast.error('Confira as contas, títulos e horários futuros de todos os selecionados.')
      return
    }
    const lista = alvos.map((c) => c?.resumo()).join('\n')
    if (!(await ask('Enviar agora ao Buffer para publicação automática?\n\n' + lista,'Agendar em lote'))) return
    const feitos = await processar(true)
    if (feitos === alvos.length) toast.success(`${feitos} de ${alvos.length} agendamentos aceitos.`)
    else toast.warning(`${feitos} de ${alvos.length} agendamentos aceitos. Confira os itens restantes.`)
  }

  return (
    <section className="agenda" inert={ocupado} aria-busy={ocupado || isFetching}>
      <header className="cabecalho">
        <h1>Agenda</h1>
        <small>
          <Clock size={15} aria-hidden="true" />
          Horário de Brasília · UTC−3
        </small>
      </header>

      {!data ? (
        <div className="vazio" role="status">
          {error ? (
            <>
              <strong>Não foi possível carregar a agenda</strong>
              <p>{mensagem(error)}</p>
              <button
                type="button"
                className="secondary"
                disabled={isFetching}
                onClick={() => void refetch()}
              >
                <RefreshCw size={16} aria-hidden="true" />
                Tentar novamente
              </button>
            </>
          ) : (
            'Carregando agenda…'
          )}
        </div>
      ) : !itens.length ? (
        <div className="vazio">
          <strong>Agenda vazia</strong>
          <p>Na biblioteca, use “Salvar na fila” para preparar um vídeo.</p>
        </div>
      ) : (
        <>
          <form
            className="lote"
            noValidate
            onSubmit={(e) =>
              void lote.handleSubmit(distribuir, () => {
                toast.error('Escolha um início futuro e um intervalo entre 1 e 168 horas.')
              })(e)
            }
          >
            <div className="linha">
              <h2>Programar em lote</h2>
              <p className="resumo" aria-live="polite">
                {ocupado
                  ? 'Processando…'
                  : `${selecionados.length} de ${disponiveis.length} selecionados`}
              </p>
            </div>
            <SchedulePicker
              label="Primeiro horário"
              value={lote.watch('inicio')}
              change={(s) => lote.setValue('inicio', s, { shouldDirty: true, shouldValidate: true })}
            />
            <label>
              Intervalo (horas)
              <input
                type="number"
                min={1}
                max={168}
                {...lote.register('intervalo', { valueAsNumber: true })}
              />
            </label>
            <button type="submit" className="secondary" disabled={!selecionados.length}>
              <CalendarClock size={16} aria-hidden="true" />
              Distribuir horários
            </button>
            <button
              type="button"
              className="primary"
              disabled={!selecionados.length || selecionados.some((i) => !conexoes[i.id])}
              onClick={() => void agendarSelecionados()}
            >
              <Send size={16} aria-hidden="true" />
              Agendar selecionados
            </button>
            <footer>
              <span>
                O mesmo vídeo nas duas redes recebe o mesmo horário. Distribuir horários só salva os
                rascunhos.
              </span>
            </footer>
          </form>

          <div className="filtros">
            <label className="opcao">
              <input
                type="checkbox"
                checked={todos}
                disabled={!disponiveis.length}
                ref={(el) => {
                  if (el) el.indeterminate = selecionados.length > 0 && !todos
                }}
                onChange={(e) =>
                  setMarcados(new Set(e.target.checked ? disponiveis.map((i) => i.id) : []))
                }
              />
              Selecionar visíveis
            </label>
            <Choice
              label="Filtrar rede"
              value={rede}
              onValueChange={(v) => filtrar(v, progresso)}
              options={[
                { value: '', label: 'Todas as redes' },
                { value: 'tiktok', label: 'TikTok' },
                { value: 'youtube', label: 'YouTube Shorts' },
              ]}
            />
            <Choice
              label="Filtrar status"
              value={progresso}
              onValueChange={(v) => filtrar(rede, v)}
              options={[
                { value: '', label: 'Todos os status' },
                { value: 'draft', label: 'Rascunhos' },
                { value: 'sent', label: 'Agendados' },
                { value: 'error', label: 'Atenção' },
              ]}
            />
          </div>

          <div className="lista">
            {/* Itens filtrados continuam montados para não perder edições. */}
            {itens.map((item) => (
              <Cartao
                key={item.id}
                ref={(c) => {
                  if (c) cartoes.current.set(item.id, c)
                  return () => {
                    cartoes.current.delete(item.id)
                  }
                }}
                item={item}
                agenda={data}
                oculto={!visiveis.includes(item)}
                marcado={selecionados.includes(item)}
                onMarcar={(m) => marcar(item.id, m)}
                onConexao={informarConexao}
              />
            ))}
            {!visiveis.length && <div className="vazio">Nenhuma publicação com esses filtros.</div>}
          </div>
        </>
      )}
    </section>
  )
}
