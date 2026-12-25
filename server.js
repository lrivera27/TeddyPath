import express from 'express'
import { readFileSync, writeFileSync, renameSync, existsSync } from 'node:fs'
import { randomUUID } from 'node:crypto'
import { fileURLToPath } from 'node:url'
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js'
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js'
import { z } from 'zod'

const steps = z.array(z.string().trim().min(1).max(4000)).min(1).max(50)
const revision = z.string().uuid()

export function createApp(file) {
  let state = existsSync(file) ? JSON.parse(readFileSync(file, 'utf8')) : {
    revision: randomUUID(), index: null,
    steps: ['Ask me who the skill is for.', 'Suggest a name for the skill based on my answer.']
  }

  function view() {
    const { revision, steps, index } = state
    if (index === null) return { revision, mode: 'edit', steps }
    if (index === steps.length) return { revision, mode: 'done' }
    return { revision, mode: 'run', step: index + 1, instruction: steps[index] }
  }

  function change(expected, patch) {
    if (expected !== state.revision) throw Error('Skill changed. Read it again.')
    const next = { ...state, ...patch, revision: randomUUID() }
    writeFileSync(file + '.tmp', JSON.stringify(next, null, 2))
    renameSync(file + '.tmp', file)
    state = next
    return view()
  }

  const actions = {
    inspect: ['Read the draft or the current instruction.', {}, view],
    save: ['Replace the draft with ordered instructions.', { revision, steps }, input => {
      if (state.index !== null) throw Error('Return to edit mode first.')
      return change(input.revision, { steps: input.steps })
    }],
    start: ['Begin the saved skill.', { revision }, input => {
      if (state.index !== null) throw Error('Already started.')
      return change(input.revision, { index: 0 })
    }],
    complete: ['After doing the current step, return the next instruction or done.', { revision }, input => {
      if (view().mode !== 'run') throw Error('No active step.')
      return change(input.revision, { index: state.index + 1 })
    }]
  }

  const app = express()
  app.use((req, res, next) => {
    const host = '127.0.0.1:' + req.socket.localPort
    if (req.headers.host !== host || (req.headers.origin && req.headers.origin !== 'http://' + host)) {
      return res.sendStatus(403)
    }
    res.set('Cache-Control', 'no-store')
    next()
  })
  app.use(express.json({ limit: '1mb' }))
  app.get('/', (_, res) => res.sendFile(fileURLToPath(new URL('index.html', import.meta.url))))
  app.get('/skill', (_, res) => res.json(view()))
  app.post('/skill/:action', (req, res) => {
    try {
      if (!req.is('application/json')) return res.sendStatus(415)
      if (req.params.action === 'edit') return res.json(change(req.body.revision, { index: null }))
      if (!Object.hasOwn(actions, req.params.action)) return res.sendStatus(404)
      const [, schema, run] = actions[req.params.action]
      res.json(run(z.object(schema).parse(req.body)))
    } catch (error) {
      res.status(400).json({ error: error.message })
    }
  })

  app.post('/mcp', async (req, res) => {
    const server = new McpServer({ name: 'teddypath', version: '0.1.0' })
    for (const [name, [description, inputSchema, run]] of Object.entries(actions)) {
      server.registerTool(name, { description, inputSchema }, input => ({
        content: [{ type: 'text', text: JSON.stringify(run(input)) }]
      }))
    }
    const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined, enableJsonResponse: true })
    res.on('close', () => server.close())
    await server.connect(transport)
    await transport.handleRequest(req, res, req.body)
  })
  app.all('/mcp', (_, res) => res.sendStatus(405))
  return app
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const file = fileURLToPath(new URL('skill.json', import.meta.url))
  createApp(file).listen(47831, '127.0.0.1', () => console.log('TeddyPath http://127.0.0.1:47831'))
}
