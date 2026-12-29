import { useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { convertFileSrc } from '@tauri-apps/api/core'
import { Mic, Trash2, Upload } from 'lucide-react'
import { Button } from '../../components/ui/button'
import { Choice } from '../../components/Choice'
import { ask } from '../../components/Confirmation'
import { api } from '../../lib/api'
import type { Narration, Scene } from './directorPlan'

const root = '/api/diretor'
export const ANTONIO = 'Voz Antônio'
const PAUSES = [0, 0.25, 0.5, 1, 1.5, 2, 3].map((n) => ({ value: String(n), label: n ? String(n).replace('.', ',') + ' s' : 'Nenhuma' }))
type Clip = { clip: string; duration: number }
type Piece = { inicio: number; fim: number; texto: string }

/** Áudio pronto da cena: arquivo da pessoa ou a voz Antônio, com a legenda no tempo que o episódio vai usar. */
export function SceneNarration({
  scene,
  onChange,
  task,
}: {
  scene: Scene
  onChange: (audio: Narration | null) => void
  task: (label: string, fn: () => Promise<void>, wait?: boolean) => Promise<void>
}) {
  const pick = useRef<HTMLInputElement>(null)
  const [now, setNow] = useState(0)
  const audio = scene.audio
  const src = useQuery({
    queryKey: ['media', audio?.clip],
    queryFn: () => api<string>(root + '/narracao/' + audio!.clip),
    enabled: !!audio,
  })
  const pieces = useQuery({
    queryKey: ['legenda', audio?.clip, scene.line],
    queryFn: () => api<{ trechos: Piece[] }>(root + '/legenda', { clip: audio!.clip, line: scene.line }),
    enabled: !!audio && !!scene.line.trim(),
  })
  const use = (clip: Clip, nome: string) => onChange({ ...clip, nome, antes: audio?.antes ?? 0, depois: audio?.depois ?? 0 })
  async function send(file?: File) {
    if (!file) return
    const form = new FormData()
    form.set('file', file)
    await task('Importando narração…', async () => use(await api<Clip>(root + '/narracao', form), file.name), true)
  }
  async function antonio() {
    if (
      !(await ask('A voz Antônio é online: o texto desta fala será enviado à Microsoft. A voz do Studio continua sendo feita só neste PC.', 'Gerar com Antônio'))
    )
      return
    await task('Gerando a voz Antônio…', async () => use(await api<Clip>(root + '/antonio', { line: scene.line }), ANTONIO), true)
  }
  const caption = pieces.data?.trechos.find((p) => now >= p.inicio && now < p.fim)?.texto
  return (
    <details open={!!audio}>
      <summary>Usar outra narração</summary>
      <p>Sem nada aqui, a fala usa a voz do personagem, feita neste PC.</p>
      {audio && (
        <div className="space-y-3">
          <div className="line">
            <strong className="min-w-0 truncate">{audio.nome}</strong>
            <Button variant="danger" size="icon" aria-label="Voltar para a voz do Studio" onClick={() => onChange(null)}>
              <Trash2 aria-hidden="true" />
            </Button>
          </div>
          {src.isError ? (
            <small role="alert">Este áudio não está mais neste PC. Importe de novo ou volte para a voz do Studio.</small>
          ) : (
            <audio
              controls
              className="w-full"
              aria-label="Ouvir narração da cena"
              src={src.data ? convertFileSrc(src.data) : undefined}
              onTimeUpdate={(ev) => setNow(ev.currentTarget.currentTime)}
            />
          )}
          <p className="min-h-6 text-center font-bold" data-testid="legenda">
            {caption}
          </p>
          <div className="pair">
            {(
              [
                ['Pausa antes', 'antes'],
                ['Pausa depois', 'depois'],
              ] as const
            ).map(([label, key]) => (
              <label key={key}>
                {label}
                <Choice label={label} value={String(audio[key])} options={PAUSES} onValueChange={(v) => onChange({ ...audio, [key]: +v })} />
              </label>
            ))}
          </div>
        </div>
      )}
      <div className="flex flex-wrap gap-2">
        <input
          ref={pick}
          type="file"
          hidden
          accept=".wav,.mp3"
          aria-label="Arquivo de narração"
          onChange={(ev) => {
            const file = ev.target.files?.[0]
            ev.target.value = ''
            void send(file)
          }}
        />
        <Button variant="secondary" onClick={() => pick.current?.click()}>
          <Upload aria-hidden="true" /> Importar WAV ou MP3
        </Button>
        <Button variant="secondary" disabled={!scene.line.trim()} onClick={antonio}>
          <Mic aria-hidden="true" /> Gerar com Antônio (online)
        </Button>
      </div>
    </details>
  )
}
