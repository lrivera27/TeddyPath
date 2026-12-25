import express from 'express'
import { readFileSync, writeFileSync, renameSync, existsSync } from 'node:fs'
import { randomUUID } from 'node:crypto'
import { fileURLToPath } from 'node:url'
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js'
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js'
import { z } from 'zod'

const text = z.string().trim().min(1).max(4000)
const pythonStep = z.object({
  python: text.describe('Describe what the agent should write and run in Python.')
}).strict()
const steps = z.array(z.union([text, pythonStep])).min(1).max(50)

function instructionFor(step) {
  if (typeof step === 'string') return step
  return [
    'Write and run a Python program for this task:',
    step.python,
    'Report the result. If you cannot run it or it fails, explain why and leave this step open.'
  ].join('\n\n')
}
const revision = z.string().uuid()

export function createApp(file) {
  const saved = existsSync(file) ? JSON.parse(readFileSync(file, 'utf8')) : {
    revision: randomUUID(), index: null,
    steps: ['Ask me who the skill is for.', 'Suggest a name for the skill based on my answer.']
  }
  // The first prototype stored a single unnamed skill.
  let skills = saved.skills ?? [{ ...saved, id: saved.revision, name: 'Name a skill' }]
  const id = z.string().uuid()
  const name = z.string().trim().min(1).max(80)

  function find(id) {
    const skill = skills.find(item => item.id === id)
    if (!skill) throw Error('Skill not found.')
    return skill
  }

  function view({ id, name, revision, steps, index }) {
    const header = { id, name, revision }
    if (index === null) return { ...header, mode: 'edit', steps }
    if (index === steps.length) return { ...header, mode: 'done' }
    return { ...header, mode: 'run', step: index + 1, instruction: instructionFor(steps[index]) }
  }

  function list() {
    return skills.map(skill => ({
      id: skill.id, name: skill.name, count: skill.steps.length,
      mode: view(skill).mode, step: view(skill).step
    }))
  }

  function persist(next, updated) {
    if (next.some(s => s.id !== updated.id && s.name.toLowerCase() === updated.name.toLowerCase())) {
      throw Error('Choose a different skill name.')
    }
    writeFileSync(file + '.tmp', JSON.stringify({ skills: next }, null, 2))
    renameSync(file + '.tmp', file)
    skills = next
    return view(updated)
  }

  function change(input, patch) {
    const current = find(input.id)
    if (input.revision !== current.revision) throw Error('Skill changed. Read it again.')
    const updated = { ...current, ...patch, revision: randomUUID() }
    return persist(skills.map(s => s === current ? updated : s), updated)
  }

  const actions = {
    list: ['List saved skills and progress without instructions.', {}, list],
    create: ['Create a named skill.', { name, steps }, input => {
      const skill = { ...input, id: randomUUID(), revision: randomUUID(), index: null }
      return persist([...skills, skill], skill)
    }],
    inspect: ['Read a draft or current instruction by skill ID.', { id }, input => view(find(input.id))],
    save: ['Update a draft.', { id, revision, name: name.optional(), steps }, input => {
      const skill = find(input.id)
      if (skill.index !== null) throw Error('Return to edit mode first.')
      return change(input, { steps: input.steps, name: input.name ?? skill.name })
    }],
    start: ['Begin the saved skill.', { id, revision }, input => {
      if (find(input.id).index !== null) throw Error('Already started.')
      return change(input, { index: 0 })
    }],
    complete: ['After doing the current step, return the next instruction or done.', { id, revision }, input => {
      const skill = find(input.id)
      if (view(skill).mode !== 'run') throw Error('No active step.')
      return change(input, { index: skill.index + 1 })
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
  app.get('/skills', (_, res) => res.json(list()))
  app.post('/skill/:action', (req, res) => {
    try {
      if (!req.is('application/json')) return res.sendStatus(415)
      if (req.params.action === 'edit') return res.json(change(req.body, { index: null }))
      if (!Object.hasOwn(actions, req.params.action)) return res.sendStatus(404)
      const [, schema, run] = actions[req.params.action]
      res.json(run(z.object(schema).parse(req.body)))
    } catch (error) {
      res.status(400).json({ error: error.message })
    }
  })

  app.post('/mcp', async (req, res) => {
    const server = new McpServer({ name: 'teddypath', version: '0.2.0' })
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
