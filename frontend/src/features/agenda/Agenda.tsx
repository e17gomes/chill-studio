import { Badge } from '../../components/ui/badge'
import { Checkbox } from '../../components/ui/checkbox'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Textarea } from '../../components/ui/textarea'
import {ask} from '../../components/Confirmation'
import {api} from '../../lib/native'
import { discardMany } from '../../lib/api'
import { Link, useLocation } from '@tanstack/react-router'
import {Media} from '../../components/Media'
import { useCallback, useEffect, useImperativeHandle, useRef, useState, type Ref } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm, useWatch } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { CalendarClock, ChevronDown, Clock, RefreshCw, Save, Send, Trash2 } from 'lucide-react'
import { toast } from 'sonner'
import { Choice } from '../../components/Choice'
import { SelectAll } from '../../components/SelectAll'
import { Tabs, TabsList, TabsTrigger } from '../../components/ui/tabs'
import './agenda.css'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '../../components/ui/alert-dialog'
import { SchedulePicker } from './SchedulePicker'
import { Comparacao, Desempenho, EnvioManual, Vinculo, type Acompanhado } from './Acompanhar'
import { legenda, marcaIA, REDES, RedeIcone, temTitulo, TODAS, type Rede } from './redes'

type Nicho = 'chill' | 'animacoes' | 'novelas'
type Situacao = 'draft' | 'sent' | 'error'

