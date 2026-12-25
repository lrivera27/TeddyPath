import { chooseFolder } from './picker.js'
import express from 'express'
import { readFileSync, writeFileSync, renameSync, existsSync, mkdirSync } from 'node:fs'
import { randomUUID } from 'node:crypto'
import { spawn } from 'node:child_process'
import { dirname, resolve } from 'node:path'
import { homedir } from 'node:os'
import { fileURLToPath } from 'node:url'
import { locationKey, skillsFolder, discover, readInstalled, install } from './folders.js'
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

export function buildSkill({ name, description, steps }) {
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
  files['SKILL.md'] = entry.join('\n') + '\n'
  steps.forEach((step, i) => {
    const next = i + 2
    const transition = next <= steps.length
      ? 'When complete, open [step ' + next + '](step-' + next + '.md).'
      : 'This is the final step.'
    files['references/step-' + (i + 1) + '.md'] =
      instructionFor(step) + '\n\n---\n\n' + transition + '\n'
  })
  return { slug, files }
}

const revision = z.string().uuid()

export function libraryFile(profile = process.env.LOCALAPPDATA || resolve(homedir(), '.local', 'share')) {
  const directory = resolve(profile, 'TeddyPath')
  mkdirSync(directory, { recursive: true, mode: 0o700 })
  return resolve(directory, 'skill.json')
}

