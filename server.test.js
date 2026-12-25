import { test } from 'node:test'
import assert from 'node:assert/strict'
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { once } from 'node:events'
import { unzipSync, strFromU8 } from 'fflate'
import { createApp, exportSkill } from './server.js'

test('export preserves the saved skill and matches the step preview', async t => {
  const dir = mkdtempSync(join(tmpdir(), 'teddypath-'))
  const file = join(dir, 'skill.json')
  const original = {revision: 'b2898b6e-a245-4cb2-b735-73932363bde7', index: 0, steps: ['Keep me']}
  writeFileSync(file, JSON.stringify(original))
  const server = createApp(file).listen(0, '127.0.0.1')
  t.after(async () => {
    server.close()
    rmSync(dir, { recursive: true })
  })
  await once(server, 'listening')
  const url = 'http://127.0.0.1:' + server.address().port
  const read = async () => (await post('inspect')).json()
  const post = (action, revision) => fetch(url + '/skill/' + action, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({id, revision})
  })
  const request = (action, data) => fetch(url + '/skill/' + action, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data)
  })
  const call = async (name, args = {}) => {
    const response = name === 'list' ? await fetch(url + '/skills') : await request(name, args)
    assert.equal(response.status, 200)
    return response.json()
  }
  const [legacy] = await call('list')
  assert.equal(legacy.step, 1)
  assert.equal(legacy.steps, undefined)
  const draft = await call('create', { name: 'Review', steps: ['Review this'] })
  const { id, name } = draft
  assert.equal((await request('create', {name: 'review', steps: ['different']})).status, 400)
  assert.equal((await call('list')).length, 2)
  assert.equal((await request('save', {id, revision: draft.revision, steps: [{python:' '}]})).status, 400)
  const steps = ['First', {python: 'Count the words in notes.txt.'}, 'Summarize the result']
  const saved = await call('save', { id, revision: draft.revision, steps })
  assert.deepEqual((await read()).steps, steps)
  assert.equal((await post('export', draft.revision)).status, 400)
  const download = await post('export', saved.revision)
  assert.equal(download.headers.get('content-disposition'), 'attachment; filename=review.zip')
  const files = unzipSync(new Uint8Array(await download.arrayBuffer()))
  assert.equal(Object.keys(files).length, 4)
  const entry = strFromU8(files['review/SKILL.md'])
  assert.match(entry, /references\/step-1.md/)
  assert.doesNotMatch(entry, /First|Count the words|Summarize|localhost|mcp/i)
  const page = n => strFromU8(files['review/references/step-' + n + '.md'])
  assert.match(page(1), /First[^]*step-2.md/)
  assert.doesNotMatch(page(1), /Count the words/)
  assert.match(page(3), /Summarize the result/)
  assert.doesNotMatch(page(3), /step-4/)
  const first = await (await post('start', saved.revision)).json()
  assert.deepEqual(await call('inspect', {id}), { id, name, revision: first.revision, step: 1, mode: 'run', instruction: 'First' })
  const second = await call('complete', { id, revision: first.revision })
  assert.ok(page(2).startsWith(second.instruction))
  assert.match(second.instruction, /Write and run a Python program/)
  assert.ok(second.instruction.includes(steps[1].python))
  assert.ok(!second.instruction.includes(steps[2]))
  assert.equal((await post('complete', first.revision)).status, 400)
  assert.deepEqual(await read(), second)
  const third = await (await post('complete', second.revision)).json()
  assert.equal(third.instruction, steps[2])
  await post('complete', third.revision)
  assert.equal((await call('inspect', {id})).mode, 'done')
  assert.equal((await call('inspect', { id: legacy.id })).instruction, 'Keep me')
  const reopened = createApp(file).listen(0, '127.0.0.1')
  t.after(() => reopened.close())
  await once(reopened, 'listening')
  const items = await (await fetch('http://127.0.0.1:' + reopened.address().port + '/skills')).json()
  assert.deepEqual(items.map(item => item.mode), ['run', 'done'])
  assert.equal((await fetch(url + '/skills', {headers: {origin: 'https://example.org'}})).status, 403)
})

test('export keeps filenames inside one folder and quotes metadata', () => {
  const description = 'Use for reports: "daily"'
  const archive = exportSkill({name: '../My Report', description, steps: ['Summarize']})
  const files = unzipSync(archive.bytes)
  assert.deepEqual(Object.keys(files), ['my-report/SKILL.md', 'my-report/references/step-1.md'])
  assert.ok(strFromU8(files['my-report/SKILL.md']).includes(JSON.stringify(description)))
})