interface Item extends Acompanhado {
  arquivo: string
  nicho: Nicho
  texto: string
  ia: boolean
  infantil: boolean
  aprovado?: boolean | null
  destino?: string | null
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

const COPIAVEIS = {
  titulo: 'Título',
  descricao: 'Descrição',
  hashtags: 'Hashtags',
  ia: 'Marcação de IA',
  infantil: 'Público infantil',
}
type Copiavel = keyof typeof COPIAVEIS

interface Alvo {
  id: string
  canal: string
  destino: string
  titulo: string
  quando: string
}

/** Separa o bloco de hashtags do fim; as que estão no meio da frase continuam na descrição. */
function separarTags(texto: string) {
  const bloco = texto.match(/(?:(?:^|\s+)#[\p{L}\p{N}_]+)+\s*$/u)
  return bloco
    ? { corpo: texto.slice(0, bloco.index).trimEnd(), tags: bloco[0].trim() }
    : { corpo: texto.trimEnd(), tags: '' }
}

interface CartaoHandle {
  pronto: () => boolean
  alvo: () => Alvo
  dados: () => Campos
  receber: (origem: Campos, campos: ReadonlySet<Copiavel>) => void
  definirHorario: (quando: string) => void
  salvar: (enviar: boolean, lote?: boolean) => Promise<boolean>
}

const CHAVE = ['agenda']
const NICHOS: Record<Nicho, string> = {
  chill: 'Chill Entretenimento',
  animacoes: 'Clube dos blocos',
  novelas: 'Novela de frutas',
}
const TAGS_POR_NICHO: Record<Nicho, string[]> = {
  chill: ['#mentalidade', '#mindset', '#viral'],
  animacoes: ['#AnimacaoInfantil', '#DesenhoAnimado', '#HistoriasInfantis', '#MundoDosBlocos'],
  novelas: ['#NovelaDeFrutas', '#FrutasFalantes', '#NovelaIA', '#MiniNovela'],
}

const esquema = z.object({
  nicho: z.enum(['chill', 'animacoes', 'novelas']),
  titulo: z.string().refine((s) => s.trim().length > 0, 'Informe um título.'),
  texto: z.string().max(5000, 'Reduza a descrição e as hashtags a 5.000 caracteres.'),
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

function tagsChill(texto: string, rede: Rede, longo: boolean) {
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
  if (rede === 'youtube' && !longo) return [...tags.slice(0, 4), '#Shorts']
  return tags.slice(0, REDES[rede].limite <= 500 ? 2 : 5)
}

/** Troca só as hashtags geridas pelo app; as digitadas pelo usuário ficam intactas. */
function aplicarTags(c: Campos, rede: Rede, longo: boolean): Pick<Campos, 'texto' | 'tagsGeridas'> {
  const antigas = new Set(c.tagsGeridas)
  const corpo = c.texto
    .replace(/(^|\s)(#[\p{L}\p{N}_]+)/gu, (tudo: string, _espaco: string, tag: string) =>
      antigas.delete(tag) ? '' : tudo,
    )
    .trimEnd()
  const usadas = new Set((corpo.match(/#[\p{L}\p{N}_]+/gu) ?? []).map((t) => t.toLowerCase()))
  const padrao =
    c.nicho === 'chill'
      ? tagsChill(`${c.titulo} ${corpo}`, rede, longo)
      : REDES[rede].limite <= 500
        ? TAGS_POR_NICHO[c.nicho].slice(0, 2)
        : [...TAGS_POR_NICHO[c.nicho], ...(rede === 'youtube' && !longo ? ['#Shorts'] : rede === 'tiktok' ? ['#ParaVoce'] : [])]
  const tagsGeridas = c.tagsAuto ? padrao.filter((t) => !usadas.has(t.toLowerCase())) : []
  return { texto: [corpo, tagsGeridas.join(' ')].filter(Boolean).join('\n\n'), tagsGeridas }
}

const excesso = (c: Campos, rede: Rede) => legenda(c.titulo, c.texto, rede).length - REDES[rede].limite

const estaBloqueado = (i: Item) =>
  ['Agendado', 'Enviando', 'Conferir', 'Publicado'].includes(i.status ?? '') || !!i.aprovado

const situacao = (i: Item): Situacao =>
  i.status === 'Agendado' || i.status === 'Publicado' ? 'sent' : estaBloqueado(i) || i.status === 'Falha' ? 'error' : 'draft'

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
  return recalcular ? { ...campos, ...aplicarTags(campos, item.rede, item.formato === 'longo') } : campos
}

interface CartaoProps {
  ref: Ref<CartaoHandle>
  item: Item
  agenda: DadosAgenda
  oculto: boolean
  marcado: boolean
  onMarcar: (marcado: boolean) => void
  onConexao: (id: string, conectado: boolean) => void
  confirmar: (alvos: Alvo[]) => Promise<boolean>
}

function Cartao({ ref, item, agenda, oculto, marcado, onMarcar, onConexao, confirmar }: CartaoProps) {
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
  const [titulo, texto] = useWatch({ control, name: ['titulo', 'texto'] })
  const tamanho = legenda(titulo, texto, item.rede).length
  const longo = item.formato === 'longo'
  const limite = REDES[item.rede].limite
  const nome = longo ? 'YouTube · vídeo longo' : REDES[item.rede].nome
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
  // Vídeo longo não passa pelo Buffer: nunca entra no envio, nem em lote.
  const conectado = !!canal && agenda.connected && !longo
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
    const r = aplicarTags(getValues(), item.rede, longo)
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

  function montarAlvo(c: Campos): Alvo {
    // O canal vem do nicho atual do formulário, não do último render.
    const conta = agenda.channels.find(
      (x) => x.id === agenda.map[`${c.nicho}-${item.rede}`] && x.service === item.rede,
    )
    return {
      id: item.id,
      canal: conta?.id ?? '',
      destino: `${nome} · ${conta?.name ?? 'Sem conta'} (${NICHOS[c.nicho]})`,
      titulo: c.titulo,
      quando: c.quando.replace('T', ' '),
    }
  }

  async function persistir(campos: Campos, enviar: boolean, lote: boolean) {
    if (enviar && (!campos.quando || !canal)) {
      toast.error('Confira o horário e o canal.')
      return false
    }
    if (enviar && excesso(campos, item.rede) > 0) {
      toast.error(`${nome} aceita até ${limite} caracteres. Reduza o texto.`)
      return false
    }
    if (enviar && !lote && !(await confirmar([montarAlvo(campos)]))) return false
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
      return conectado && !!c.titulo.trim() && excesso(c, item.rede) <= 0 && Date.parse(c.quando + '-03:00') > Date.now() + 120000
    },
    alvo: () => montarAlvo(getValues()),
    dados: () => getValues(),
    receber: (origem, campos) => {
      if (bloqueado || pendente) return
      const mudar = <K extends keyof Campos>(k: K, v: Campos[K]) =>
        setValue(k as keyof Campos, v as never, { shouldDirty: true })
      const atual = getValues()
      if (campos.has('titulo')) mudar('titulo', origem.titulo)
      if (campos.has('descricao') || campos.has('hashtags')) {
        const meu = separarTags(atual.texto)
        const outro = separarTags(origem.texto)
        const corpo = campos.has('descricao') ? outro.corpo : meu.corpo
        const tags = campos.has('hashtags') ? outro.tags : meu.tags
        mudar('texto', [corpo, tags].filter(Boolean).join('\n\n'))
        // Hashtags copiadas são escolha do usuário: o automático não as reescreve.
        if (campos.has('hashtags')) {
          mudar('tagsAuto', false)
          mudar('tagsGeridas', [])
        }
      }
      if (campos.has('ia')) mudar('ia', origem.ia)
      if (campos.has('infantil')) mudar('infantil', atual.nicho === 'animacoes' || origem.infantil)
    },
    definirHorario: (valor) => setValue('quando', valor, { shouldDirty: true }),
    salvar,
  }))

  async function excluir() {
    if (
      (await ask(`Excluir o rascunho “${getValues('titulo') || 'Sem título'}” de ${nome}? Ele será movido para a lixeira.`,'Mover para a lixeira'))
    )
      exclusao.mutate()
  }

  const estado = situacao(item)
  const destino = item.destino || (longo ? 'Envio pelo YouTube Studio' : canal?.name) || 'Sem canal conectado'
  const dica = bloqueado
    ? item.status === 'Agendado'
      ? 'Alterações posteriores são feitas no Buffer.'
      : item.status === 'Publicado' ? 'Alterações posteriores são feitas no YouTube Studio.' : 'Confira a publicação no Buffer.'
    : longo ? 'Salve o rascunho antes de baixar o pacote.' : conectado
      ? 'O envio requer confirmação.'
      : 'Para agendar, conecte esta rede em Contas.'

  return (
    <article className={`cartao ${item.rede} ${estado}${marcado ? ' marcado' : ''}`} hidden={oculto}>
      <header className="topo">
        <span className="rede">
          <i aria-hidden="true">
            <RedeIcone rede={item.rede} />
          </i>
          {nome}
        </span>
        <Badge variant={estado === 'sent' ? 'success' : estado === 'error' ? 'warning' : 'secondary'}>{item.status || 'Rascunho'}</Badge>
        <span className="destino">
          {destino}
          {bloqueado && ` · ${item.youtubeId || item.bufferId || 'Confira o status no Buffer.'}`}
          {item.confirmado && ` · confirmado para ${new Date(item.confirmado).toLocaleString('pt-BR', { timeZone: 'America/Sao_Paulo', dateStyle: 'short', timeStyle: 'short' })}`}
        </span>
        {!bloqueado && (
          <div className="topo-acoes">
            <label className="marcar">
              <Checkbox
                checked={marcado}
                disabled={pendente}
                onChange={(e) => onMarcar(e.target.checked)}
              />
              Selecionar
            </label>
            <Button
              type="button"
              variant="danger" size="icon"
              title="Excluir rascunho"
              aria-label={`Excluir rascunho ${item.titulo}`}
              disabled={pendente}
              onClick={excluir}
            >
              <Trash2 size={17} aria-hidden="true" />
            </Button>
          </div>
        )}
      </header>

      <fieldset disabled={bloqueado || pendente} aria-label="Dados da publicação">
        <div className="edicao">
          <label>
            {temTitulo(item.rede) ? 'Título' : 'Título · primeira linha da legenda'}
            <Input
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
            <Textarea
              rows={6}
              maxLength={5000}
              aria-invalid={!!errors.texto}
              onFocus={(e) => {
                textoNoFoco.current = e.target.value
              }}
              {...register('texto', { onBlur: aoSairDoTexto })}
            />
            {errors.texto && <span className="erro">{errors.texto.message}</span>}
            <small className={tamanho > limite ? 'erro' : undefined}>
              {tamanho} de {limite} caracteres{temTitulo(item.rede) ? '' : ', com o título'}
            </small>
          </label>
        </div>

        <div className="programacao">
          <SchedulePicker
            label="Data e hora"
            value={quando}
            disabled={bloqueado || pendente}
            network={item.rede}
            change={(s) => setValue('quando', s, { shouldDirty: true, shouldValidate: true })}
          />
          <details>
            <summary>Mais opções · {NICHOS[nicho]}</summary>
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
          {!bloqueado && (
            <label className="opcao">
              <Checkbox {...register('tagsAuto', { onChange: atualizarTags })} />
              Hashtags automáticas do nicho
            </label>
          )}
          <div className="opcoes">
            <label className="opcao">
              <Checkbox {...register('ia')} />
              {marcaIA(item.rede) ? 'Gerado com IA' : `Gerado com IA (só registro, não vai ao ${REDES[item.rede].curto})`}
            </label>
            <label className="opcao">
              <Checkbox
                checked={infantil}
                disabled={nicho === 'animacoes'}
                onChange={(e) => setValue('infantil', e.target.checked, { shouldDirty: true })}
              />
              {item.rede === 'youtube' ? 'Para crianças' : `Para crianças (só registro, não vai ao ${REDES[item.rede].curto})`}
            </label>
          </div>
          </details>
          {!bloqueado && (
            <div className="acoes">
              <Button type="button" variant="secondary" onClick={() => void salvar(false)}>
                <Save size={16} aria-hidden="true" />
                Salvar rascunho
              </Button>
              {!longo && (
                <Button
                  type="button"
                  disabled={!conectado}
                  onClick={() => void salvar(true)}
                >
                  <Send size={16} aria-hidden="true" />
                  {gravacao.isPending && gravacao.variables.enviar ? 'Enviando…' : 'Agendar no Buffer'}
                </Button>
              )}
            </div>
          )}
          <p className="dica">{dica}</p>
          {longo && !bloqueado && <EnvioManual item={item} quando={quando} />}
        </div>
      </fieldset>
      {item.pai && <Vinculo item={item} />}
      <Desempenho item={item} />
    </article>
  )
}

function Copiar({ redes, copiar }: { redes: Rede[]; copiar: (de: Rede, campos: ReadonlySet<Copiavel>) => void }) {
  const [campos, setCampos] = useState<ReadonlySet<Copiavel>>(new Set())
  return (
    <details className="copiar">
      <summary>Copiar textos entre as redes</summary>
      <div role="group" aria-label="Copiar campos entre as versões">
      {(Object.keys(COPIAVEIS) as Copiavel[]).map((k) => (
        <label key={k} className="opcao">
          <Checkbox
            checked={campos.has(k)}
            onChange={(e) => {
              const novo = new Set(campos)
              if (e.target.checked) novo.add(k)
              else novo.delete(k)
              setCampos(novo)
            }}
          />
          {COPIAVEIS[k]}
        </label>
      ))}
      {redes.map((de) => (
        <Button key={de} type="button" variant="secondary" disabled={!campos.size} onClick={() => copiar(de, campos)}>
          {REDES[de].curto} → {redes.length === 2 ? REDES[redes.find((r) => r !== de)!].curto : 'demais'}
        </Button>
      ))}
      </div>
    </details>
  )
}

interface Revisao {
  alvos: Alvo[]
  duplicados: string[]
  resolver: (ok: boolean) => void
}

function Conferencia({ revisao, fechar }: { revisao: Revisao; fechar: (ok: boolean) => void }) {
  const impedido = revisao.duplicados.length > 0 || revisao.alvos.some((a) => !a.canal)
  return (
    <AlertDialog open onOpenChange={(aberto) => !aberto && fechar(false)}>
      <AlertDialogContent className="conferencia">
        <AlertDialogHeader>
          <AlertDialogTitle>Conferir envio</AlertDialogTitle>
          <AlertDialogDescription>
            O vídeo será enviado agora ao Buffer para publicação automática. Horários de Brasília.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <ul>
          {revisao.alvos.map((a) => {
            const repetido = revisao.duplicados.includes(a.id)
            return (
              <li key={a.id} className={repetido || !a.canal ? 'problema' : undefined}>
                <strong>{a.titulo}</strong>
                <span>{a.destino}</span>
                <span>{a.quando}</span>
                {repetido && <em>Duplicado: este vídeo já foi enviado ou está em conferência nessa conta.</em>}
                {!a.canal && <em>Conta ausente. Conecte em Contas.</em>}
              </li>
            )
          })}
        </ul>
        <AlertDialogFooter>
          <AlertDialogCancel>Cancelar</AlertDialogCancel>
          <AlertDialogAction disabled={impedido} onClick={() => fechar(true)}>
            Confirmar envio
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}

export default function Agenda() {
  const cliente = useQueryClient()
  const { data, error, isFetching, refetch } = useQuery({ queryKey: CHAVE, queryFn: buscarAgenda })
  const [rede, setRede] = useState('')
  // Vídeo aberto; sem escolha, o que veio de Meus vídeos ou o primeiro da lista.
  const veio = useLocation({ select: (l) => l.hash })
  const [escolhido, abrir] = useState<string>()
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

  const [revisao, setRevisao] = useState<Revisao | null>(null)
  const conferindo = useRef(false)

  const confirmar = useCallback(async (alvos: Alvo[]) => {
    if (conferindo.current) return false
    conferindo.current = true
    try {
      const { duplicados } = await api<{ duplicados: string[] }>('/api/agenda/conferir', {
        itens: alvos.map((a) => ({ id: a.id, canal: a.canal })),
      })
      return await new Promise<boolean>((resolver) => setRevisao({ alvos, duplicados, resolver }))
    } catch (e) {
      toast.error(mensagem(e))
      return false
    } finally {
      conferindo.current = false
      setRevisao(null)
    }
  }, [])

  const itens = [...(data?.items ?? [])].sort((a, b) => (a.quando || '9').localeCompare(b.quando || '9'))
  const passa = (i: Item, r: string, p: string) => (!r || r === i.rede) && (!p || p === situacao(i))
  const visiveis = itens.filter((i) => passa(i, rede, progresso))
  const disponiveis = visiveis.filter((i) => !estaBloqueado(i))
  const selecionados = disponiveis.filter((i) => marcados.has(i.id))

  function filtrar(r: string, p: string) {
    setRede(r)
    setProgresso(p)
    // O que sai da tela sai também do lote.
    setMarcados(new Set(selecionados.filter((i) => passa(i, r, p)).map((i) => i.id)))
  }

  function marcar(ids: string[], marcado: boolean) {
    setMarcados((atual) => {
      const novo = new Set(atual)
      for (const id of ids) marcado ? novo.add(id) : novo.delete(id)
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

  const grupos = new Map<string, Item[]>()
  for (const i of itens) grupos.set(i.arquivo, [...(grupos.get(i.arquivo) ?? []), i])
  grupos.forEach((g) => g.sort((a, b) => a.rede.localeCompare(b.rede)))

  const naTela = [...grupos.keys()].filter((a) => grupos.get(a)!.some((i) => visiveis.includes(i)))
  const aberto = escolhido ?? (naTela.includes(veio) ? veio : naTela[0])

  function copiar(grupo: Item[], de: Rede, campos: ReadonlySet<Copiavel>) {
    const origem = cartoes.current.get(grupo.find((i) => i.rede === de)?.id ?? '')
    const destinos = grupo.filter((i) => i.rede !== de && !estaBloqueado(i))
    if (!origem || !destinos.length) {
      toast.error('As outras versões já foram enviadas ou reservadas.')
      return
    }
    for (const i of destinos) cartoes.current.get(i.id)?.receber(origem.dados(), campos)
    toast.success('Campos copiados. Salve o rascunho para manter.')
  }

  async function agendarSelecionados() {
    const alvos = selecionados.map((i) => cartoes.current.get(i.id))
    const falta = alvos.findIndex((c) => !c?.pronto())
    if (!alvos.length || falta >= 0) {
      if (falta >= 0) abrir(selecionados[falta].arquivo)
      toast.error('Confira as contas, títulos, tamanho dos textos e horários futuros de todos os selecionados.')
      return
    }
    if (!(await confirmar(alvos.map((c) => c!.alvo())))) return
    const feitos = await processar(true)
    if (feitos === alvos.length) toast.success(`${feitos} de ${alvos.length} agendamentos aceitos.`)
    else toast.warning(`${feitos} de ${alvos.length} agendamentos aceitos. Confira os itens restantes.`)
  }

  return (
    <section className="agenda" inert={ocupado} aria-busy={ocupado || isFetching}>
      <header className="cabecalho">
        <h1>Publicar</h1>
        <small>
          <Clock size={15} aria-hidden="true" />
          Horário de Brasília · UTC−3
        </small>
      </header>

      {!data ? (
        <div className="vazio" role="status">
          {error ? (
            <>
              <strong>Não foi possível carregar as publicações</strong>
              <p>{mensagem(error)}</p>
              <Button
                type="button"
                variant="secondary"
                disabled={isFetching}
                onClick={() => void refetch()}
              >
                <RefreshCw size={16} aria-hidden="true" />
                Tentar novamente
              </Button>
            </>
          ) : (
            'Carregando…'
          )}
        </div>
      ) : !itens.length ? (
        <div className="vazio">
          <strong>Nada para publicar ainda</strong>
          <p>Abra um vídeo pronto e clique em “Preparar publicação”.</p>
          <Button asChild>
            <Link to="/">Ver meus vídeos</Link>
          </Button>
        </div>
      ) : (
        <>
          {!data.connected && (
            <div className="aviso">
              <p>Falta conectar suas redes. Até lá, os textos ficam salvos como rascunho.</p>
              <Button asChild>
                <Link to="/contas">Conectar contas</Link>
              </Button>
            </div>
          )}

          <div className="filtros">
            <Tabs value={progresso || 'todos'} onValueChange={(v) => filtrar(rede, v === 'todos' ? '' : v)}>
              <TabsList aria-label="Filtrar status">
                {([['todos', 'Todos'], ['draft', 'Rascunhos'], ['sent', 'Agendados'], ['error', 'Atenção']] as const).map(([v, label]) => {
                  const n = itens.filter((i) => passa(i, rede, v === 'todos' ? '' : v)).length
                  return <TabsTrigger key={v} value={v} className="px-3">{label} <small>{n}</small></TabsTrigger>
                })}
              </TabsList>
            </Tabs>
            <Choice
              label="Filtrar rede"
              value={rede}
              onValueChange={(v) => filtrar(v, progresso)}
              options={[
                { value: '', label: 'Todas as redes' },
                ...TODAS.filter((r) => r === rede || itens.some((i) => i.rede === r)).map((r) => ({
                  value: r,
                  label: REDES[r].nome,
                })),
              ]}
            />
          </div>
          {disponiveis.length > 0 && (
            <div className="todos">
              <SelectAll total={disponiveis.length} marked={selecionados.length} onChange={(v) => setMarcados(new Set(v ? disponiveis.map((i) => i.id) : []))} />
            </div>
          )}

          {selecionados.length > 0 && (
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
              <h2>Agendar vários de uma vez</h2>
              <p className="resumo" aria-live="polite">{ocupado && 'Processando…'}</p>
            </div>
            <SchedulePicker
              label="Primeiro horário"
              value={lote.watch('inicio')}
              change={(s) => lote.setValue('inicio', s, { shouldDirty: true, shouldValidate: true })}
            />
            <label>
              Intervalo (horas)
              <Input
                type="number"
                min={1}
                max={168}
                {...lote.register('intervalo', { valueAsNumber: true })}
              />
            </label>
            <Button type="submit" variant="secondary" disabled={!selecionados.length}>
              <CalendarClock size={16} aria-hidden="true" />
              Distribuir horários
            </Button>
            <Button
              type="button"
              disabled={!selecionados.length || selecionados.some((i) => !conexoes[i.id])}
              onClick={() => void agendarSelecionados()}
            >
              <Send size={16} aria-hidden="true" />
              Agendar selecionados
            </Button>
            <footer>
              <span>
                Distribuir horários só preenche os rascunhos, com o mesmo horário em todas as redes. Nada é enviado.
              </span>
              <Button
                type="button"
                variant="danger"
                onClick={() =>
                  void discardMany(
                    selecionados.map((i) => '/excluir/rascunho/' + encodeURIComponent(i.id)),
                    `Mover ${selecionados.length === 1 ? '1 rascunho' : selecionados.length + ' rascunhos'} para a lixeira? Alterações não salvas nesses rascunhos serão perdidas.`,
                  )
                }
              >
                <Trash2 size={16} aria-hidden="true" />
                Excluir selecionados
              </Button>
            </footer>
          </form>
          )}

          <div className="lista">
            {/* Itens filtrados continuam montados para não perder edições. */}
            {[...grupos].map(([arquivo, grupo]) => {
              const livres = grupo.filter((i) => disponiveis.includes(i))
              const marcadosAqui = livres.filter((i) => selecionados.includes(i)).length
              return (
              <section key={arquivo} className="grupo" data-aberto={arquivo === aberto} hidden={!naTela.includes(arquivo)}>
                <header>
                  <Checkbox
                    aria-label={'Selecionar vídeo ' + grupo[0].titulo}
                    checked={livres.length > 0 && marcadosAqui === livres.length}
                    disabled={!livres.length}
                    ref={(el) => {
                      if (el) el.indeterminate = marcadosAqui > 0 && marcadosAqui < livres.length
                    }}
                    onChange={(e) => marcar(livres.map((i) => i.id), e.target.checked)}
                  />
                  <Button type="button" variant="ghost" className="abrir" aria-expanded={arquivo === aberto} onClick={() => abrir(arquivo === aberto ? '' : arquivo)}>
                    <strong>{grupo[0].titulo || 'Sem título'}</strong>
                    <span className="redes">
                      {grupo.map((i) => (
                        <span key={i.id} data-situacao={situacao(i)} title={`${REDES[i.rede].nome}: ${i.status || 'Rascunho'}`}>
                          <RedeIcone rede={i.rede} /> {i.status || 'Rascunho'}
                          {i.quando && ' · ' + i.quando.slice(8, 10) + '/' + i.quando.slice(5, 7) + ' ' + i.quando.slice(11, 16)}
                        </span>
                      ))}
                    </span>
                    <ChevronDown aria-hidden="true" />
                  </Button>
                </header>
                <Media
                  controls={arquivo === aberto}
                  playsInline
                  preload="metadata"
                  src={`/previa/${encodeURIComponent(grupo[0].id)}#t=0.2`}
                  aria-label={`Prévia de ${grupo[0].titulo}`}
                />
                <div className="versoes" hidden={arquivo !== aberto}>
                {new Set(grupo.map((i) => i.rede)).size > 1 && (
                  <Copiar
                    redes={grupo.map((i) => i.rede)}
                    copiar={(de, campos) => copiar(grupo, de, campos)}
                  />
                )}
                {grupo.map((item) => (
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
                    onMarcar={(m) => marcar([item.id], m)}
                    onConexao={informarConexao}
                    confirmar={confirmar}
                  />
                ))}
                </div>
              </section>
              )
            })}
            {!visiveis.length && <div className="vazio">Nenhuma publicação com esses filtros.</div>}
          </div>
          <Comparacao itens={itens} />
        </>
      )}
      {revisao && <Conferencia revisao={revisao} fechar={revisao.resolver} />}
    </section>
  )
}
