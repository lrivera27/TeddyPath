import express from 'express'
import { readFileSync, writeFileSync, renameSync, existsSync } from 'node:fs'
import { randomUUID } from 'node:crypto'
import { fileURLToPath } from 'node:url'
import { zipSync, strToU8 } from 'fflate'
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

export function exportSkill({ name, description, steps }) {
  const slug = name.normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase()
    .replace(/[^a-z0-9]+/g, '-').slice(0, 64).replace(/^-|-$/g, '')
  if (!slug || /^(con|prn|aux|nul|com\d|lpt\d)$/.test(slug)) {
    throw Error('Use a skill name containing a non-reserved English word or number.')
  }
  const purpose = description || 'Use when the user asks for the ' + slug + ' skill.'
  const files = {}
  const entry = [
    '---',
    'name: ' + JSON.stringify(slug),
    'description: ' + JSON.stringify(purpose),
    '---',
    '',
    'Read [step 1](references/step-1.md) and follow it.',
    'Open only the current step. Wait for required answers and resolve failures before following the next link.',
    'Resolve each link relative to the file containing it.'
  ]
  files[slug + '/SKILL.md'] = strToU8(entry.join('\n') + '\n')
  steps.forEach((step, i) => {
    const next = i + 2
    const transition = next <= steps.length
      ? 'When complete, open [step ' + next + '](step-' + next + '.md).'
      : 'This is the final step.'
    files[slug + '/references/step-' + (i + 1) + '.md'] =
      strToU8(instructionFor(step) + '\n\n---\n\n' + transition + '\n')
  })
  return { filename: slug + '.zip', bytes: Buffer.from(zipSync(files)) }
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

  const description = z.string().trim().max(1024).regex(/^[^<>]*$/).optional()

  function find(id) {
    const skill = skills.find(item => item.id === id)
    if (!skill) throw Error('Skill not found.')
    return skill
  }

  function view({ id, name, description, revision, steps, index }) {
    const header = { id, name, revision }
    if (index === null) return { ...header, mode: 'edit', description, steps }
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
    create: [{ name, description, steps }, input => {
      const skill = { ...input, id: randomUUID(), revision: randomUUID(), index: null }
      return persist([...skills, skill], skill)
    }],
    inspect: [{ id }, input => view(find(input.id))],
    save: [{ id, revision, name: name.optional(), description, steps }, input => {
      const skill = find(input.id)
      if (skill.index !== null) throw Error('Return to edit mode first.')
      return change(input, { steps: input.steps, description: input.description ?? skill.description, name: input.name ?? skill.name })
    }],
    start: [{ id, revision }, input => {
      if (find(input.id).index !== null) throw Error('Already started.')
      return change(input, { index: 0 })
    }],
    complete: [{ id, revision }, input => {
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
      if (req.params.action === 'export') {
        const skill = find(req.body.id)
        if (skill.revision !== req.body.revision) throw Error('Skill changed. Reload before exporting.')
        const archive = exportSkill(skill)
        return res.attachment(archive.filename).send(archive.bytes)
      }
      if (req.params.action === 'edit') return res.json(change(req.body, { index: null }))
      if (!Object.hasOwn(actions, req.params.action)) return res.sendStatus(404)
      const [schema, run] = actions[req.params.action]
      res.json(run(z.object(schema).parse(req.body)))
    } catch (error) {
      res.status(400).json({ error: error.message })
    }
  })

  return app
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const file = fileURLToPath(new URL('skill.json', import.meta.url))
  createApp(file).listen(47831, '127.0.0.1', () => console.log('TeddyPath http://127.0.0.1:47831'))
}
