import * as React from "react"
import { cn } from "../../lib/utils"

// Nativo de propósito: register() do formulário e `indeterminate` funcionam sem adaptador.
function Checkbox({ className, ...props }: Omit<React.ComponentProps<"input">, "type">) {
  return (
    <input
      type="checkbox"
      data-slot="checkbox"
      className={cn(
        "size-4 shrink-0 cursor-pointer rounded accent-primary outline-none not-disabled:hover:brightness-125 focus-visible:ring-[3px] focus-visible:ring-ring/50 disabled:cursor-not-allowed disabled:opacity-50",
        className
      )}
      {...props}
    />
  )
}

export { Checkbox }
