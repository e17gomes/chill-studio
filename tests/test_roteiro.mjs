// node tests/test_roteiro.mjs
import assert from 'node:assert/strict'
import { guess, readScript, restyle, series } from '../frontend/src/features/creations/directorPlan.ts'

assert.deepEqual(series().actors, [])
for (const [text, want] of [
  ['Quero em 2D', '2d'], ['novela em 3d', '3d'], ['não quero 2D, faz 3D', '3d'], ['2D, não 3D', '2d'],
  ['não é 3D', '2d'], ['sem ser em 2d', '3d'], ['Desenho animado de gatos', '2d'], ['Lia corre', undefined],
]) assert.equal(guess(text).visual, want, text)
assert.equal(guess('Uma novela de frutas').kind, 'novelas')
assert.equal(guess('História infantil').kind, 'animacoes')
assert.equal(guess('x'.repeat(300) + ' novela').kind, undefined)
assert.equal(restyle('Novela de frutas · 3D cinematográfico', '2d'), 'Novela de frutas · 2D cinematográfico')
assert.equal(restyle('', '2d'), '2D')

// Lista de elenco colada na história, sem linha em branco
let r = readScript('Personagens:\nLia: gata roxa\nZé — urso, voz grave\nLia: Oi!\nN: Fim.', [])
assert.deepEqual(r.cast, [{ name: 'Lia', look: 'gata roxa', voice: '' }, { name: 'Zé', look: 'urso, voz grave', voice: 'voz grave' }])
assert.deepEqual(r.scenes.map((s) => [s.who, s.line]), [['Lia', 'Oi!'], ['N', 'Fim.']])
// Apresentação no meio da ação, inclusive de quem não fala; pedido de estilo não vira cena
r = readScript('Animação 2D infantil\n[Praia] Lia, uma coelha branca, de óculos, corre. Zeca é um robô azul.\nLia: Vem!', [])
assert.deepEqual(r.cast.map((a) => [a.name, a.look]), [['Lia', 'uma coelha branca, de óculos'], ['Zeca', 'um robô azul']])
assert.equal(r.scenes.length, 1)
// Elenco já descrito só muda pela lista
const old = [{ name: 'Lia', look: 'gata', voice: '' }]
assert.equal(readScript('Lia, uma coelha, entra.', old).cast[0].look, 'gata')
assert.equal(readScript('Personagens: Lia (coelha); Nico\n\nLia: Oi', old).cast[0].look, 'coelha')
// Roteiro sem abertura continua igual
r = readScript('[Cozinha] Lia entra.\nLia (com medo): Oi\n\nB: Olá', [...old, { name: 'Nico', look: '', voice: '' }])
assert.deepEqual(r.scenes.map((s) => s.who), ['Lia', 'Nico'])
assert.equal(r.title, undefined)
console.log('OK')
