import { test } from 'node:test'
import assert from 'node:assert/strict'
import { mkdtempSync, cpSync, rmSync, writeFileSync, readFileSync, existsSync, mkdirSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { once } from 'node:events'
import { createApp, buildSkill, libraryFile } from './server.js'

test('direct installation preserves existing skills and matches the step preview', async t => {
  const dir = mkdtempSync(join(tmpdir(), 'teddypath-'))
  const file = join(dir, 'skill.json')
  const original = {revision: 'b2898b6e-a245-4cb2-b735-73932363bde7', index: 0, steps: ['Keep me']}
  writeFileSync(file, JSON.stringify(original))
  const server = createApp(file, dir).listen(0, '127.0.0.1')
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
  const configure = await fetch(url + '/location', {
    method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({project:''})
  })
  assert.equal(configure.status, 204)
  assert.deepEqual(JSON.parse(readFileSync(join(dir, 'config.json'))), {type:'personal'})
  const {items:[legacy], root} = await call('list')
  assert.equal(legacy.step, 1)
  assert.equal(legacy.steps, undefined)
  const draft = await call('create', { name: 'Review', steps: ['Review this'] })
  const { id, name } = draft
  assert.equal((await request('create', {name: 'review', steps: ['different']})).status, 400)
  assert.equal((await call('list')).items.length, 2)
  assert.equal((await request('save', {id, revision: draft.revision, steps: [{python:' '}]})).status, 400)
  const steps = ['First', {python: 'Count the words in notes.txt.'}, 'Summarize the result']
  const saved = await call('save', { id, revision: draft.revision, steps })
  assert.deepEqual((await read()).steps, steps)
  const folder = join(root, 'review')
  const entry = readFileSync(join(folder, 'SKILL.md'), 'utf8')
  assert.match(entry, /references\/step-1.md/)
  assert.doesNotMatch(entry, /First|Count the words|Summarize|localhost|mcp/i)
  const page = n => readFileSync(join(folder, 'references', 'step-' + n + '.md'), 'utf8')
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
  const reopened = createApp(file, dir).listen(0, '127.0.0.1')
  t.after(() => reopened.close())
  await once(reopened, 'listening')
  const items = await (await fetch('http://127.0.0.1:' + reopened.address().port + '/skills')).json()
  assert.deepEqual(items.items.map(item => item.mode), ['run', 'done'])
  const project = join(dir, 'project')
  mkdirSync(project)
  const preview = await call('create', {project, preview:true, name:'Review', steps:['Draft']})
  assert.equal(existsSync(join(project, '.claude')), false)
  const published = await call('save', {...preview, steps:['First', 'Second']})
  const target = join(project, '.claude', 'skills', 'review')
  const updated = await call('save', {...published, steps:['Replacement']})
  assert.equal(existsSync(join(target, 'references', 'step-2.md')), false)
  assert.ok(page(1).startsWith('First'))
  writeFileSync(join(target, 'SKILL.md'), 'External edit')
  assert.equal((await request('save', updated)).status, 400)
  assert.equal(readFileSync(join(target, 'SKILL.md'), 'utf8'), 'External edit')
  const foreign = join(root, 'foreign')
  mkdirSync(foreign)
  writeFileSync(join(foreign, 'SKILL.md'), 'Keep this')
  mkdirSync(join(foreign, 'references'))
  writeFileSync(join(foreign, 'references', 'step-1.md'), 'Also has steps')
  assert.deepEqual((await call('list')).external, [])
  const shared = join(root, 'shared')
  cpSync(folder, shared, {recursive:true})
  assert.deepEqual((await call('list')).external, ['shared'])
  assert.equal((await (await fetch(url + '/skills?folder=shared')).json()).text, entry)
  assert.equal((await request('create', {name:'Foreign', steps:['Replace']})).status, 400)
  assert.equal((await fetch(url + '/skills?folder=foreign')).status, 400)
  assert.equal(readFileSync(join(foreign, 'SKILL.md'), 'utf8'), 'Keep this')
  assert.equal((await fetch(url + '/skills?folder=..')).status, 400)
  assert.equal((await fetch(url + '/skills', {headers: {origin: 'https://example.org'}})).status, 403)
})

test('generation keeps filenames inside one folder and quotes metadata', () => {
  const description = 'Use for reports: "daily"'
  const {slug, files} = buildSkill({name: '../My Report', description, steps: ['Summarize']})
  assert.equal(slug, 'my-report')
  assert.deepEqual(Object.keys(files), ['SKILL.md', 'references/step-1.md'])
  assert.ok(files['SKILL.md'].includes(JSON.stringify(description)))
})

test('first launch stays unconfigured until a valid location is saved', async t => {
  const dir = mkdtempSync(join(tmpdir(), 'work profile '))
  const custom = join(dir, 'Team tools')
  mkdirSync(custom)
  const choices = [null, custom]
  const server = createApp(join(dir, 'skill.json'), dir, undefined, () => choices.shift()).listen(0, '127.0.0.1')
  t.after(() => {
    server.close()
    rmSync(dir, {recursive: true, force: true})
  })
  await once(server, 'listening')
  const url = 'http://127.0.0.1:' + server.address().port
  const file = join(dir, 'config.json')
  const location = async () => (await fetch(url + '/location')).json()
  const choose = project => fetch(url + '/location', {
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({project})
  })
  assert.deepEqual(await location(), {saved:null})
  assert.equal((await fetch(url + '/skills')).status, 400)
  assert.equal((await choose(join(dir, 'missing'))).status, 400)
  assert.equal(existsSync(file), false)
  const pick = async () => (await (await fetch(url + '/choose-folder', {method:'POST'})).json()).path
  assert.equal(await pick(), null)
  assert.equal(existsSync(file), false)
  const project = 'folder:' + await pick()
  assert.equal(project, 'folder:' + custom)
  assert.equal((await choose(project)).status, 204)
  assert.deepEqual(JSON.parse(readFileSync(file)), {type:'folder',path:custom})
  assert.equal((await choose(join(dir, 'missing'))).status, 400)
  assert.deepEqual(await location(), {saved:project})
  const list = () => fetch(url + '/skills?' + new URLSearchParams({project}))
  assert.equal((await (await list()).json()).root, custom)
  const result = await fetch(url + '/skill/create', {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({project, name:'Work skill', steps:['Review the request']})
  })
  assert.equal(result.status, 200)
  assert.ok(existsSync(join(custom, 'work-skill', 'SKILL.md')))
  assert.equal(existsSync(join(custom, '.claude')), false)
  assert.equal(existsSync(join(dir, '.claude')), false)
  rmSync(custom, {recursive: true})
  assert.equal((await list()).status, 400)
  assert.equal(existsSync(custom), false)
  assert.equal((await fetch(url + '/skills')).status, 400)
  writeFileSync(file, '{broken')
  assert.equal((await location()).saved, null)
  assert.equal((await choose(dir)).status, 204)
  assert.deepEqual(JSON.parse(readFileSync(file)), {type:'project', path:dir})
})

test('two users have independent libraries, locations and session access', async t => {
  const dir = mkdtempSync(join(tmpdir(), 'profiles-'))
  const servers = []
  t.after(() => {
    for (const server of servers) server.close()
    rmSync(dir, {recursive: true, force: true})
  })
  async function launch(user, key) {
    const profile = join(dir, user)
    const server = createApp(libraryFile(profile), profile, key).listen(0, '127.0.0.1')
    servers.push(server)
    await once(server, 'listening')
    const url = 'http://127.0.0.1:' + server.address().port
    return (path, body, token = key) => fetch(url + path, {
      method: body ? 'POST' : 'GET',
      headers: {authorization: 'Bearer ' + token, 'content-type': 'application/json'},
      body: JSON.stringify(body)
    })
  }
  const first = await launch('first', 'first-session')
  const second = await launch('second', 'second-session')
  const project = join(dir, 'first')
  assert.equal((await first('/location', {project})).status, 204)
  const draft = {name:'Private draft', steps:['First step'], preview:true}
  assert.equal((await first('/skill/create', draft)).status, 200)
  assert.equal((await first('/skills', undefined, 'second-session')).status, 401)
  assert.equal((await second('/skill/create', draft, 'first-session')).status, 401)
  assert.equal((await second('/skills')).status, 400)
  assert.equal((await second('/skill/create', draft)).status, 400)
  assert.equal((await (await second('/location')).json()).saved, null)
  const restarted = await launch('first', 'fresh-session')
  assert.equal((await (await restarted('/location')).json()).saved, project)
  assert.equal((await (await restarted('/skills')).json()).items.length, 1)
  assert.equal((await restarted('/location', undefined, 'first-session')).status, 401)
})
