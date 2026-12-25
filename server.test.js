import { test } from 'node:test'
import assert from 'node:assert/strict'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { once } from 'node:events'
import { Client } from '@modelcontextprotocol/sdk/client/index.js'
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js'
import { createApp } from './server.js'

test('the browser and MCP share a draft and advance one step at a time', async t => {
  const dir = mkdtempSync(join(tmpdir(), 'teddypath-'))
  const file = join(dir, 'skill.json')
  const server = createApp(file).listen(0, '127.0.0.1')
  const client = new Client({ name: 'test', version: '1' })
  t.after(async () => {
    await client.close()
    server.close()
    rmSync(dir, { recursive: true })
  })
  await once(server, 'listening')
  const url = 'http://127.0.0.1:' + server.address().port
  const read = async () => (await fetch(url + '/skill')).json()
  const post = (action, revision) => fetch(url + '/skill/' + action, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({revision})
  })
  await client.connect(new StreamableHTTPClientTransport(new URL(url + '/mcp')))
  const call = async (name, args = {}) => {
    const result = await client.callTool({ name, arguments: args })
    assert.ok(!result.isError, result.content[0].text)
    return JSON.parse(result.content[0].text)
  }
  const draft = await call('inspect')
  const steps = ['First', 'Hidden until complete']
  const saved = await call('save', { revision: draft.revision, steps })
  assert.deepEqual((await read()).steps, steps)
  const first = await (await post('start', saved.revision)).json()
  assert.deepEqual(await call('inspect'), { revision: first.revision, step: 1, mode: 'run', instruction: 'First' })
  const second = await call('complete', { revision: first.revision })
  assert.equal(second.instruction, steps[1])
  assert.equal((await post('complete', first.revision)).status, 400)
  assert.deepEqual(await read(), second)
  await post('complete', second.revision)
  assert.equal((await call('inspect')).mode, 'done')
  assert.equal((await fetch(url + '/skill', {headers: {origin: 'https://example.org'}})).status, 403)
})
