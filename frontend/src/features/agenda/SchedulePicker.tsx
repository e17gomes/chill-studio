import { useState, useEffect, useRef } from 'react'
import { CalendarDays, ChevronDown, Clock3, Check } from 'lucide-react'
import { format, parseISO, addDays } from 'date-fns'
import { ptBR } from 'date-fns/locale/pt-BR'
import { Calendar } from '../../components/ui/calendar'
import { Popover, PopoverTrigger, PopoverContent } from '../../components/ui/popover'
import { Button } from '../../components/ui/button'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '../../components/ui/tabs'
import { Input } from '../../components/ui/input'
import { REDES, type Rede } from './redes'
import './schedule.css'

// Buffer 2026, local time. Sunday first.
const peaks = {
  tiktok: [
    [9, 12, 13],
    [8, 11, 13],
    [6, 7, 22],
    [6, 21, 22],
    [6, 13, 22],
    [18, 20, 22],
    [15, 16, 17],
  ],
  youtube: [
    [17, 19, 20],
    [17, 18, 20],
    [19, 20, 21],
    [19, 20, 21],
    [19, 20, 21],
    [16, 18, 19],
    [11, 18, 19],
  ],
}

const stamp = (date: Date) => format(date, 'yyyy-MM-dd')
const brasilia = (ms: number) => new Date(ms - 3 * 3600000).toISOString().slice(0, 16)
const pad = (n: number) => String(n).padStart(2, '0')
type Network = keyof typeof peaks
function dateName(day: string, today: string) {
  if (day === today) return 'Hoje'
  if (day === stamp(addDays(parseISO(today), 1))) return 'Amanhã'
  return format(parseISO(day), 'dd MMM yyyy', { locale: ptBR })
}
type Props = {
  label: string
  value: string
  change: (s: string) => void
  network?: Rede
  disabled?: boolean
}
export function SchedulePicker({ label, value, change, network, disabled }: Props) {
  const [open, setOpen] = useState(false)
  const [tab, setTab] = useState('date')
  const [now, setNow] = useState(Date.now)
  const draft = value || brasilia(now + 3600000)
  const minute = useRef<HTMLInputElement>(null)
  const [editing, setEditing] = useState<{ i: number; digits: string } | null>(null)
  function segment(i: number) {
    const max = i === 0 ? 24 : 60
    const raw = draft.slice(11 + i * 3, 13 + i * 3)
    function commit(n: number) {
      const str = pad(n)
      change(draft.slice(0, 11) + (i === 0 ? str + draft.slice(13) : draft.slice(11, 14) + str))
    }
    return (
      <Input
        ref={i ? minute : undefined}
        type="text"
        inputMode="numeric"
        autoComplete="off"
        disabled={disabled}
        role="spinbutton"
        aria-label={i ? 'Minuto' : 'Hora'}
        aria-valuemin={0}
        aria-valuemax={max - 1}
        aria-valuenow={+raw}
        value={editing?.i === i ? editing.digits : raw}
        onFocus={(e) => e.currentTarget.select()}
        onClick={(e) => e.currentTarget.select()}
        onBlur={() => setEditing(null)}
        onPaste={(e) => {
          const t = e.clipboardData.getData('text').trim()
          if (/^([01]\d|2[0-3]):[0-5]\d$/.test(t)) {
            e.preventDefault()
            setEditing(null)
            change(draft.slice(0, 11) + t)
          }
        }}
        onKeyDown={(e) => {
          if (e.key === 'ArrowUp' || e.key === 'ArrowDown') {
            e.preventDefault()
            setEditing(null)
            commit((+raw + max + (e.key === 'ArrowUp' ? 1 : -1)) % max)
          }
          if (!i && e.key === ':') {
            e.preventDefault()
            minute.current?.focus()
          }
          if (e.key === 'Enter') {
            e.preventDefault()
            e.currentTarget.blur()
          }
        }}
        onChange={(e) => {
          const text = e.target.value
          if (!/^\d*$/.test(text)) return
          const digits = text.length > 2 ? text.slice(-1) : text
          if (+digits >= max) {
            e.target.select()
            return
          }
          setEditing({ i, digits })
          if (digits) commit(+digits)
          if (!i && digits.length === 2) minute.current?.focus()
        }}
      />
    )
  }
  useEffect(() => {
    if (disabled) return
    const id = setInterval(() => setNow(Date.now()), 10000)
    return () => clearInterval(id)
  }, [disabled])
  const today = brasilia(now).slice(0, 10)
  const day = draft.slice(0, 10) || today
  const base = parseISO(day < today ? today : day)
  const selected = parseISO(day)
  const valid = Date.parse(draft + '-03:00') > now + 120000
  const display = value
    ? dateName(value.slice(0, 10), brasilia(Date.now()).slice(0, 10))
    : 'Escolher horário'
  function apply(next: string) {
    if (Date.parse(next + '-03:00') <= Date.now() + 120000) {
      setNow(Date.now())
      return
    }
    change(next)
    setOpen(false)
  }
  return (
    <div className="scheduleField">
      <span>{label} · Brasília</span>
      <div className="dateLine">
        <Popover
          open={open}
          onOpenChange={(v) => {
            if (v) {
              setNow(Date.now())

              setTab('date')
            }
            setOpen(v)
          }}
        >
          <PopoverTrigger asChild>
            <Button
              type="button"
              variant="outline"
              disabled={disabled}
              className="scheduleTrigger"
              data-when={value}
              aria-label={label + ', ' + display}
            >
              <CalendarDays />
              <span>{display}</span>
              <ChevronDown />
            </Button>
          </PopoverTrigger>
          <PopoverContent
            align="start"
            collisionPadding={12}
            sideOffset={6}
            className="schedulePanel"
            aria-label={label + ' de Brasília'}
          >
            <Tabs value={tab} onValueChange={setTab}>
              <TabsList className="w-full">
                <TabsTrigger value="date">Calendário</TabsTrigger>
                <TabsTrigger value="slots">Sugestões</TabsTrigger>
              </TabsList>
              <TabsContent value="date">
                <Calendar
                  mode="single"
                  locale={ptBR}
                  today={parseISO(today)}
                  selected={selected}
                  defaultMonth={base}
                  startMonth={parseISO(today)}
                  disabled={{ before: parseISO(today) }}
                  onSelect={(d) => {
                    if (d) {
                      change(stamp(d) + 'T' + draft.slice(11, 16))
                      setOpen(false)
                    }
                  }}
                />
                <div className="clockFooter">
                  <Button
                    type="button"
                    variant="ghost"
                    onClick={() => apply(brasilia(Date.now() + 3600000))}
                  >
                    Daqui a 1 h
                  </Button>
                  <Button type="button" variant="secondary" onClick={() => setOpen(false)}>
                    Fechar
                  </Button>
                </div>
              </TabsContent>
              <TabsContent value="slots">
                <p>
                  Horários de maior engajamento por rede e dia da semana. Referência geral do Buffer, no
                  horário de Brasília.
                </p>
                {(network && network in peaks ? [network as Network] : (Object.keys(peaks) as Network[])).map((net) => (
                  <div key={net} className="slots">
                    <strong>{REDES[net].nome}</strong>
                    {[base, addDays(base, 1)]
                      .flatMap((d) => peaks[net][d.getDay()].map((h) => stamp(d) + 'T' + pad(h) + ':00'))
                      .filter((t) => Date.parse(t + '-03:00') > now + 120000)
                      .slice(0, 3)
                      .map((t) => (
                        <Button
                          type="button"
                          variant="ghost"
                          key={t}
                          aria-pressed={t === value}
                          onClick={() => apply(t)}
                        >
                          <span>
                            {dateName(t.slice(0, 10), today)} ·{' '}
                            {format(parseISO(t), 'EEE', { locale: ptBR })}
                          </span>
                          {t === value && <Check />}
                          {t.slice(11)}
                        </Button>
                      ))}
                  </div>
                ))}
                <small>
                  Escolha um horário para preencher o campo. O envio continua pendente de confirmação.
                </small>
              </TabsContent>
            </Tabs>
          </PopoverContent>
        </Popover>
        <div className="timeDirect">
          <Clock3 size={15} />
          {segment(0)}
          <span>:</span>
          {segment(1)}
        </div>
      </div>
      {!valid && !disabled && (
        <small role="alert">Escolha um horário com mais de 2 minutos de antecedência.</small>
      )}
    </div>
  )
}
