import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from './ui/select'

type ChoiceProps = {
  label: string
  value: string
  options: { value: string; label: string }[]
  onValueChange: (value: string) => void
  name?: string
  className?: string
  disabled?: boolean
}

export function Choice({
  label,
  value,
  options,
  onValueChange,
  name,
  className,
  disabled,
}: ChoiceProps) {
  // Prefixing every value keeps the empty filter selectable in Radix.
  return (
    <Select
      value={'v:' + value}
      disabled={disabled}
      onValueChange={(key) => {
        if (key.startsWith('v:')) onValueChange(key.slice(2))
      }}
    >
      <SelectTrigger aria-label={label} data-field={name} className={className}>
        <SelectValue />
      </SelectTrigger>
      <SelectContent
      >
        {options.map((item) => (
          <SelectItem key={item.value} value={'v:' + item.value} textValue={item.label}>
            {item.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}
