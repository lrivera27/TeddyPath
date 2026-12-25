import { test } from 'node:test'
import assert from 'node:assert/strict'
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { once } from 'node:events'
import { Client } from '@modelcontextprotocol/sdk/client/index.js'
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js'
import { createApp } from './server.js'

test('the browser and MCP share a draft and advance one step at a time', async t => {
  const dir = mkdtempSync(join(tmpdir(), 'teddypath-'))
  const file = join(dir, 'skill.json')
  const original = {revision: 'b2898b6e-a245-4cb2-b735-73932363bde7', index: 0, steps: ['Keep me']}
  writeFileSync(file, JSON.stringify(original))
  const server = createApp(file).listen(0, '127.0.0.1')
  const client = new Client({ name: 'test', version: '1' })
  t.after(async () => {
    await client.close()
    server.close()
    rmSync(dir, { recursive: true })
  })
  await once(server, 'listening')
  const url = 'http://127.0.0.1:' + server.address().port
  const read = async () => (await post('inspect')).json()
  const post = (action, revision) => fetch(url + '/skill/' + action, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({id, revision})
  })
  await client.connect(new StreamableHTTPClientTransport(new URL(url + '/mcp')))
  const call = async (name, args = {}) => {
    const result = await client.callTool({ name, arguments: args })
    assert.ok(!result.isError, result.content[0].text)
    return JSON.parse(result.content[0].text)
  }
  const [legacy] = await call('list')
  assert.equal(legacy.step, 1)
  assert.equal(legacy.steps, undefined)
  const draft = await call('create', { name: 'Review', steps: ['Review this'] })
  const { id, name } = draft
  const duplicate = await client.callTool({name: 'create', arguments: {name: 'review', steps: ['different']}})
  assert.equal(duplicate.isError, true)
  assert.equal((await call('list')).length, 2)
  const invalid = await client.callTool({name: 'save', arguments: {
    id, revision: draft.revision, steps: [{python: '   '}]
  }})
  assert.equal(invalid.isError, true)
  const steps = ['First', {python: 'Count the words in notes.txt.'}, 'Summarize the result']
  const saved = await call('save', { id, revision: draft.revision, steps })
  assert.deepEqual((await read()).steps, steps)
  const first = await (await post('start', saved.revision)).json()
  assert.deepEqual(await call('inspect', {id}), { id, name, revision: first.revision, step: 1, mode: 'run', instruction: 'First' })
  const second = await call('complete', { id, revision: first.revision })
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
