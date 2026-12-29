import { useRef } from 'react'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Textarea } from '../../components/ui/textarea'
import { error } from '../../lib/api'
import type { Visual } from './darkScript'

/** Reduz no próprio app: a referência só precisa mostrar a aparência. */
async function shrink(file: File) {
  const image = await createImageBitmap(file).catch(() => { throw new Error('Não deu para abrir “' + file.name + '”. Use JPG, PNG ou WebP.') })
  const k = Math.min(1, 1024 / Math.max(image.width, image.height))
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(image.width * k)
  canvas.height = Math.round(image.height * k)
  canvas.getContext('2d')!.drawImage(image, 0, 0, canvas.width, canvas.height)
  return canvas.toDataURL('image/jpeg', 0.86).split(',')[1]
}

/** Estilo, personagens e referências que valem para todas as imagens geradas do vídeo. */
export function Identity({ value, onChange, photos, setPhotos, gemini }: {
  value: Visual; onChange: (v: Visual) => void; photos: string[]; setPhotos: (p: string[]) => void; gemini: boolean
}) {
  const pick = useRef<HTMLInputElement>(null)
  const card = (i: number, patch: Partial<Visual['fichas'][number]>) => onChange({ ...value, fichas: value.fichas.map((f, k) => (k === i ? { ...f, ...patch } : f)) })
  async function add(files: FileList | null) {
    try {
      setPhotos([...photos, ...(await Promise.all([...(files ?? [])].slice(0, 3 - photos.length).map(shrink)))])
    } catch (e) {
      error(e)
    }
  }
  return (
    <details className="voicesBox">
      <summary>Identidade visual das imagens de IA</summary>
      <div className="grid gap-3 pt-3">
        <label>
          Estilo deste vídeo
          <Textarea rows={2} maxLength={500} value={value.estilo} placeholder="Vazio usa o estilo do canal. Em inglês funciona melhor." onChange={(e) => onChange({ ...value, estilo: e.target.value })} />
        </label>
        <p>Personagens e lugares que se repetem. A descrição entra em toda cena que cita o nome.</p>
        {value.fichas.map((f, i) => (
          <div key={i} className="grid gap-2 border border-border rounded-xl p-3">
            <label>Nome <Input value={f.nome} maxLength={60} onChange={(e) => card(i, { nome: e.target.value })} /></label>
            <label>Aparência fixa <Textarea rows={2} maxLength={400} value={f.descricao} placeholder="50-year-old man, grey beard, navy wool coat" onChange={(e) => card(i, { descricao: e.target.value })} /></label>
            <Button type="button" variant="ghost" onClick={() => onChange({ ...value, fichas: value.fichas.filter((_, k) => k !== i) })}>Remover</Button>
          </div>
        ))}
        <Button type="button" variant="secondary" disabled={value.fichas.length >= 6} onClick={() => onChange({ ...value, fichas: [...value.fichas, { nome: '', descricao: '' }] })}>Adicionar personagem ou lugar</Button>
        {gemini ? (
          <>
            <div className="flex flex-wrap gap-2">
              {photos.map((p, i) => (
                <div key={i} className="grid gap-1 justify-items-center">
                  <img className="h-20 rounded-lg" src={'data:image/jpeg;base64,' + p} alt={'Referência ' + (i + 1)} />
                  <Button type="button" variant="ghost" aria-label={'Remover referência ' + (i + 1)} onClick={() => setPhotos(photos.filter((_, k) => k !== i))}>Remover</Button>
                </div>
              ))}
            </div>
            <input ref={pick} hidden type="file" multiple accept="image/jpeg,image/png,image/webp" onChange={(e) => { void add(e.target.files); e.target.value = '' }} />
            <Button type="button" variant="secondary" disabled={photos.length >= 3} onClick={() => pick.current?.click()}>Adicionar imagem de referência</Button>
            <small>Até 3. Com referência, as imagens são feitas pelo Gemini e ela é enviada junto.</small>
          </>
        ) : <small>Imagens de referência precisam da chave do Gemini.</small>}
      </div>
    </details>
  )
}