export function createApp(file, personal = '', session, pick = chooseFolder) {
  let snapshot = existsSync(file) ? readFileSync(file, 'utf8') : null
  const saved = snapshot !== null ? JSON.parse(snapshot) : {skills: []}
  // The first prototype stored a single unnamed skill.
  let skills = saved.skills ?? [{ ...saved, id: saved.revision, name: 'Name a skill' }]
  const id = z.string().uuid()
  const name = z.string().trim().min(1).max(80)

  const description = z.string().trim().max(1024).regex(/^[^<>]*$/).optional()

  const configFile = resolve(dirname(file), 'config.json')
  const config = z.discriminatedUnion('type', [
    z.object({type: z.literal('personal')}),
    z.object({type: z.literal('folder'), path: z.string().trim().min(1)}),
    z.object({type: z.literal('project'), path: z.string().trim().min(1)})
  ])

  function savedLocation() {
    if (!existsSync(configFile)) return null
    const value = config.parse(JSON.parse(readFileSync(configFile, 'utf8')))
    if (value.type === 'personal') return ''
    return value.type === 'folder' ? 'folder:' + value.path : value.path
  }

  const project = z.string().optional().transform(value => {
    const selected = value ?? savedLocation()
    if (selected === null) throw Error('Choose a skills location first.')
    return locationKey(selected, personal)
  })
  const preview = z.boolean().default(false)
  const rootFor = skill => skillsFolder(skill.project || personal)

  function find(id) {
    const skill = skills.find(item => item.id === id)
    if (!skill) throw Error('Skill not found.')
    return skill
  }

  function view({ id, name, description, revision, steps, index, project, installed }) {
    const header = { id, name, revision }
    if (index === null) return { ...header, mode: 'edit', description, steps, project, installed: installed?.slug }
    if (index === steps.length) return { ...header, mode: 'done' }
    return { ...header, mode: 'run', step: index + 1, instruction: instructionFor(steps[index]) }
  }

  function list(project) {
    const root = rootFor({project})
    const folders = new Set(discover(root))
    const items = skills.filter(skill => (skill.project || '') === project).map(skill => {
      const installed = skill.installed && folders.delete(skill.installed.slug)
      const pending = installed && (skill.description !== skill.installed.description ||
        JSON.stringify(skill.steps) !== JSON.stringify(skill.installed.steps))
      return {
        id: skill.id, name: skill.name, count: skill.steps.length,
        mode: view(skill).mode, step: view(skill).step, installed: Boolean(installed), pending
      }
    })
    return { root, items, external: [...folders] }
  }

  function persist(next, updated, publish = false) {
    if (next.some(s => (s.project || '') === (updated.project || '') && s.id !== updated.id && s.name.toLowerCase() === updated.name.toLowerCase())) {
      throw Error('Choose a different skill name.')
    }
    function commit() {
      const current = existsSync(file) ? readFileSync(file, 'utf8') : null
      if (current !== snapshot) throw Error('Your library changed in another session. Reopen TeddyPath before saving.')
      const nextSnapshot = JSON.stringify({ skills: next }, null, 2)
      const temp = file + '.' + randomUUID() + '.tmp'
      writeFileSync(temp, nextSnapshot, {flag: 'wx', mode: 0o600})
      renameSync(temp, file)
      snapshot = nextSnapshot
      skills = next
      return view(updated)
    }
    if (!publish) return commit()
    const { name, description, steps } = updated
    const output = buildSkill(updated)
    const previous = updated.installed
    if (previous && previous.slug !== output.slug) throw Error('Create a new skill to change its folder name.')
    updated.installed = { name, description, steps, slug: output.slug }
    return install(rootFor(updated), output, previous && buildSkill(previous), commit)
  }

  function change(input, patch, publish = false) {
    const current = find(input.id)
    if (input.revision !== current.revision) throw Error('Skill changed. Read it again.')
    const updated = { ...current, ...patch, revision: randomUUID() }
    return persist(skills.map(s => s === current ? updated : s), updated, publish)
  }

  const actions = {
    create: [{ name, description, steps, project, preview }, ({preview, ...input}) => {
      rootFor(input)
      const skill = { ...input, id: randomUUID(), revision: randomUUID(), index: null }
      return persist([...skills, skill], skill, !preview)
    }],
    inspect: [{ id }, input => view(find(input.id))],
    save: [{ id, revision, name: name.optional(), description, steps, preview }, input => {
      const skill = find(input.id)
      if (skill.index !== null) throw Error('Return to edit mode first.')
      return change(input, { steps: input.steps, description: input.description ?? skill.description, name: input.name ?? skill.name }, !input.preview)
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
  app.get('/', (_, res) => res.sendFile(fileURLToPath(new URL('index.html', import.meta.url))))
  app.use((req, res, next) => {
    if (session && req.headers.authorization !== 'Bearer ' + session) return res.sendStatus(401)
    next()
  })
  app.use(express.json({ limit: '1mb' }))
  app.get('/location', (_, res) => {
    try {
      res.json({saved: savedLocation()})
    } catch {
      res.json({saved: null, error: 'Cannot read config.json. Choose a location to replace it.'})
    }
  })
  let choosing = false
  app.post('/choose-folder', async (_, res) => {
    if (choosing) return res.status(409).json({error: 'The folder dialog is already open.'})
    choosing = true
    try {
      res.json({path: await pick()})
    } catch {
      res.status(500).json({error: 'Could not open the system folder dialog.'})
    } finally {
      choosing = false
    }
  })
  app.post('/location', (req, res) => {
    try {
      const selected = z.string().parse(req.body.project)
      const key = project.parse(selected)
      discover(rootFor({project: key}))
      let value = {type: 'personal'}
      if (selected.startsWith('folder:')) value = {type: 'folder', path: selected.slice(7)}
      else if (selected) value = {type: 'project', path: selected}
      const temp = configFile + '.' + randomUUID() + '.tmp'
      writeFileSync(temp, JSON.stringify(config.parse(value), null, 2) + '\n', {mode: 0o600, flag: 'wx'})
      renameSync(temp, configFile)
      res.sendStatus(204)
    } catch (error) {
      res.status(400).json({error: error.message})
    }
  })
  app.get('/skills', (req, res) => {
    try {
      const selected = project.parse(req.query.project)
      if (req.query.folder) {
        const root = rootFor({project: selected})
        return res.json({ text: readInstalled(root, req.query.folder) })
      }
      res.json(list(selected))
    } catch (error) {
      res.status(400).json({error: error.message})
    }
  })
  app.post('/skill/:action', (req, res) => {
    try {
      if (!req.is('application/json')) return res.sendStatus(415)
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
  const session = randomUUID()
  const app = createApp(libraryFile(), '', session)
  const server = app.listen(0, '127.0.0.1', () => {
    const url = 'http://127.0.0.1:' + server.address().port + '/#' + session
    console.log('Open this private TeddyPath link in your browser. Keep this window open.')
    console.log(url)
    if (process.platform === 'win32' && process.argv.includes('--open')) {
      const browser = spawn('explorer.exe', [url], { windowsHide: true, stdio: 'ignore' })
      browser.on('error', () => console.log('Open the link above manually.'))
    }
  })
}
