// node tests/test_roteiro.mjs
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { guess, looksJson, onlyIdea, readJson, readScript, restyle, series, visual, writeScript } from '../frontend/src/features/creations/directorPlan.ts'

assert.deepEqual(series().actors, [])
{ // Quem fala fora da cena volta do texto como "narrando"
  const s = { ...series(), actors: [{ name: 'Lia', look: 'gata', voice: '' }, { name: 'Zé', look: 'urso', voice: '' }] }
  const text = writeScript(s, { title: 'T', idea: '', memory: '', scenes: [{ place: 'Praia', action: 'Zé pula.', who: 'Lia', cast: ['Zé'], line: 'Oi', seconds: 0 }] })
  if (text) assert.match(text, /Lia \(narrando\): Oi/)
}
for (const [text, want] of [
  ['Quero em 2D', '2d'], ['novela em 3d', '3d'], ['não quero 2D, faz 3D', '3d'], ['2D, não 3D', '2d'],
  ['não é 3D', '2d'], ['sem ser em 2d', '3d'], ['Desenho animado de gatos', '2d'], ['Lia corre', undefined],
  ['Estilo: Roblox infantil', 'roblox'], ['quero no estilo do minecraft', 'minecraft'], ['Animação Minecraft 3D', 'minecraft'],
  ['Lia e Nico jogam Minecraft em casa', undefined], ['Desenho 2D: Leo abre o Roblox', '2d'],
]) assert.equal(guess(text).visual, want, text)
assert.equal(guess('Uma novela de frutas').kind, 'novelas')
assert.equal(guess('História infantil').kind, 'animacoes')
assert.equal(guess('x'.repeat(300) + ' novela').kind, undefined)
assert.equal(restyle('Novela de frutas · 3D cinematográfico', '2d'), 'Novela de frutas · 2D cinematográfico')
assert.equal(restyle('', '2d'), '2D')
for (const look of ['2d', '3d', 'roblox', 'minecraft']) assert.equal(visual({ ...series(), style: restyle('Aventura · 3D colorido', look) }), look)
assert.equal(readJson('{"visual":"Roblox","title":"T","scenes":[{"line":"Oi"}]}').visual, 'roblox')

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

// O modelo do gabarito entra pela mesma porta que a resposta da IA
const guide = execFileSync('.venv/Scripts/python.exe', ['-c', "import sys;sys.stdout.reconfigure(encoding='utf8');from backend.criacoes.gabarito import texto;print(texto())"], { encoding: 'utf8' })
const model = guide.slice(guide.indexOf('MODELO'))
let j = readJson('Claro! Aqui está:\n```json\n' + model + '\n```\nBom vídeo!')
assert.deepEqual([j.all, j.name, j.visual, j.kind, j.actors.length, j.episodes.length], [true, 'A Lua de Lia', '2d', 'animacoes', 2, 1])
assert.deepEqual(j.episodes[0].scenes.map((s) => [s.who, s.camera, s.mood ?? '']), [['Lia', 'aproxima', 'medo'], ['Nico', 'close', 'surpreso'], ['N', 'lateral', '']])
// Um campo só: o texto diz o que ele é
for (const t of [model, 'Claro!\n```json\n' + model + '\n```', '{"title"']) assert.ok(looksJson(t))
for (const t of ['Lia corre. {risos}', '[Praia] Lia: Oi', '']) assert.ok(!looksJson(t), t)
assert.ok(onlyIdea('Uma coelha procura a lua. Desenho 2D.\nTermina com suspense.'))
for (const t of ['', '[Praia] Lia corre', 'Uma praia.\nLia (com medo): Oi']) assert.ok(!onlyIdea(t), t)
// Deslizes comuns de IA
j = readJson(JSON.stringify({ series: null, episodes: [{ title: 'T', memory: null, scenes: [{ who: 'Narrador', line: 'Oi', seconds: 5, camera: 'drone' }, { who: 'Zeca', line: 'Ei' }] }] }))
assert.deepEqual([j.episodes[0].scenes[0].who, j.episodes[0].scenes[0].seconds, j.episodes[0].scenes[0].camera], ['N', 0, undefined])
assert.deepEqual(j.actors.map((a) => a.name), ['Zeca'])
assert.equal(readJson('{"title":"T","scenes":[{"line":"Oi"}]}').all, false)
const scene = { line: 'x' }
assert.throws(() => readJson(JSON.stringify({ episodes: [{ title: 'T', scenes: [scene] }, { title: 'U', scenes: [scene, { line: 'x'.repeat(301) }] }] })), /episódio 2, cena 2, campo "line" passou do limite de 300/)
assert.throws(() => readJson('{"episodes":[{"scenes":[{"line":"x"}]}]}'), /episódio 1, campo "title" falta/)
for (const bad of ['', 'oi', '{"episodes":[{"title"', '{}', '{"episodes":[]}']) assert.throws(() => readJson(bad), /JSON/, bad)
// Cenas importadas viram texto editável, e o texto leva de volta às mesmas cenas
const [made] = [readJson(model)]
const book = { ...series(), name: made.name, style: '2D', actors: made.actors }
const ep = { ...made.episodes[0], script: undefined }
r = readScript(writeScript(book, ep), book.actors)
assert.deepEqual(r.scenes.map((s) => [s.who, s.line, s.place]), ep.scenes.map((s) => [s.who, s.line, s.place]))
assert.deepEqual(r.cast, book.actors)
assert.match(r.scenes[0].action, /aproxima.*com medo/)
const mute = (scenes) => writeScript(book, { ...ep, scenes })
assert.equal(readScript(mute([{ place: 'Praia', action: 'Lia corre.', line: '' }, { action: 'Lia pula.', line: '' }]), book.actors).scenes.length, 2)
// O que o texto não consegue dizer não é inventado
assert.equal(mute([{ action: '', line: 'Quem falou?', who: '' }]), '')
assert.equal(mute([]), '')
console.log('OK')
