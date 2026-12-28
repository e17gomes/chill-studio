// node tests/test_componentes.mjs — botões e campos vêm de components/ui, para hover, foco e cor serem os mesmos.
import assert from 'node:assert/strict'
import { readdirSync, readFileSync } from 'node:fs'

const root = 'frontend/src'
const files = readdirSync(root, { recursive: true }).map((f) => f.replaceAll('\\', '/')).filter((f) => !f.startsWith('components/ui/'))
const bad = []
for (const f of files.filter((f) => f.endsWith('.tsx'))) {
  // Os botões da janela imitam os do Windows.
  if (f === 'app/WindowControls.tsx') continue
  const text = readFileSync(`${root}/${f}`, 'utf8')
  for (const m of text.matchAll(/<(button|input|textarea|select)\b[\s\S]{0,300}/g)) {
    if (/type="(file|color)"/.test(m[0]) || /^<button\s[^>]*className="folderOpen"/.test(m[0])) continue
    bad.push(`${f}:${text.slice(0, m.index).split('\n').length} <${m[1]}>`)
  }
  if (/className="(primary|secondary|dangerIcon)\b/.test(text)) bad.push(f + ' classe antiga de botão')
}
for (const f of files.filter((f) => f.endsWith('.css'))) {
  const text = readFileSync(`${root}/${f}`, 'utf8')
  for (const m of text.matchAll(/^.*button[^{\n]*:hover[^{\n]*\{/gm)) if (!/windowControls/.test(m[0]) && !/:not\([^)]*:hover/.test(m[0])) bad.push(f + ' hover próprio: ' + m[0])
}
assert.deepEqual(bad, [], 'Use os componentes de frontend/src/components/ui')
console.log('OK')
