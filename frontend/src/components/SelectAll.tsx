import { Checkbox } from './ui/checkbox'

/** Marca ou desmarca tudo que está na tela; fica no meio-termo quando só parte está marcada. */
export function SelectAll({ total, marked, onChange }: { total: number; marked: number; onChange: (all: boolean) => void }) {
  return (
    <label className="flex cursor-pointer items-center gap-2">
      <Checkbox
        checked={total > 0 && marked === total}
        disabled={!total}
        ref={(el) => {
          if (el) el.indeterminate = marked > 0 && marked < total
        }}
        onChange={(e) => onChange(e.target.checked)}
      />
      {marked ? `${marked} de ${total} ${marked === 1 ? 'selecionado' : 'selecionados'}` : 'Selecionar todos'}
    </label>
  )
}
