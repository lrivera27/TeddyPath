const id = name => document.getElementById(name)
const paths = {
  flask:'M9 3h6m-5 0v7l-6 9a1.4 1.4 0 0 0 1.2 2h13.6a1.4 1.4 0 0 0 1.2-2l-6-9V3M8 14h8',
  play:'M6 4v16l14-8z',
  sidebar:'M3 4h18v16H3zM10 4v16', left:'m15 6-6 6 6 6',
  search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6',
  wrap:'M3 5h18M3 11h14a4 4 0 0 1 0 8h-4m3-3-3 3 3 3M3 17h4',
  update:'M20 10a8 8 0 0 0-14-4L3 9m0-6v6h6M4 14a8 8 0 0 0 14 4l3-3m0 6v-6h-6',
  history:'M3 11a9 9 0 1 1 2.6 7.4M3 5v6h6M12 7v5l3 2',
  moon:'M21 14A9 9 0 0 1 10 3a9 9 0 1 0 11 11Z',
  sun:'M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0ZM12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5',
  loop: 'M4 10V8a3 3 0 0 1 3-3h13l-3-3m3 3-3 3M20 14v2a3 3 0 0 1-3 3H4l3 3m-3-3 3-3',
  line: 'M5 6a2 2 0 1 1-4 0 2 2 0 0 1 4 0ZM5 6h4c6 0 0 12 6 12h4m0 0a2 2 0 1 0 4 0 2 2 0 0 0-4 0Z',
  grid: 'M4 4h6v6H4z M14 4h6v6h-6z M4 14h6v6H4z M14 14h6v6h-6z',
  folder: 'M3 7V5a1 1 0 0 1 1-1h5l2 3h9a1 1 0 0 1 1 1v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z M3 10h18',
  agent: 'M10 3c1.4 7 2 7.6 9 9-7 1.4-7.6 2-9 9-1.4-7-2-7.6-9-9 7-1.4 7.6-2 9-9Z M19 2v6m-3-3h6',
  script: 'm7 6-5 6 5 6m10-12 5 6-5 6M14 4l-4 16',
  tool: 'M21 6.5a6 6 0 0 1-7.8 7.7l-6.4 6.4a2.4 2.4 0 1 1-3.4-3.4l6.4-6.4A6 6 0 0 1 17.5 3L14 6.5l.6 2.9 2.9.6L21 6.5Z',
  python: 'M4 20l-1-1L15 7l2 2L5 21z M12 10l2 2M7 2v6M4 5h6M19 13v6m-3-3h6M19 2v3m-1.5-1.5h3',
  eye: 'M2 12C7 2 17 2 22 12 17 22 7 22 2 12Z M15.3 12a3.3 3.3 0 1 1-6.6 0 3.3 3.3 0 1 1 6.6 0',
  save: 'M5 3h11l5 5v11q0 2-2 2H5q-2 0-2-2V5q0-2 2-2ZM8 3v6h8V3M7 21v-8h10v8',
  draft: 'M12 4H5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h13a2 2 0 0 0 2-2v-7M10 14l-1 4 4-1 9-10-3-3z',
  export: 'M12 15V3m-4 4 4-4 4 4M4 13v6a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-6',
  import: 'M12 3v12m-4-4 4 4 4-4M4 13v6a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-6',
  right: 'm9 6 6 6-6 6', down: 'm6 9 6 6 6-6', up:'m6 15 6-6 6 6',
  back: 'M21 12H4m7-7-7 7 7 7', arrow: 'M3 12h17m-7-7 7 7-7 7',
  plus: 'M12 4v16M4 12h16', minus: 'M4 12h16', close: 'M5 5l14 14M5 19 19 5',
  check: 'm5 12 5 5L20 6', ok: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM7.5 12l3 3 6-6',
  fit: 'M3 9V4h5M16 4h5v5M3 15v5h5m8 0h5v-5M8 9h8v6H8z',
  expand: 'M3 9V3h6m6 0h6v6M3 15v6h6m6 0h6v-6',
  shield: 'M12 2c2 2 6 3 9 4v5q0 7-9 11-9-4-9-11V6q6-1 9-4ZM8 12l3 3 5-6',
  cursor: 'm4 3 16 10-7 1 4 7-3.5 1-4-7-4 5Z',
  hand: 'M7.5 12V5a1.7 1.7 0 0 1 3.4 0v5-7a1.7 1.7 0 0 1 3.4 0v7-5a1.7 1.7 0 0 1 3.4 0v7-4a1.7 1.7 0 0 1 3.4 0v7c0 5-3.5 7-7.5 7-3.7 0-5.3-1.3-7.4-4L2 12c-1.2-2 1-4 2.8-2L7.5 13Z',
  file: 'M14 2H6a2 2 0 0 0-2 2v16q0 2 2 2h12q2 0 2-2V8ZM14 2v6h6M8 12h8M8 16h6',
  files: 'M8 2h9l4 4v12H8z M4 6v16h13 M12 9h5m-5 4h5',
  panel: 'M3 4h18v16H3zM14 4v16', lock:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3',
  trash: 'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15m-8 4v7m4-7v7',
  arrange: 'M3 3h7v6H3zM14 15h7v6h-7z M10 6h6q2 0 2 2v7M3 15h7v6H3zM10 18h4',
  incoming: 'M2 12h13m-5-5 5 5-5 5M19 5v14', outgoing: 'M5 5v14M9 12h13m-5-5 5 5-5 5',
  grip: 'M6 9h.1M12 9h.1M18 9h.1M6 15h.1M12 15h.1M18 15h.1',
  help: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM9 9a3 3 0 1 1 4.5 2.6Q12 12.5 12 14M12 17h.01',
  alert: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM12 7v6m0 4h.01'
}
const kinds = {
  section: {label: 'Section', icon: 'folder'},
  instruction: {label: 'Instruction', icon: 'agent'},
  python: {label: 'Python task', icon: 'python'},
  script: {label: 'Python script', icon: 'script'}
}

function el(tag, className = '', text = '') {
  const element = document.createElement(tag)
  element.className = className
  element.textContent = text
  return element
}

function svg(tag, attrs) {
  const element = document.createElementNS('http://www.w3.org/2000/svg', tag)
  for (const [name,value] of Object.entries(attrs)) element.setAttribute(name, value)
  return element
}

function icon(name) {
  const image = svg('svg', {viewBox:'0 0 24 24',class:'icon','aria-hidden':'true'})
  image.append(svg('path', {d:paths[name]}))
  return image
}

function labeled(className, name, text) {
  const element = el('span', className, text)
  element.prepend(icon(name))
  return element
}

function kindLabel(kind) {
  const label = el('span', 'kind ' + kind)
  label.append(labeled('emblem', kinds[kind].icon, ''), kinds[kind].label)
  return label
}

function onClick(name, fn) { id(name).onclick = fn }
document.querySelectorAll('[data-icon]').forEach(node => node.prepend(icon(node.dataset.icon)))
document.querySelectorAll('[data-dismiss]').forEach(button => {
  button.onclick = () => button.closest('dialog').close()
})

const [sessionToken, resumeSkill] = location.hash.slice(1).split('/')
const token = sessionToken || sessionStorage.getItem('session')
if (location.hash) {
  sessionStorage.setItem('session', token)
  history.replaceState(null, '', location.pathname)
}
let library, project, state, plan
let busy = false, dirty = false, selected = -1, checking = 0, showErrors = false
let layoutSave = Promise.resolve(), pendingLayout = 0, messageTimer, validationTimer
const board = new Board(chooseCard, persistLayout)

async function api(path, data, keepalive = false) {
  const headers = {Authorization:'Bearer ' + token, 'Content-Type':'application/json'}
  let response
  try {
    response = await fetch(path, {method:data ? 'POST' : 'GET', headers, body:JSON.stringify(data), keepalive})
  } catch {
    throw Error('Cannot reach the local session. Keep your edits and reopen TeddyPath.')
  }
  if (response.status === 401) throw Error('Open the private link from your TeddyPath launcher.')
  const result = await response.json()
  if (!response.ok) throw Error(result.error || 'The request could not be completed.')
  return result
}
const send = (action, data) => api('/skill/' + action, data)
const identity = () => ({id:state.id, revision:state.revision})

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme
  const dark = theme === 'dark'
  id('theme').replaceChildren(icon(dark ? 'sun' : 'moon'))
  id('theme').title = dark ? 'Switch to light mode' : 'Switch to dark mode'
  id('theme').setAttribute('aria-pressed', dark)
}
applyTheme(document.documentElement.dataset.theme)
onClick('theme', async () => {
  const previous = document.documentElement.dataset.theme
  const theme = previous === 'dark' ? 'light' : 'dark'
  id('theme').disabled = true
  applyTheme(theme)
  try {
    await api('/theme', {theme})
  } catch (error) {
    applyTheme(previous)
    notify(error.message, true)
  } finally {
    id('theme').disabled = false
  }
})

function notify(text = '', error = false) {
  clearTimeout(messageTimer)
  id('message').hidden = !text
  id('message').classList.toggle('error', error)
  id('message').querySelector('span').textContent = text
  if (text && !error) messageTimer = setTimeout(() => notify(), 4800)
}
id('message').querySelector('button').onclick = () => notify()

async function perform(action) {
  if (busy) return
  busy = true
  notify()
  try {
    await layoutSave
    await action()
  } catch (error) {
    notify(error.message, true)
  } finally {
    busy = false
  }
}

function page(name) {
  document.body.dataset.page = name
  document.querySelectorAll('main').forEach(panel => { panel.hidden = panel.id !== name })
  id(name).scrollTop = 0
  id('name-crumb').textContent = state?.name || 'Untitled skill'
  id('name-crumb').disabled = name !== 'editor'
  id('section-crumb').disabled = name !== 'editor'
  id('section-path').hidden = true
  document.title = (state?.name ? state.name + ' · ' : '') + 'TeddyPath'
  clearTimeout(validationTimer)
  ++checking
}

function pathDialog(heading, message) {
  const dialog = id('folder-dialog')
  id('folder-heading').textContent = heading
  id('folder-message').textContent = message
  id('folder-path').value = ''
  dialog.returnValue = ''
  dialog.showModal()
  return new Promise(resolve => {
    dialog.onclose = () => resolve(dialog.returnValue === 'choose' ? id('folder-path').value.trim() : null)
  })
}

async function chooseFolder({exportCopy = false, auto = false} = {}) {
  try {
    return (await api('/choose-folder', {export:exportCopy})).path
  } catch (error) {
    if (auto) {
      id('setup-note').textContent = error.message + ' You can also enter the folder path.'
      return null
    }
    return pathDialog(exportCopy ? 'Export a copy' : 'Choose folder', error.message)
  }
}

function browse(selected, folder) {
  const params = new URLSearchParams({project:selected})
  if (folder) params.set('folder', folder)
  return api('/skills?' + params)
}

async function switchFolder(path) {
  if (!path) return
  const selected = 'folder:' + path
  const data = await browse(selected)
  await api('/location', {project:selected})
  project = selected
  showLibrary(data)
}

async function initialize() {
  const {saved, error} = await api('/location')
  if (error) id('setup-note').textContent = error
  if (saved !== null) {
    try {
      project = saved
      showLibrary(await browse(saved))
      const previous = library.items.find(item => item.id === resumeSkill)
      if (previous) openSkill(await send('inspect', {id:previous.id}))
      return
    } catch {
      id('setup-note').textContent = 'Your previous folder is unavailable. Choose another local folder.'
    }
  }
  await switchFolder(await chooseFolder({auto:true}))
}

function stepPreviewIcons(types, count) {
  if (!count) return labeled('emblem', 'lock', '')
  const strip = el('span', 'step-strip')
  for (const type of types) {
    const badge = labeled('emblem ' + type, kinds[type].icon, '')
    badge.title = kinds[type].label
    strip.append(badge)
  }
  if (count > types.length) strip.append(el('span', 'more-steps', '+' + (count - types.length)))
  return strip
}

function libraryItem(name, description, status, count, action, types = [], testCount = 0) {
  const item = el('button', 'library-item')
  item.dataset.search = (name + ' ' + description).toLocaleLowerCase()
  const top = el('span', 'row split-row')
  const tag = status === 'Saved' ? 'saved' : status.startsWith('Draft') ? 'draft' : ''
  top.append(stepPreviewIcons(types, count), el('span', 'tag ' + tag, status))
  const bottom = el('span', 'path', count ? stepCount(count) : 'SKILL.md')
  if (testCount) bottom.append(el('span', '', '· ' + testCount + (testCount === 1 ? ' test' : ' tests')))
  if (testCount === null) bottom.append(el('span', '', '· Suite unavailable'))
  bottom.append(icon('arrow'))
  item.append(top, el('strong', '', name), el('p', '', description), bottom)
  item.onclick = () => perform(action)
  return item
}

function filterLibrary() {
  const query = id('find-skill').value.trim().toLocaleLowerCase()
  let visible = 0
  for (const item of id('library-items').children) {
    item.hidden = !item.dataset.search.includes(query)
    if (!item.hidden) visible++
  }
  id('no-matches').hidden = !query || visible > 0 || !id('library-items').childElementCount
  id('skill-count').textContent = visible
}
id('find-skill').oninput = filterLibrary

function showLibrary(data) {
  state = null
  dirty = false
  page('library')
  id('find-skill').value = ''
  renderLibrary(data)
}

function renderLibrary(data) {
  library = data
  const grid = id('library-items')
  const scroll = id('library').scrollTop
  const focused = document.activeElement?.closest('.library-item')?.dataset.key
  const count = data.items.length + data.external.length
  id('library-path').textContent = id('library-path').title = data.root
  id('skill-search').hidden = !count && !id('find-skill').value
  id('empty').hidden = count > 0
  id('new').hidden = !count
  const items = data.items.map(item => {
    const status = item.mode !== 'edit' ? 'Preview' : item.pending ? 'Draft changes' : item.installed ? 'Saved' : 'Draft'
    const card = libraryItem(item.name, item.description || 'Use when asked for ' + item.name + '.', status, item.count,
      async () => openSkill(await send('inspect', {id:item.id})), item.kinds, item.test_count)
    card.dataset.key = 'skill:' + item.id
    return card
  })
  for (const name of data.external) {
    const card = libraryItem(name, 'A standalone skill from this folder.', 'Read only', null, async () => {
      const data = await browse(project, name)
      state = {name}
      page('external')
      id('external-title').textContent = name
      id('external-text').textContent = data.text
    })
    card.dataset.key = 'copy:' + name
    items.push(card)
  }
  grid.replaceChildren(...items)
  filterLibrary()
  if (focused) items.find(card => card.dataset.key === focused)?.focus({preventScroll:true})
  id('library').scrollTop = scroll
}

function home() {
  if (!library || ((dirty || state?.testsEdited) && !confirm('Discard unsaved changes and return to My skills?'))) return
  perform(async () => showLibrary(await browse(project)))
}

function discardTestEdits() {
  return !state?.testsEdited || confirm('Discard unsaved test changes? To keep them, cancel and choose Save suite in Test offline.')
}

function newSkill() {
  openSkill({mode:'edit', project, name:'', description:'', steps:['']})
  id('name').focus()
}
onClick('back', home)
onClick('brand', home)
onClick('first', newSkill)
onClick('new', newSkill)
onClick('rebuild', () => {
  id('plan-file').value = ''
  id('plan-file').click()
})
id('plan-file').onchange = event => perform(async () => {
  const file = event.target.files[0]
  if (!file) return
  if (file.size > 4 * 1024 * 1024) throw Error('Choose a skill.toml up to 4 MiB.')
  const toml = new TextDecoder('utf-8', {fatal:true}).decode(await file.arrayBuffer())
  const draft = await api('/rebuild', {toml})
  openSkill({...draft, project, mode:'edit'})
  markChanged()
  notify('Opened a new board from skill.toml. Choose a new name if the original is in this folder.')
})
onClick('choose', () => perform(async () => switchFolder(await chooseFolder())))
id('change-folder').onclick = id('choose').onclick
onClick('enter-path', () => perform(async () => switchFolder(await pathDialog('Choose folder', 'Choose the parent folder for your skills.'))))

// Authoring view. A card's position never participates in the serialized step.
function editable(step, other = {}) {
  const instructionObject = typeof step !== 'string' && 'instruction' in step &&
    (Object.keys(step).length === 1 || step.section?.object_instruction === true)
  if (typeof step === 'string') step = {instruction:step}
  const kind = 'script' in step || 'brief' in step ? 'script' : 'python' in step ? 'python' : 'instruction'
  const describe = kind === 'script' ? 'brief' in step : !other.script
  return {instructionObject, stepId:step.id || '', next_step:step.next_step || '', routes:Object.entries(step.routes || {}),
          modules:{...step.modules}, timeout_seconds:step.timeout_seconds ?? '',
          tools:[...(step.tools ?? other.tools ?? [])],
          kind, title:step.title || '', text:step.instruction ?? step.python ?? other.text ?? '',
          brief:step.brief ?? other.brief ?? '', describe, passes:step.passes ?? 2, connectors:{},
          script:step.script ?? other.script ?? '', verify:step.verify ?? null, inputs:(step.inputs || []).join(', '),
          output:step.output || ''}
}
function inputNames(step) {
  return step.inputs.trim() ? step.inputs.split(',').map(name => name.trim()) : []
}
function serialize(step) {
  const result = step.kind === 'script' && step.describe ? {brief:step.brief} :
    {[step.kind]:step.kind === 'script' ? step.script : step.text}
  if (step.stepId) result.id = step.stepId
  if (step.next_step) result.next_step = step.next_step
  if (step.routes.length) {
    result.routes = Object.fromEntries(step.routes)
    if (Object.keys(result.routes).length !== step.routes.length) result.routes[''] = ''
  }
  if (Object.keys(step.modules).length) result.modules = step.modules
  if (step.kind !== 'script' && step.tools.length) result.tools = step.tools
  if (step.timeout_seconds !== '') result.timeout_seconds = Number(step.timeout_seconds)
  if (step.loopStart) {
    result.loop_from = state.steps.indexOf(step.loopStart) + 1
    result.passes = step.passes
  }
  if (step.title.trim()) result.title = step.title.trim()
  if (step.inputs.trim()) result.inputs = inputNames(step)
  if (step.output.trim()) result.output = step.output.trim()
  if (step.verify !== null) result.verify = step.verify
  return Object.keys(result).length === 1 && step.kind === 'instruction' && !step.instructionObject ? step.text : result
}
function definition() {
  const steps = state.steps.map(serialize)
  for (const card of state.cards) {
    if (!card.children) continue
    const header = {name:card.title.trim(), count:card.children.length}
    if (card.text.trim()) header.instruction = card.text.trim()
    const entry = steps[card.number - 1]
    // Adding a header wraps plain text as an object. Remember a pre-existing object for ungroup.
    if (card.children[0].instructionObject && card.children[0].kind === 'instruction') header.object_instruction = true
    steps[card.number - 1] = {...(typeof entry === 'string' ? {instruction:entry} : entry), section:header}
  }
  return {name:state.name, description:state.description, model_invocable:state.model_invocable,
          steps}
}
const position = ({point, connectors}) => ({...point, ...connectors})
function layoutData() {
  const layout = state.steps.map(position)
  for (const card of state.cards) {
    if (card.children) layout[card.number - 1].section = position(card)
  }
  return {snap:board.snap, lines:board.style, layout}
}

// Keep hidden text on its card through reorder, checkpoints and restore. Only the selected source enters the plan.
function alternateText(step) {
  const other = {}
  if (step.script && (step.kind !== 'script' || step.describe)) other.script = step.script
  if (step.brief && (step.kind !== 'script' || !step.describe)) other.brief = step.brief
  if (step.text && step.kind === 'script') other.text = step.text
  if (step.tools.length && step.kind === 'script') other.tools = step.tools
  return other
}
function draftData() {
  return {...definition(), ...layoutData(), alternates:state.steps.map(alternateText)}
}

const stepCount = n => n + (n === 1 ? ' step' : ' steps')
const stepName = (step, i) => step.title.trim() || (step.children ? 'Untitled section' :
  step.kind === 'script' ? 'step-' + (i+1) + '.py' : step.text.trim().split('\n')[0] || 'Untitled step')
const current = () => board.steps[selected]
const selectedSection = () => selected < 0 ? state.inside : current()?.children ? current() : null
const activeIndex = () => (current()?.number || 0) - 1
const owner = step => state.cards.find(card => card.children?.includes(step))

// The main board has one proxy per section. The runner and test suite still see only real steps.
function sectionCard(children, header) {
  return {kind:'section', title:header.name, text:header.instruction || '', children, connectors:{}, routes:[],
    get number() { return this.children[0].number }}
}

function numberSteps() {
  state.steps = state.cards.flatMap(card => card.children || [card])
  state.steps.forEach((step, i) => { step.number = i + 1 })
}

function loadBoards(original, layout) {
  state.cards = []
  state.inside = null
  for (let i = 0; i < original.length; i++) {
    const header = original[i].section
    if (!header) {
      state.cards.push(state.steps[i])
      continue
    }
    const children = state.steps.slice(i, i + header.count)
    state.cards.push(sectionCard(children, header))
    i += header.count - 1
  }
  numberSteps()
  const positions = state.cards.map(card => {
    const point = layout?.[card.number - 1]
    return card.children ? point?.section ?? point : point
  })
  board.load(state.cards, positions, state.snap, state.lines)
  for (const card of state.cards) {
    if (card.children) board.place(card.children, card.children.map(s => layout?.[s.number - 1]))
  }
  navigation()
}

function navigation() {
  const inside = state.inside
  id('section-path').hidden = id('to-parent').hidden = !inside
  id('section-crumb').textContent = inside?.title.trim() || 'Untitled section'
  id('name-crumb').title = inside ? 'Back to the main plan' : 'Show skill details'
  id('add-section').hidden = Boolean(inside)
  id('open-inspector').title = inside ? 'Show section details' : 'Show skill details'
  id('open-inspector').setAttribute('aria-label', id('open-inspector').title)
}

function switchBoard(section, index = -1, focus = false) {
  if (state.inside !== section) {
    const previous = state.inside || state
    previous.camera = board.camera()
    state.inside = section
    const cards = section?.children || state.cards
    board.load(cards, cards.map(position), board.snap, board.style, (section || state).camera)
    navigation()
  }
  selectStep(index, focus)
}

function chooseCard(index, focus) {
  const card = board.steps[index]
  if (card?.children) return switchBoard(card, -1, true)
  selectStep(index, focus, true)
}

function backToPlan() {
  const index = state.cards.indexOf(state.inside)
  switchBoard(null, index)
  id('cards').children[index]?.focus({preventScroll:true})
}

function locateStep(index, target = 'step') {
  const step = state.steps[index]
  const section = owner(step) || null
  if (section && target === 'parent') return switchBoard(null, state.cards.indexOf(section))
  const cards = section?.children || state.cards
  switchBoard(section, section && target === 'section' ? -1 : cards.indexOf(step))
}

function openSkill(data, index = -1, target = 'step') {
  state = data
  dirty = showErrors = false
  if (data.mode !== 'edit') return preview()
  page('editor')
  const original = data.steps
  state.steps = original.map((step, i) => editable(step, data.alternates?.[i]))
  original.forEach((step, i) => { state.steps[i].loopStart = state.steps[step.loop_from - 1] })
  plan = null
  selected = index
  id('inspector').hidden = false
  id('name').value = data.name
  id('name').readOnly = Boolean(data.installed)
  id('name').title = data.installed ? 'The first save fixes the folder name.' : ''
  id('description').value = data.description
  id('model_invocable').value = data.model_invocable === false ? 'manual' : 'auto'
  loadBoards(original, data.layout)
  locateStep(index, target)
  saveStatus()
  validationStatus()
  if (data.id) checkPlan()
}

function saveStatus() {
  id('test-offline').classList.toggle('edited', Boolean(state.testsEdited))
  id('save-state').textContent = dirty ? 'Unsaved changes' : pendingLayout ? 'Saving layout…' :
    state.pending ? 'Draft changes' : state.installed ? 'Saved' : state.id ? 'Draft saved' : 'New skill'
  id('sync').hidden = !state.installed || state.pending || dirty
  id('save-state').classList.toggle('dirty', dirty)
}

function persistLayout() {
  if (!state.id || dirty) {
    dirty = true
    saveStatus()
    return
  }
  const draft = state, layout = layoutData()
  ++pendingLayout
  saveStatus()
  layoutSave = layoutSave.then(async () => {
    if (draft !== state) return
    const response = await send('layout', {...identity(), ...layout})
    draft.revision = response.revision
  }).catch(error => {
    dirty = true
    notify(error.message, true)
  }).finally(() => {
    --pendingLayout
    if (draft === state) saveStatus()
  })
}

function markChanged() {
  dirty = true
  notify()
  saveStatus()
  plan = null
  checking++
  if (selected >= 0) board.renderCard(selected)
  validationStatus()
  clearTimeout(validationTimer)
  validationTimer = setTimeout(() => checkPlan(), 340)
}

function planLabel() {
  const count = plan.files.length
  return plan.format + ' · ' + count + (count === 1 ? ' file' : ' files')
}

function validationStatus() {
  const invalid = Boolean(plan?.error)
  const button = id('validation')
  button.classList.toggle('invalid', invalid && showErrors)
  button.classList.toggle('pending', !plan || (invalid && !showErrors))
  const status = invalid ? (showErrors ? 'Fix issue' : 'Needs input') : plan ? 'Plan ready' : 'Check plan'
  button.replaceChildren(icon(invalid && showErrors ? 'alert' : plan && !invalid ? 'ok' : 'shield'), status)
  button.title = invalid ? plan.error : plan ? planLabel() : 'Check the plan'
  const separator = library.root.includes('\\') ? '\\' : '/'
  const folder = state.installed || plan?.slug
  const root = library.root.replace(/[\\/]$/, '')
  id('target').textContent = folder ? root + separator + folder : library.root
  board.highlight(selected, invalidCard())
  displayProblem()
}

function invalidCard() {
  if (!showErrors || !plan?.step) return -1
  const step = state.steps[plan.step - 1]
  return board.steps.findIndex(card => card === step || card.children?.includes(step))
}

function displayProblem() {
  const problem = id('problem')
  const header = plan?.field?.startsWith('section-')
  const visible = header ? selectedSection()?.number === plan.step : plan?.step ? invalidCard() === selected && selected >= 0 :
    !state.inside && selected < 0
  problem.hidden = !plan?.error || !showErrors || !visible
  document.querySelectorAll('[aria-invalid]').forEach(element => element.removeAttribute('aria-invalid'))
  if (problem.hidden) return
  problem.textContent = plan.error
  const field = id(plan.field === 'python' ? 'instruction' : plan.field)
  if (field?.closest('details')) field.closest('details').open = true
  if (field) field.setAttribute('aria-invalid', 'true')
}

async function checkPlan(explicit = false) {
  clearTimeout(validationTimer)
  const request = ++checking
  try {
    const result = await api('/plan', definition())
    if (request !== checking) return false
    plan = result
    if (explicit || (plan.error && ['verify','script','inputs','output','tools'].includes(plan.field))) showErrors = true
    validationStatus()
    if (!plan.error) return true
    if (explicit) {
      locateStep(plan.step ? plan.step - 1 : -1, plan.field?.startsWith('section-') ? 'section' : 'step')
      id(plan.field === 'python' ? 'instruction' : plan.field)?.focus()
    }
  } catch (error) {
    if (request === checking) notify(error.message, true)
  }
  return false
}

onClick('validation', () => perform(async () => {
  if (!await checkPlan(true)) return
  const inputs = plan.inputs.length ? ' · Inputs: ' + plan.inputs.join(', ') : ''
  notify(planLabel() + inputs + '. Preview to inspect the files.')
}))

function orderList(section) {
  const cards = section?.children || state.cards
  const rows = cards.map((step, i) => {
    const li = el('li')
    const button = el('button', step.kind)
    const badge = step.children ? labeled('emblem', 'folder', '') : el('span', 'emblem', String(step.number))
    button.append(badge, el('span', 'order-title', stepName(step, step.number-1)), icon('right'))
    if (step.children) button.querySelector('.order-title').append(el('small', '', stepCount(step.children.length)))
    button.onclick = () => section && section !== state.inside ? switchBoard(section, i, true) : chooseCard(i, true)
    li.append(button)
    return li
  })
  id('order').replaceChildren(...rows)
  id('step-count').textContent = stepCount(section ? cards.length : state.steps.length)
}

function linkedTitle(step, title) {
  const group = owner(step)
  return group ? group.title + ' · ' + title : title
}

function sectionLinks(section) {
  const paths = destinationsFor(state.steps)
  const links = new Set()
  for (const step of section.children) {
    const targets = paths[step.number-1].map(index => state.steps[index])
    if (step.loopStart) targets.push(step.loopStart)
    for (const target of targets) {
      if (!section.children.includes(target)) links.add(target)
    }
  }
  const list = id('section-links')
  list.hidden = !links.size
  const buttons = [...links].map(step => {
    const name = linkedTitle(step, stepName(step, step.number-1))
    const button = el('button', 'link', cardRank(step) + ' · ' + name)
    button.title = 'Go to ' + name
    button.onclick = () => locateStep(step.number-1)
    return button
  })
  id('section-targets').replaceChildren(...buttons)
}

function sectionDetails(section, focus) {
  id('section-name').value = section.title
  id('section-instruction').value = section.text
  id('open-section').hidden = Boolean(state.inside)
  sectionLinks(section)
  orderList(section)
  if (focus) id('section-name').focus()
}

function selectStep(index, focus = false, trace = false) {
  selected = index
  const step = current()
  const section = selectedSection()
  const skill = index < 0 && !section
  id('open-inspector').hidden = true
  id('inspector').hidden = false
  id('details').hidden = skill
  id('details').title = !state.inside ? 'Show skill details' : section ? 'Back to the main plan' : 'Show section details'
  id('details').setAttribute('aria-label', id('details').title)
  id('step-actions').hidden = index < 0
  id('section-fields').hidden = !section
  id('step-fields').hidden = skill || Boolean(section)
  id('order-panel').hidden = !id('step-fields').hidden
  id('skill-fields').hidden = id('destination').hidden = !skill
  id('add').disabled = id('add-section').disabled = state.steps.length >= 50
  id('panel-heading').textContent = skill ? 'Skill details' : section ? 'Section details' :
    'Step ' + step.number + ' of ' + state.steps.length
  document.querySelector('.inspector-body').scrollTop = 0
  board.highlight(index, invalidCard(), trace)
  displayProblem()
  if (skill) {
    orderList()
    if (focus) id('name').focus()
    return
  }
  id('earlier').disabled = !index
  id('later').disabled = index === board.steps.length - 1
  id('remove').hidden = Boolean(section)
  id('remove').disabled = board.steps.length === 1
  id('ungroup').hidden = !section
  if (index >= 0) board.reveal(index)
  if (section) return sectionDetails(section, focus)
  stepSettings(step, index)
  for (const key of ['title','inputs','output','script','verify','brief']) id(key).value = step[key] ?? ''
  id('instruction').value = step.text
  setTypeView()
  bindings()
  const script = step.kind === 'script'
  if (focus || !(script ? step.describe ? step.brief : step.script : step.text)) focusBody()
}

function focusBody() {
  id(current().kind !== 'script' ? 'instruction' : current().describe ? 'brief' : 'script').focus()
}

function stepSettings(step, index) {
  id('step-id').value = step.stepId
  id('timeout_seconds').value = step.timeout_seconds
  id('routing-settings').open = Boolean(step.next_step || step.routes.length)
  id('runtime-settings').open = Boolean(step.timeout_seconds || Object.keys(step.modules).length)
  routeSettings()
  moduleSettings()
  id('loop-settings').open = Boolean(step.loopStart)
  const starts = state.steps.slice(0,step.number)
  id('loop_from').replaceChildren(new Option('Off', ''), ...starts.map(s =>
    new Option(s === step ? 'This step only' : 'From ' + s.number + ' · ' +
      linkedTitle(s, stepName(s,s.number-1).slice(0,32)), s.number-1)))
  id('loop_from').value = step.loopStart ? state.steps.indexOf(step.loopStart) : ''
  id('passes').value = step.passes
  loopLabel()
  id('connection').hidden = board.steps.length === 1
  id('to-card').hidden = index === 0
  id('from-card').hidden = index === board.steps.length - 1
  for (const key of ['incoming','outgoing','line']) id(key).value = step.connectors[key] || ''
  lineLabel()
  id('group-settings').hidden = Boolean(state.inside)
  id('group-settings').open = false
  const ends = []
  for (const card of board.steps.slice(index)) {
    if (card.children) break
    ends.push(new Option(card === step ? 'This step only' : 'Step ' + card.number + ' · ' +
      stepName(card,card.number-1).slice(0,32), ends.length + 1))
  }
  id('group-end').replaceChildren(...ends)
}

function destinations(select, value, prompt) {
  const names = new Set(state.steps.map(s => s.stepId).filter(Boolean))
  names.add('END')
  if (value) names.add(value)
  select.replaceChildren(new Option(prompt, ''), ...Array.from(names, name => {
    const card = state.steps.find(s => s.stepId === name)
    const title = card ? linkedTitle(card, name) : name
    return new Option(name === 'END' ? 'Finish' : title, name)
  }))
  select.value = value
}

function routeSettings() {
  const step = current()
  destinations(id('next_step'), step.next_step, step.routes.length ? 'By result' : 'Next in order')
  id('next_step').disabled = !!step.routes.length
  id('route-label').textContent = step.routes.length ? 'By result' : step.next_step || 'In order'
  id('routes').replaceChildren(...step.routes.map((pair, i) => {
    const row = el('div', 'row')
    const key = el('input')
    key.placeholder = 'Result'
    key.setAttribute('aria-label', 'Result ' + (i+1))
    key.value = pair[0]
    key.oninput = () => { pair[0] = key.value; markChanged() }
    const target = el('select')
    target.setAttribute('aria-label', 'Destination ' + (i+1))
    destinations(target, pair[1], 'Choose step')
    target.onchange = () => { pair[1] = target.value; board.lines(); markChanged() }
    const remove = el('button', 'link', 'Remove')
    remove.onclick = () => { step.routes.splice(i,1); updateRoutes() }
    row.append(key, target, remove)
    return row
  }))
}

function updateRoutes() {
  routeSettings()
  board.lines()
  markChanged()
}

id('step-id').oninput = e => {
  current().stepId = e.target.value.trim()
  updateRoutes()
}
id('next_step').onchange = e => {
  current().next_step = e.target.value
  updateRoutes()
}
onClick('add-route', () => {
  current().routes.push(['', current().next_step])
  current().next_step = ''
  updateRoutes()
})
id('timeout_seconds').oninput = e => {
  current().timeout_seconds = e.target.value
  markChanged()
}

function moduleSettings() {
  const modules = current().modules
  const names = Object.keys(modules)
  id('module-count').textContent = names.length ? names.length + ' shared' : ''
  id('modules').replaceChildren(...names.map(name => {
    const item = el('details')
    const code = el('textarea', 'code')
    code.rows = 6
    code.value = modules[name]
    code.setAttribute('aria-label', name + '.py')
    code.oninput = () => { modules[name] = code.value; markChanged() }
    const remove = el('button', 'link', 'Remove module')
    remove.onclick = () => {
      if (!confirm('Remove shared/' + name + '.py from this skill?')) return
      delete modules[name]
      moduleSettings()
      markChanged()
    }
    item.append(el('summary', '', 'shared/' + name + '.py'), code, remove)
    return item
  }))
}

id('module-files').onchange = async e => {
  const step = current()
  const files = Array.from(e.target.files)
  e.target.value = ''
  for (const file of files) {
    if (!/^[A-Za-z_][A-Za-z0-9_]{0,47}\.py$/.test(file.name) || file.size > 65536)
      return notify('Choose a Python module such as git.py up to 64 KiB.', true)
    const name = file.name.slice(0,-3)
    if (Object.hasOwn(step.modules, name) && !confirm('Replace ' + file.name + '?')) continue
    try {
      const code = new TextDecoder('utf-8', {fatal:true}).decode(await file.arrayBuffer())
      if (step !== current()) return
      step.modules = {...step.modules, [name]:code}
      moduleSettings()
      markChanged()
    } catch {
      return notify('Choose a UTF-8 Python file.', true)
    }
  }
}

// Keep tools on their instruction. The editor previews Python without executing it.
function toolDetails(tool, inactive = false) {
  const block = el('div', 'tool-preview')
  const signature = tool.name + '(' + (tool.arguments || []).join(', ') + ')'
  block.append(labeled('row', 'tool', inactive ? 'Tool · draft only' : 'Optional tool'),
    el('code', '', signature), el('div', '', tool.description))
  if (tool.inputs?.length) block.append(el('div', 'hint', 'Supplied by TeddyPath · ' + tool.inputs.join(', ')))
  const code = el('details')
  code.append(el('summary', '', 'View Python'), el('pre', 'version-text', tool.script))
  block.append(code)
  return block
}

function toolSettings() {
  const step = current()
  id('tools').hidden = step.kind === 'script'
  id('inactive-tools').hidden = step.kind !== 'script' || !step.tools.length
  toolCopies(step)
  id('tool-list').replaceChildren(...step.tools.map((tool, index) => {
    const row = el('div', 'row')
    const label = tool.name || 'Tool ' + (index + 1)
    const edit = el('button', 'grow')
    edit.setAttribute('aria-label', 'Edit tool ' + label)
    edit.title = tool.description
    edit.append(el('code', '', label), el('span', '', tool.description || 'Add a description'))
    edit.onclick = () => editTool(index)
    const remove = el('button', 'square danger')
    remove.setAttribute('aria-label', 'Remove tool ' + label)
    remove.title = 'Remove tool'
    remove.append(icon('trash'))
    remove.onclick = () => {
      if (!confirm('Remove ' + label + ' from this instruction?')) return
      step.tools.splice(index, 1)
      if (!step.tools.length && step.verify === null) step.timeout_seconds = id('timeout_seconds').value = ''
      toolSettings()
      markChanged()
      id('add-tool').focus()
    }
    row.append(edit, remove)
    return row
  }))
}

function toolCopies(step) {
  const copies = state.steps.flatMap((card, i) => {
    if (card === step || card.kind === 'script') return []
    return card.tools.map(tool => ({label:'Step ' + (i + 1) + ' · ' + tool.name, tool}))
  })
  const select = id('copy-tool')
  select.hidden = !copies.length
  select.replaceChildren(new Option('Copy a tool from another step…', ''),
    ...copies.map((source,i) => new Option(source.label, i)))
  select.onchange = () => {
    if (!select.value) return
    const source = copies[select.value]
    select.value = ''
    editTool(step.tools.length, source.tool)
  }
}

function editingTool() {
  return id('tool-dialog').open && id('tool-form').dataset.edited === 'true'
}

function editTool(index, copy) {
  const step = current()
  const original = step.tools[index]
  const source = original ?? copy
  const dialog = id('tool-dialog'), form = id('tool-form'), error = id('tool-problem')
  const name = id('tool-name'), description = id('tool-description'), code = id('tool-script')
  const fields = id('tool-arguments')
  const bound = new Set(source?.inputs || [])
  const available = inputNames(step).filter(Boolean)
  const keys = () => fields.value.trim() ? fields.value.split(',').map(key => key.trim()) : []
  id('tool-heading').textContent = original ? 'Edit tool' : copy ? 'Copy tool' : 'Add tool'
  id('apply-tool').textContent = original ? 'Save changes' : 'Attach tool'
  name.value = source?.name || ''
  description.value = source?.description || ''
  fields.value = (source?.arguments || []).join(', ')
  code.value = source?.script || ''
  form.dataset.edited = 'false'
  error.textContent = ''

  function signature() {
    const args = [...bound, ...keys()].map((key,i) => 'sys.argv[' + (i+1) + '] = ' + (key || '…'))
    id('tool-signature').textContent = args.length ? args.join('   ·   ') : 'This tool takes no arguments.'
    const missing = [...bound].filter(key => !available.includes(key))
    id('tool-binding-hint').textContent = missing.length ?
      'Deselect or add these names to the instruction’s inputs before publishing — ' + missing.join(', ') :
      'TeddyPath supplies selected values before the model’s arguments.'
  }
  function changed() {
    error.textContent = ''
    form.dataset.edited = 'true'
    signature()
  }
  function inputOption(key) {
    const button = el('button')
    button.type = 'button'
    function display() {
      button.replaceChildren(icon(bound.has(key) ? 'check' : 'plus'), key)
      button.setAttribute('aria-pressed', bound.has(key))
    }
    if (!available.includes(key)) button.title = 'Missing input. Deselect it or restore it on the instruction.'
    button.onclick = () => {
      if (!bound.delete(key)) bound.add(key)
      display()
      changed()
    }
    display()
    return button
  }
  id('tool-bindings').hidden = !available.length && !bound.size
  id('tool-input-list').replaceChildren(...Array.from(new Set([...available, ...bound]), inputOption))
  signature()
  form.oninput = changed
  onClick('expand-tool', () => expandCode('Tool · ' + (name.value || 'Python'), code.value, source => {
    code.value = source
    changed()
  }))
  const fileInput = id('tool-file')
  onClick('import-tool', () => { fileInput.value = ''; fileInput.click() })
  fileInput.onchange = async () => {
    const file = fileInput.files[0]
    if (!file) return
    try {
      const source = await pythonSource(file, code.value)
      if (source === null || !dialog.open || step !== current() || form.oninput !== changed) return
      if (!name.value) name.value = file.name.slice(0,-3).replace(/[^A-Za-z0-9_]/g, '_').replace(/^(?=\d)/,'_').slice(0,48)
      code.value = source
      changed()
    } catch (problem) {
      error.textContent = problem.message
    }
  }
  form.onsubmit = event => {
    event.preventDefault()
    const tool = {name:name.value.trim(), description:description.value.trim(), script:code.value}
    if (step.tools.some(item => item !== original && item.name.toLowerCase() === tool.name.toLowerCase())) {
      error.textContent = 'This instruction already has a tool with that name.'
      return name.focus()
    }
    if (bound.size) tool.inputs = [...bound]
    const args = keys()
    if (args.length) tool.arguments = args
    step.tools[index] = tool
    dialog.close()
    toolSettings()
    markChanged()
    id('tool-list').children[index].querySelector('button').focus()
  }
  dialog.showModal()
  dialog.querySelector('.tool-body').scrollTop = 0
  name.focus()
}
onClick('add-tool', () => editTool(current().tools.length))
onClick('cancel-tool', () => id('tool-dialog').close())
onClick('close-tool', () => id('tool-dialog').requestClose())
id('tool-dialog').oncancel = event => {
  if (editingTool() && !confirm('Discard changes to this tool?')) event.preventDefault()
}
id('tool-dialog').onkeydown = event => {
  if (!event.ctrlKey && !event.metaKey) return
  if (event.key !== 'Enter' && event.key.toLowerCase() !== 's') return
  event.preventDefault()
  id('tool-form').requestSubmit()
}

function loopLabel() {
  const step = current()
  id('pass-field').hidden = !step.loopStart
  id('loop-label').textContent = step.loopStart ? step.passes + ' passes' : 'Off'
}

function lineLabel() {
  const style = selected === board.steps.length-1 ? '' : current().connectors.line || board.style
  id('line-label').textContent = style
}

for (const key of ['incoming','outgoing','line']) {
  if (key !== 'line') id(key).replaceChildren(new Option('Automatic', ''),
    ...['Top','Bottom','Left','Right'].map(side => new Option(side, side.toLowerCase())))
  id(key).onchange = e => {
    const settings = current().connectors
    if (e.target.value) settings[key] = e.target.value
    else delete settings[key]
    board.lines()
    lineLabel()
    persistLayout()
  }
}
id('loop_from').onchange = e => {
  current().loopStart = state.steps[e.target.value]
  loopLabel()
  markChanged()
}
id('passes').oninput = e => {
  current().passes = Number(e.target.value)
  loopLabel()
  markChanged()
}

function scriptMode(describe) {
  current().describe = describe
  setTypeView()
  markChanged()
  focusBody()
}
onClick('describe', () => scriptMode(true))
onClick('write', () => scriptMode(false))

function lockEditor(locked) {
  id('editor').inert = locked
  id('name-crumb').disabled = locked || id('editor').hidden
  id('section-crumb').disabled = locked || id('editor').hidden
  for (const button of id('editor-actions').querySelectorAll('button')) button.disabled = locked
}

onClick('sync', () => perform(async () => {
  if (dirty) return notify('Save your edits before importing.', true)
  if (!discardTestEdits()) return
  const index = activeIndex()
  lockEditor(true)
  id('save-state').textContent = 'Importing scripts…'
  let imported
  try {
    imported = await send('sync', identity())
  } finally {
    lockEditor(false)
    saveStatus()
  }
  openSkill(imported, index)
  notify('Imported the finished scripts and updated skill.toml. Review the code before running it.')
}))

function setTypeView() {
  const step = current()
  document.querySelectorAll('[data-type]').forEach(button => {
    button.setAttribute('aria-pressed', step.kind === button.dataset.type)
  })
  id('text-field').hidden = step.kind === 'script'
  id('script-mode').hidden = step.kind !== 'script'
  id('source-field').hidden = step.kind !== 'script' || step.describe
  id('brief-field').hidden = !step.describe
  id('describe').setAttribute('aria-pressed', step.describe)
  id('write').setAttribute('aria-pressed', !step.describe)
  const other = id('alternate-note')
  other.hidden = !(step.describe ? step.script : step.brief)
  other.textContent = step.describe ? 'Your Python code stays in the local draft.' : 'Your brief stays in the local draft.'
  const task = step.kind === 'python'
  id('instruction-label').textContent = task ? 'Task description' : 'Instruction'
  id('instruction').placeholder = task ? 'What should the agent write and run?' : 'What should the agent do?'
  id('task-hint').hidden = !task
  toolSettings()
  id('add-check').hidden = step.verify !== null
  id('check-field').hidden = step.verify === null
  id('check-hint').textContent = (step.kind === 'script' ? 'Same arguments, script result on stdin.' :
    'Same arguments, agent’s answer on stdin.') + ' Exit nonzero to block the step.'
}

function bindings() {
  const active = inputNames(current())
  const available = state.steps.slice(0, activeIndex()).map(s => s.output.trim()).filter(Boolean)
  const buttons = available.map(name => {
    const use = el('button')
    use.append(icon(active.includes(name) ? 'check' : 'plus'), name)
    use.setAttribute('aria-pressed', active.includes(name))
    use.title = 'Use the earlier output ' + name
    use.onclick = () => {
      const names = active.includes(name) ? active.filter(x => x !== name) : [...active.filter(Boolean), name]
      id('inputs').value = current().inputs = names.join(', ')
      bindings()
      markChanged()
    }
    return use
  })
  id('bindings').replaceChildren(...buttons)
  const external = active.filter(name => name && !available.includes(name))
  const producer = state.steps.findIndex(step => external.includes(step.output.trim()))
  if (producer >= 0) {
    id('input-hint').textContent = producer === activeIndex() ? 'Use different names for the input and output.' :
      'Step ' + (producer + 1) + ' produces “' + state.steps[producer].output.trim() + '”. Move this step after it.'
    return
  }
  id('input-hint').textContent = external.length ? 'Provided by the user: ' + external.join(', ') :
    available.length ? 'Pick outputs or type comma-separated names.' :
    'Use commas to separate names. New inputs come from the user.'
}

function changeStructure(index) {
  numberSteps()
  board.structure(index)
  selectStep(index, true)
  markChanged()
}

function reorder(delta) {
  const next = selected + delta
  const proposed = [...board.steps]
  proposed.splice(next, 0, ...proposed.splice(selected, 1))
  const order = proposed.flatMap(card => card.children || [card])
  if (order.some((s,i) => s.loopStart && order.indexOf(s.loopStart) > i))
    return notify('Change the loop start before moving this step.', true)
  board.steps.splice(next, 0, ...board.steps.splice(selected, 1))
  changeStructure(next)
}

onClick('earlier', () => reorder(-1))
onClick('later', () => reorder(1))
onClick('remove', () => {
  if (state.steps.some(s => s !== current() && s.loopStart === current()))
    return notify('Change the loop start before removing this step.', true)
  if (!confirm('Remove step ' + current().number + ' from this skill?')) return
  board.steps.splice(selected, 1)
  changeStructure(Math.min(selected, board.steps.length - 1))
})
onClick('add', () => {
  if (state.steps.length >= 50) return
  board.steps.push(editable(''))
  board.tool(false)
  changeStructure(board.steps.length - 1)
})

function createSection(index, count) {
  const children = count ? state.cards.slice(index, index + count) : [editable('')]
  let n = 1
  while (state.cards.some(card => card.children && card.title.trim().toLowerCase() === 'section ' + n)) n++
  const card = sectionCard(children, {name:'Section ' + n})
  if (count) card.point = children[0].point
  else board.place(children)
  state.cards.splice(index, count, card)
  numberSteps()
  board.structure(index)
  switchBoard(card, -1, true)
  id('section-name').select()
  markChanged()
}

onClick('add-section', () => createSection(state.cards.length, 0))
onClick('group', () => createSection(selected, Number(id('group-end').value)))
onClick('open-section', () => switchBoard(current(), -1, true))
onClick('to-parent', backToPlan)
onClick('section-crumb', () => selectStep(-1, true))
onClick('ungroup', () => {
  const card = current()
  if (card.text.trim() && !confirm('Remove the section instructions and keep all its steps in the main plan?')) return
  const first = card.children[0].point
  const occupied = state.cards.filter(s => s !== card)
  for (const step of card.children) {
    step.point = board.freePoint(card.point.x + step.point.x - first.x, card.point.y + step.point.y - first.y, occupied, false)
    occupied.push(step)
  }
  state.cards.splice(selected, 1, ...card.children)
  changeStructure(selected)
})
for (const [field, key] of [['section-name', 'title'], ['section-instruction', 'text']]) {
  id(field).oninput = e => {
    const section = state.inside || current()
    section[key] = e.target.value
    navigation()
    markChanged()
  }
}
onClick('details', () => selected < 0 && state.inside ? backToPlan() : selectStep(-1))
onClick('name-crumb', () => state.inside ? backToPlan() : selectStep(-1, true))
onClick('open-inspector', () => selectStep(-1))
onClick('collapse', () => {
  id('inspector').hidden = true
  id('open-inspector').hidden = false
  selected = -1
  board.highlight(-1, board.invalid)
  id('viewport').focus()
})
onClick('shortcuts', () => id('help-dialog').showModal())

for (const field of ['name', 'description']) {
  id(field).oninput = e => {
    state[field] = e.target.value
    id('name-crumb').textContent = state.name.trim() || 'Untitled skill'
    markChanged()
  }
}
id('model_invocable').onchange = e => {
  state.model_invocable = e.target.value === 'auto'
  markChanged()
}
id('name').onkeydown = e => {
  if (e.key === 'Enter') selectStep(0, true)
}
id('section-name').onkeydown = e => {
  if (e.key === 'Enter') switchBoard(state.inside || current(), 0, true)
}
for (const field of ['title', 'instruction', 'inputs', 'output', 'script', 'verify', 'brief']) {
  id(field).oninput = e => {
    current()[field === 'instruction' ? 'text' : field] = e.target.value
    if (field === 'inputs' || field === 'output') bindings()
    markChanged()
  }
}
document.querySelectorAll('[data-type]').forEach(button => {
  button.onclick = () => {
    if (current().kind === button.dataset.type) return
    current().kind = button.dataset.type
    setTypeView()
    markChanged()
    focusBody()
  }
})
onClick('add-check', () => {
  current().verify = id('verify').value = ''
  setTypeView()
  id('verify').focus()
  markChanged()
})
onClick('remove-check', () => {
  if (current().verify && !confirm('Remove this Python check?')) return
  current().verify = null
  setTypeView()
  markChanged()
})

function setCode(field, value) {
  current()[field] = id(field).value = value
  markChanged()
}

function editingCode() {
  return id('code-dialog').open && id('code-text').value !== id('code-text').defaultValue
}
id('code-dialog').oncancel = event => {
  if (editingCode() && !confirm('Discard changes in the code editor?')) event.preventDefault()
}
id('code-dialog').onkeydown = event => {
  if (!event.ctrlKey && !event.metaKey) return
  const save = event.key.toLowerCase() === 's'
  if (event.key !== 'Enter' && !save) return
  event.preventDefault()
  event.stopPropagation()
  id('apply-code').click()
  if (save && !id('tool-dialog').open) id('save').click()
}

document.querySelectorAll('[data-file]').forEach(button => {
  button.onclick = () => {
    const input = id('import-file')
    input.dataset.field = button.dataset.file
    input.value = ''
    input.click()
  }
})
async function pythonSource(file, previous) {
  if (!/\.py$/i.test(file.name) || file.size > 65536) throw Error('Choose a Python .py file up to 64 KiB.')
  if (previous && !confirm('Replace this code with ' + file.name + '?')) return null
  try {
    return new TextDecoder('utf-8', {fatal:true}).decode(await file.arrayBuffer())
  } catch {
    throw Error('Cannot read this file. Choose a UTF-8 Python file.')
  }
}
id('import-file').onchange = async e => {
  const field = e.target.dataset.field, file = e.target.files[0]
  if (!file) return
  const step = current()
  try {
    const source = await pythonSource(file, step[field])
    if (source !== null && current() === step) setCode(field, source)
  } catch (error) {
    notify(error.message, true)
  }
}
function expandCode(title, source, apply) {
  id('code-title').textContent = title
  id('code-text').value = id('code-text').defaultValue = source
  id('code-dialog').showModal()
  id('code-text').focus()
  onClick('apply-code', () => {
    apply(id('code-text').value)
    id('code-dialog').close()
  })
}
document.querySelectorAll('[data-expand]').forEach(button => {
  const field = button.dataset.expand
  button.onclick = () => expandCode(field === 'script' ? 'Python script' : 'Python check',
    id(field).value, value => setCode(field, value))
})

function saveMenu(show) {
  id('save-menu').hidden = !show
  id('save-options').setAttribute('aria-expanded', show)
}
onClick('save-options', () => saveMenu(id('save-menu').hidden))
document.addEventListener('click', e => { if (!e.target.closest('#save-options')) saveMenu(false) })

async function save(action, label = '') {
  if (action === 'preview' && !discardTestEdits()) return
  const needsValidation = action !== 'draft' || !state.name.trim()
  if (needsValidation && (!plan || plan.error) && !await checkPlan(true)) return
  const data = {...draftData(), ...identity(), project, label}
  if (action === 'preview') data.preview = true
  if (action === 'draft') data.draft = true
  const focused = document.activeElement
  lockEditor(true)
  try {
    if (action === 'export') {
      const path = await chooseFolder({exportCopy:true})
      if (!path) return
      data.export = 'folder:' + path
    }
    const result = await send(state.id ? 'save' : 'create', data)
    // Keep the same camera and selection after a save.
    state.id = result.id
    state.revision = result.revision
    state.installed = result.installed
    state.pending = result.pending
    id('name-crumb').textContent = id('name').value = state.name = result.name
    id('description').value = state.description = result.description
    document.title = state.name + ' · TeddyPath'
    dirty = false
    id('name').readOnly = Boolean(result.installed)
    saveStatus()
    if (label) return
    if (action === 'preview') return openSkill(await send('start', identity()))
    if (action !== 'draft' && data.steps.some(s => s.brief))
      return notify('Ask your agent to implement the scripts in ' + result.destination + '/REFINE.md')
    notify(action === 'draft' ? 'Draft saved locally. Choose Save skill to write skill.toml.' :
      (action === 'export' ? 'Copy exported to ' : 'Skill saved to ') + result.destination)
  } catch (error) {
    if (action === 'save') id('save-state').textContent = 'Save blocked'
    throw error
  } finally {
    lockEditor(false)
    if (!id('editor').hidden && id('editor').contains(focused)) focused.focus({preventScroll:true})
  }
}
for (const [button,action] of Object.entries({save:'save',preview:'preview',export:'export','save-draft':'draft'})) {
  onClick(button, () => perform(() => save(action)))
}

function preview() {
  page('preview-page')
  const done = state.mode === 'done'
  const kind = state.script || state.brief ? 'script' : state.task ? 'python' : 'instruction'
  id('progress-label').textContent = done ? stepCount(state.count) : 'Step ' + state.step + ' of ' + state.count
  const segments = Math.min(state.count, 50)
  const progress = done ? segments : Math.ceil(state.step * segments / state.count)
  id('progress-track').replaceChildren(...Array.from({length:segments}, (_, i) =>
    el('span', i < progress ? 'visited' : '')))
  id('preview-kind').replaceChildren(done ? labeled('kind script', 'ok', 'Preview complete') : kindLabel(kind))
  id('preview-name').textContent = done ? 'You reached the end of the skill' :
    state.title || (state.script ? 'step-' + state.card + '.py' : 'Step ' + state.card)
  const content = id('preview-value')
  content.replaceChildren()
  if (done) content.textContent = 'Your draft is saved locally. Return to the board to edit or save the skill folder.'
  else {
    if (state.section) content.append(labeled('kind section','folder',state.section))
    if (state.section_instruction) content.append(el('p','hint',state.section_instruction))
    if (state.passes > 1) content.append(el('p', 'hint', 'Pass ' + state.visit + ' of ' + state.passes))
    if (state.inputs.length) content.append(el('p', 'hint', 'Inputs: ' + state.inputs.join(', ')))
    content.append(el(state.script ? 'pre' : 'p', '', state.script || state.instruction))
    if (state.output) content.append(el('p', 'hint', 'Output: ' + state.output))
  }
  id('preview-tools').replaceChildren(...(state.tools || []).map(tool => toolDetails(tool)))
  const check = id('preview-check')
  check.replaceChildren()
  if (state.verify) {
    const details = el('details')
    details.append(el('summary', '', 'Python check'), el('pre', '', state.verify))
    check.append(details)
  }
  const choice = el('select')
  if (state.routes && Object.keys(state.routes).length) {
    choice.setAttribute('aria-label', 'Simulate script result')
    for (const [key, target] of Object.entries(state.routes)) choice.add(new Option(key + ' → ' + target, key))
    content.append(el('p', 'hint', 'Simulate script result'), choice)
  }
  if (state.next_step) content.append(el('p', 'hint', 'Continue to ' + state.next_step))
  const exact = !state.routes && (state.script || state.brief) && state.step === state.count
  id('preview-note').textContent = exact ? 'The helper returns this script’s output exactly. Preview does not run code.' :
    'Walkthrough only. No Python runs here.'
  id('next').replaceChildren(done ? 'Back to editor' : !state.routes && state.step === state.count ? 'Finish preview' : 'Next step', icon('arrow'))
  id('next').onclick = done ? returnToEditor : () => perform(async () => openSkill(await send('complete', {...identity(), result:choice.value})))
}

function returnToEditor() {
  perform(async () => openSkill(await send('edit', identity())))
}
onClick('return-editor', returnToEditor)

function releaseSpace() {
  board.space = false
  board.tool(board.pan)
}
window.addEventListener('keydown', e => {
  if (document.querySelector('dialog[open]') || document.body.dataset.page !== 'editor') return
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
    e.preventDefault()
    id('save').click()
    return
  }
  if (id('editor').inert) return
  if (e.key === 'Escape') {
    if (!id('save-menu').hidden) return saveMenu(false)
    if (!id('inspector').hidden) id('collapse').click()
    return
  }
  if (e.altKey || e.ctrlKey || e.metaKey || e.target.matches('input,textarea,select')) return
  if (e.key === ' ') {
    if (!e.target.matches('button')) e.preventDefault()
    board.space = true
    board.tool(board.pan)
    return
  }
  const control = {'+':'in','=':'in','-':'out','0':'fit','1':'percent',v:'select',h:'hand','?':'shortcuts'}[e.key.toLowerCase()]
  if (control) id(control).click()
})
window.addEventListener('keyup', e => { if (e.key === ' ') releaseSpace() })
window.addEventListener('blur', releaseSpace)

const REFRESH_MS = 1000
let refreshing = false
let conflictingRevision = null

function sameCard(old, step) {
  if (old.stepId || step.stepId) return old.stepId === step.stepId
  if (old.kind !== step.kind) return false
  if (old.kind !== 'script') return old.text === step.text
  return old.describe === step.describe && (old.describe ? old.brief === step.brief : old.script === step.script)
}

function previousCards(steps) {
  const remaining = new Set(state.steps)
  const matches = steps.map(raw => {
    const step = editable(raw)
    const match = state.steps.find(old => remaining.has(old) && sameCard(old, step))
    remaining.delete(match)
    return match
  })
  // An edited instruction without an ID can still occupy its original slot.
  return matches.map((match, i) => match || (!steps[i].id && remaining.has(state.steps[i]) &&
    !state.steps[i].stepId ? state.steps[i] : null))
}

function retainedLayout(cards) {
  const retained = cards.filter(Boolean)
  if (!retained.length) return null
  const layout = layoutData().layout
  const visible = retained.map(step => owner(step) || step)
  let right = Math.max(...visible.map(card => card.point.x))
  const y = visible.at(-1).point.y
  return cards.map(card => {
    if (card) return layout[card.number - 1]
    right += CARD.width + GAP.x
    return board.point(right, y)
  })
}

function refreshBoard(data) {
  if (state.mode !== 'edit' || data.mode !== 'edit') return openSkill(data)
  const cards = previousCards(data.steps)
  const section = selectedSection()
  const target = !section ? 'step' : state.inside ? 'section' : 'parent'
  const index = cards.indexOf(section ? section.children[0] : current())
  const layout = data.layout ?? retainedLayout(cards)
  const collapsed = id('inspector').hidden
  const inspector = document.querySelector('.inspector-body')
  const scroll = inspector.scrollTop
  const sections = Array.from(inspector.querySelectorAll('details'), section => [section, section.open])
  const field = inspector.querySelector('textarea:focus, input:focus')
  const range = field?.selectionStart == null ? null :
    [field.selectionStart, field.selectionEnd, field.selectionDirection]
  const fieldScroll = field && [field.scrollLeft, field.scrollTop]
  const {x, y, zoom, fitted, pan} = board
  openSkill({...data, layout}, index, target)
  if (collapsed) id('collapse').click()
  for (const [section, open] of sections) section.open = open
  if (range && field.isConnected) {
    field.setSelectionRange(...range)
    field.scrollTo(...fieldScroll)
  }
  inspector.scrollTop = scroll
  board.tool(pan)
  Object.assign(board, {x, y, zoom, fitted})
  board.transform()
}

function refreshPaused() {
  return busy || pendingLayout || board.gesture || document.hidden || document.querySelector('dialog[open]')
}

async function refresh() {
  if (refreshing || !library || (state && !state.id) || refreshPaused()) return
  if ((dirty || state?.testsEdited) && state?.revision === conflictingRevision) return
  const previous = state, revision = previous?.revision, folder = project, listing = library
  refreshing = true
  try {
    const data = previous ? await send('inspect', {id:previous.id, since:revision}) : await browse(folder)
    if (refreshPaused() || state !== previous || state?.revision !== revision ||
        folder !== project || library !== listing) return
    if (!previous) {
      if (JSON.stringify(data) !== JSON.stringify(library)) renderLibrary(data)
      return
    }
    if (data.revision === state.revision) return
    if (dirty || state.testsEdited) {
      conflictingRevision = revision
      return notify('This skill changed in another window. Copy your edits before reloading.', true)
    }
    refreshBoard(data)
  } catch (error) {
    if (state === previous && library === listing) notify(error.message, true)
  } finally {
    refreshing = false
  }
}
window.addEventListener('beforeunload', e => {
  if (dirty || state?.testsEdited || pendingLayout || editingCode() || editingTool()) {
    e.preventDefault()
    e.returnValue = true
  }
})
window.addEventListener('pagehide', () => api('/close', {}, true).catch(() => {}))
window.addEventListener('focus', refresh)
document.addEventListener('visibilitychange', refresh)
setInterval(refresh, REFRESH_MS)
setInterval(() => api('/alive').catch(() => {}), 30000)
perform(initialize)

// Keep named cases and reports outside the editable skill. Only the runner chooses the path.
;(() => {
  const dialog = id('mock-dialog')
  const fileLimit = 1024 * 1024
  const note = id('mock-note')
  const hint = note.textContent
  const sessions = new WeakMap()
  const otherResult = new WeakMap()
  const sampleChecks = new WeakMap()
  const keyFor = (step, i) => step.stepId || String(i+1)
  let defaults, example, cards, draft, tests, active, version, edited
  let locked = false, job = ''

  function restoreSamples(test, previous) {
    if (test.problem) return test
    const sample = structuredClone(defaults)
    for (const key of Object.keys(sample.inputs)) {
      if (Object.hasOwn(test.case.inputs, key)) sample.inputs[key] = test.case.inputs[key]
    }
    for (const [key, card] of cards) {
      const saved = previous.keys.get(card.step)
      if (saved?.shape === card.shape) sample.steps[key] = test.case.steps[saved.key]
    }
    if (test.case.expect) sample.expect = test.case.expect
    return {name:test.name, case:sample}
  }

  dialog.oncancel = event => { if (locked) event.preventDefault() }
  dialog.onclose = () => {
    const keys = new Map()
    for (const [key, card] of cards) keys.set(card.step, {shape:card.shape, key})
    sessions.set(state, {tests, active, version, edited, keys, draft:JSON.stringify(draft)})
  }

  async function openSuite() {
    const previous = sessions.get(state)
    const saved = state.id ? await api('/mock/suite', {...draft, ...identity()}) : {tests:[], version:''}
    const sameBoard = previous?.draft === JSON.stringify(draft)
    if (previous && (previous.edited || sameBoard && previous.version === saved.version)) {
      version = previous.version
      edited = previous.edited
      tests = sameBoard ? previous.tests : previous.tests.map(test => restoreSamples(test, previous))
      selectTest(previous.active)
      if (version !== saved.version) message('Saved tests changed elsewhere. Export your edits before reloading.', true)
      return
    }
    version = saved.version
    edited = false
    tests = saved.tests
    if (!tests.length) tests.push({name:'Test 1', case:structuredClone(defaults)})
    selectTest(0)
  }

  onClick('test-offline', () => perform(async () => {
    if ((!plan || plan.error) && !await checkPlan(true)) return
    lockEditor(true)
    try {
      draft = definition()
      defaults = await api('/mock/template', draft)
      cards = new Map(state.steps.map((step, i) => {
        const key = keyFor(step, i)
        const first = defaults.steps[key][0]
        const shape = [step.kind, step.verify !== null, Boolean(first.answer)].join('/')
        return [key, {step, index:i, shape}]
      }))
      await openSuite()
    } finally {
      lockEditor(false)
    }
    dialog.showModal()
    if (activeIndex() > 0) id('mock-steps').children[activeIndex()]?.scrollIntoView({block:'nearest'})
  }))

  function message(text = hint, error = false) {
    note.classList.toggle('problem', error)
    note.textContent = text
  }

  function realNames(cases) {
    const names = new Set()
    for (const test of cases) {
      if (test.problem) continue
      for (const [key, replies] of Object.entries(test.case.steps)) {
        const index = cards.get(key).index
        const folder = plan.folders?.[index] || 'scripts'
        if (replies.some(r => r.script === 'real')) names.add(folder + '/step-' + (index+1) + '.py')
        if (replies.some(r => r.check === 'real')) names.add(folder + '/check-' + (index+1) + '.py')
      }
    }
    return [...names].sort()
  }

  function suiteControls() {
    state.testsEdited = edited
    id('test-offline').classList.toggle('edited', edited)
    const current = tests[active]
    const stale = tests.some(t => t.problem)
    const passed = tests.filter(t => t.report?.passed).length
    const failed = tests.filter(t => t.report && !t.report.passed).length
    id('suite-heading').textContent = 'Tests (' + tests.length + ')'
    id('suite-summary').textContent = passed + ' passed · ' + failed + ' failed'
    id('suite-state').textContent = edited ? 'Unsaved tests' : version ? 'Saved locally' : ''
    id('suite-store').disabled = stale || (!tests.length && !version)
    id('suite-store').replaceChildren(icon('save'), dirty || !state.id ? 'Save draft & suite' : 'Save suite')
    id('suite-run').disabled = !tests.length || stale
    id('suite-export').disabled = !tests.length
    id('mock-save').disabled = !current
    id('mock-run').disabled = !current || Boolean(current.problem)
    id('mock-setup').hidden = !current
    id('suite-duplicate').disabled = Boolean(current?.problem)
    const rows = tests.map((test, i) => {
      const item = el('button', 'test-row')
      item.setAttribute('aria-pressed', active === i)
      const result = test.report
      const status = test.problem ? 'Needs review' : !result ? 'Not run' : result.passed ? 'Passed' : 'Failed'
      const label = el('span', test.problem || result && !result.passed ? 'problem' : result ? 'pass' : 'muted', status)
      const detail = el('span', 'row split-row')
      detail.append(label)
      if (realNames([test]).length) detail.append(el('span', 'real-tag', 'Real Python'))
      item.append(el('strong', '', test.name || 'Unnamed test'), detail)
      item.onclick = () => selectTest(i)
      return item
    })
    id('suite-list').replaceChildren(...rows)
    const names = current ? realNames([current]) : []
    id('mock-mode').hidden = !current || !!current.problem || !state.steps.some(s => s.verify || s.kind === 'script' && !s.describe)
    id('mock-mode').replaceChildren(icon('python'), names.length ? 'Mock all' : 'Use real Python')
    const files = names.map(path => path.slice('scripts/'.length))
    const fileSummary = plan.folders && files.length > 3 ? files.length + ' files' : files.join(', ')
    id('mock-config').textContent = names.length ? 'Real Python · ' + fileSummary : 'All steps use sample data.'
    id('mock-config').title = files.join('\n')
    id('mock-config').classList.toggle('real', !!names.length)
  }

  function selectTest(index) {
    active = index
    const test = tests[index]
    suiteControls()
    message()
    if (!test || test.problem) {
      id('test-name').value = test?.name ?? ''
      id('mock-inputs').replaceChildren()
      id('mock-steps').replaceChildren()
      id('mock-expectation').replaceChildren()
      id('mock-trace').replaceChildren()
      id('mock-status').replaceChildren(el('h3', '', test ? 'Test needs review' : 'No tests yet'),
        el('p', 'hint', test ? test.problem + ' Save JSON to keep a copy, then reset samples or open a replacement.' :
          'Choose New test to create a test for this skill.'))
      return
    }
    id('test-name').value = test.name
    showSamples(test.case)
    if (test.report) showReport(test.report, false)
  }

  function newName(base) {
    const used = new Set(tests.map(t => t.name.trim().toLowerCase()))
    let number = 1
    while (used.has((base + ' ' + number).toLowerCase())) number++
    return base + ' ' + number
  }
  function addTest(sample, name) {
    tests.push({name, case:structuredClone(sample)})
    edited = true
    selectTest(tests.length - 1)
    id('test-name').select()
    id('suite-list').lastChild.scrollIntoView({block:'nearest'})
  }
  onClick('suite-new', () => addTest(defaults, newName('Test')))
  onClick('suite-duplicate', () => addTest(example, newName(tests[active].name.slice(0,66) + ' copy')))
  onClick('suite-remove', () => {
    if (!confirm('Remove “' + tests[active].name + '” from this suite?')) return
    tests.splice(active, 1)
    edited = true
    selectTest(Math.max(0, Math.min(active, tests.length - 1)))
  })
  id('test-name').oninput = event => {
    tests[active].name = event.target.value
    edited = true
    suiteControls()
  }
  function replaceCase(sample) {
    if (!tests.length) return addTest(sample, 'Test 1')
    tests[active] = {name:tests[active].name, case:sample}
    edited = true
    selectTest(active)
  }
  function clearResults(changed = true) {
    if (changed) {
      edited = true
      delete tests[active].report
      suiteControls()
    }
    message()
    id('mock-trace').replaceChildren()
    const title = example.expect ? 'Ready to compare' : 'Ready to test'
    id('mock-status').replaceChildren(labeled('mock-title', 'flask', title),
      el('p', 'hint', 'Run the test to see the path, the values passed between steps and the final output.'))
  }

  function showSamples(sample) {
    example = sample
    const inputs = id('mock-inputs')
    inputs.replaceChildren()
    if (Object.keys(example.inputs).length) {
      inputs.append(el('h3', '', 'Skill inputs'))
      for (const name of Object.keys(example.inputs)) {
        inputs.append(textField(name, example.inputs, name))
      }
    }
    const steps = id('mock-steps')
    steps.replaceChildren()
    for (const [key, card] of cards) {
      const block = el('details', 'mock-card ' + card.step.kind)
      block.open = card.index === Math.max(0, activeIndex())
      block.append(cardSummary(card))
      card.body = el('div', 'mock-responses')
      block.append(card.body)
      steps.append(block)
      drawReplies(key)
    }
    showExpectation()
    clearResults(false)
    id('mock-setup').scrollTop = id('mock-results').scrollTop = 0
  }

  function cardSummary({step, index}) {
    const title = linkedTitle(step, stepName(step, index))
    const summary = el('summary', 'row')
    const name = el('b', 'grow', title)
    name.title = title
    summary.append(el('span', 'emblem', String(index+1)), name,
      el('span', 'muted', step.kind === 'script' ? 'Script' : 'Model'), icon('down'))
    return summary
  }

  function textField(label, record, field) {
    const container = el('label', 'mock-field', label)
    const input = el('textarea', 'code')
    input.rows = Math.min(6, record[field].split('\n').length)
    input.value = record[field]
    input.spellcheck = false
    input.oninput = () => {
      record[field] = input.value
      clearResults()
    }
    container.append(input)
    return container
  }

  async function readText(file) {
    if (file.size > fileLimit) throw Error('Choose a file up to 1 MiB.')
    try {
      return new TextDecoder('utf-8', {fatal:true, ignoreBOM:true}).decode(await file.arrayBuffer())
    } catch {
      throw Error('Choose a UTF-8 text file.')
    }
  }

  function outputField(reply) {
    const field = textField('Script output (stdout)', reply, 'stdout')
    const row = el('div', 'mock-output')
    const browse = el('button', 'link', 'Load text')
    browse.title = 'Use previously saved stdout from a UTF-8 file'
    const input = el('input')
    input.type = 'file'
    input.hidden = true
    browse.onclick = () => { input.value = ''; input.click() }
    input.onchange = async () => {
      if (!input.files.length) return
      try {
        const text = await readText(input.files[0])
        if (!row.isConnected) return
        reply.stdout = text
        field.querySelector('textarea').value = text
        clearResults()
      } catch (error) {
        message(error.message, true)
      }
    }
    row.append(field, browse, input)
    return row
  }

  function selectField(label, choices, value, change) {
    const select = el('select')
    select.setAttribute('aria-label', label)
    for (const [key, text] of choices) select.add(new Option(text, key))
    select.value = value
    select.onchange = () => { change(select.value); clearResults() }
    return select
  }

  function sourceDetails(step) {
    const details = el('details', 'mock-source')
    const script = step.kind === 'script'
    const title = !script ? 'instruction' : step.describe ? 'brief' : 'script'
    const text = !script ? step.text : step.describe ? step.brief : step.script
    details.append(el('summary', '', 'View ' + title + (step.verify ? ' and check' : '')), el('pre', '', text))
    if (!script && step.tools.length) {
      details.append(el('p', 'hint', 'Sample answers replace the model. Optional tools do not run in offline tests.'))
      for (const tool of step.tools) details.append(toolDetails(tool))
    }
    if (step.verify) details.append(el('b', '', 'Python check'), el('pre', '', step.verify))
    return details
  }

  function scriptModeFor(reply) {
    if (reply.script === 'real') return 'real'
    return 'error' in reply ? 'error' : 'stdout'
  }
  function switchResponse(key, reply, mode) {
    const original = defaults.steps[key][0]
    const variants = otherResult.get(reply) ?? new Map()
    variants.set(scriptModeFor(reply), reply)
    if (mode === 'real') variants.set('previous', scriptModeFor(reply))
    const next = variants.get(mode) ?? (mode === 'error' ? {error:'Script failed'} :
      mode === 'real' ? {script:'real'} : {...original})
    if (mode !== 'error' && 'check' in original) next.check = reply.check ?? next.check ?? original.check
    if (sampleChecks.has(reply)) sampleChecks.set(next, sampleChecks.get(reply))
    otherResult.set(next, variants)
    return next
  }
  onClick('mock-mode', () => {
    const real = !realNames([tests[active]]).length
    for (const [key, card] of cards) {
      example.steps[key] = example.steps[key].map(item => {
        let reply = item
        if (real && card.step.kind === 'script' && !card.step.describe) reply = switchResponse(key, item, 'real')
        if (!real && item.script === 'real') reply = switchResponse(key, item, otherResult.get(item)?.get('previous') || 'stdout')
        if (real && 'check' in reply) sampleChecks.set(reply, reply.check)
        if (real && 'check' in reply) reply.check = 'real'
        if (!real && reply.check === 'real') reply.check = sampleChecks.get(item) ?? true
        return reply
      })
      drawReplies(key)
    }
    clearResults()
  })

  function drawReplies(key) {
    const {step, body} = cards.get(key)
    const replies = example.steps[key]
    const original = defaults.steps[key][0]
    const summary = body.parentElement.querySelector('.muted, .real-tag')
    const live = replies.some(r => r.script === 'real' || r.check === 'real')
    summary.className = live ? 'real-tag' : 'muted'
    summary.textContent = live ? 'Real Python' : step.kind === 'script' ? 'Mock' : 'Model'
    const names = inputNames(step)
    const bindings = [names.length && 'Takes ' + names.join(', '), step.output && 'Produces ' + step.output].filter(Boolean)
    body.replaceChildren(sourceDetails(step))
    if (bindings.length) body.append(el('p', 'hint', bindings.join(' · ')))
    if (original.answer === '') {
      body.append(el('p', 'hint', 'This instruction needs only an acknowledgement.'))
      return
    }
    replies.forEach((reply, i) => {
      const group = el('div', 'mock-reply')
      const line = el('div', 'row')
      line.append(el('b', 'grow', replies.length === 1 ? 'Response' : 'Response ' + (i+1)))
      if (step.kind === 'script') {
        const choices = [['stdout','Mock output'],['error','Fail script']]
        if (!step.describe || reply.script === 'real') choices.push(['real','Run real script'])
        line.append(selectField('Script result', choices, scriptModeFor(reply), next => {
          replies[i] = switchResponse(key, reply, next)
          drawReplies(key)
        }))
      }
      if (replies.length > 1) {
        const remove = el('button', 'square danger')
        remove.setAttribute('aria-label', 'Remove response ' + (i+1))
        remove.append(icon('trash'))
        remove.onclick = () => { replies.splice(i, 1); drawReplies(key); clearResults() }
        line.append(remove)
      }
      group.append(line)
      if (step.routes.length && 'stdout' in reply) {
        const routes = step.routes.map(([value, target]) => [value, value + ' → ' + target])
        group.append(selectField('Fill from result route', [['','Fill from result route…'], ...routes], '', value => {
          if (value) reply.stdout = value + '\n'
          drawReplies(key)
        }))
      }
      if ('error' in reply) group.append(textField('Error message', reply, 'error'))
      if ('stdout' in reply) group.append(outputField(reply))
      if (reply.script === 'real') group.append(el('p', 'hint real', 'The script supplies its actual stdout.'))
      if ('answer' in reply) group.append(textField('Model answer', reply, 'answer'))
      if ('check' in reply) {
        const check = el('label', 'row', 'Python check')
        const mode = reply.check === 'real' ? 'real' : reply.check ? 'pass' : 'fail'
        const options = [['pass','Mock pass'],['fail','Mock failure'],['real','Run real check']]
        check.append(selectField('Python check', options, mode, value => {
          if (value === 'real') sampleChecks.set(reply, reply.check)
          reply.check = value === 'real' ? 'real' : value === 'pass'
          drawReplies(key)
        }))
        group.append(check)
      }
      body.append(group)
    })
    const add = el('button', 'link', 'Add response')
    add.prepend(icon('plus'))
    add.onclick = () => {
      const last = replies.at(-1)
      const next = last.script === 'real' ? {...last} : {...original}
      if (last.check === 'real') next.check = 'real'
      replies.push(next)
      drawReplies(key)
      clearResults()
      const added = body.querySelector('.mock-reply:last-of-type')
      ;(added.querySelector('textarea') ?? added.querySelector('select')).focus()
    }
    body.append(add, el('p', 'hint', 'Each visit or retry takes the next response. The last repeats on later visits.'))
  }

  function showExpectation() {
    const area = id('mock-expectation')
    area.replaceChildren()
    if (!example.expect) return
    const top = el('div', 'row split-row')
    const remove = el('button', 'link', 'Clear')
    remove.onclick = () => { delete example.expect; showExpectation(); clearResults() }
    top.append(el('h3', '', 'Expected result'), remove)
    area.append(top, outcome(example.expect))
    if (example.expect.calls) area.append(el('p', 'hint', 'Includes the inputs and check data for each visit.'))
  }

  function visitName(key) {
    const card = cards.get(key)
    if (!card) return key
    return linkedTitle(card.step, card.step.title.trim() || 'Step ' + (card.index + 1))
  }

  function outcome(actual) {
    const summary = el('div', 'mock-outcome')
    summary.append(el('p', 'hint', actual.path.map(visitName).join(' → ')))
    if (actual.blocked) summary.append(el('b', '', 'Blocked at ' + actual.blocked))
    else if (actual.stdout === null) summary.append(el('b', '', 'Finished on a model step'))
    else summary.append(el('b', '', 'Final stdout'), el('pre', '', JSON.stringify(actual.stdout)))
    return summary
  }

  function captureScript(key, trace) {
    const visits = trace.filter(event => event.step === key)
    const replies = example.steps[key]
    const recorded = visits.map((event, i) => {
      const reply = replies[Math.min(i, replies.length-1)]
      if (!event.real_script) return structuredClone(reply)
      if (!('stdout' in event)) return {error:event.error}
      const sample = {stdout:event.stdout}
      if ('check' in reply) sample.check = reply.check
      return sample
    })
    example.steps[key] = recorded.concat(replies.slice(visits.length))
    drawReplies(key)
    clearResults()
    const card = cards.get(key).body.parentElement
    card.open = true
    card.scrollIntoView({block:'nearest'})
    message('Recorded script responses for ' + visitName(key) + '. Review the values before saving.')
  }

  function showReport(report, focus = true) {
    if (report.error) {
      id('mock-status').replaceChildren(labeled('mock-title problem', 'alert', 'Test failed'), el('p', 'hint', report.error))
      id('mock-trace').replaceChildren()
      return
    }
    const {passed, actual, trace} = report
    const status = id('mock-status')
    const text = example.expect ? (passed ? 'Matches expected result' : 'Result differs from expected') :
      passed ? 'Test complete' : 'Blocked at ' + visitName(trace.at(-1).step)
    status.replaceChildren(labeled('mock-title ' + (passed ? 'pass' : 'problem'), passed ? 'ok' : 'alert', text),
      outcome(actual))
    if (actual.blocked) status.append(el('p', 'hint', trace.at(-1).error))
    if (report.different_call) {
      const key = trace[report.different_call-1].step
      status.append(el('p', 'hint problem', 'Values differ at ' + visitName(key) + ' on visit ' + report.different_call + '.'))
    }
    if (!example.expect) {
      const keep = el('button', 'link', 'Use as expected result')
      keep.onclick = () => { example.expect = actual; showExpectation(); clearResults() }
      status.append(keep)
    }
    const events = id('mock-trace')
    events.replaceChildren(el('h3', '', 'Step trace'))
    for (const [index, event] of trace.entries()) {
      const card = cards.get(event.step)
      const block = el('details', 'mock-card ' + card.step.kind)
      const differs = report.different_call === index+1
      block.open = differs || Boolean(event.error) || trace.length === 1
      const summary = cardSummary(card)
      const badge = differs ? 'Mismatch' : event.error ? event.retry ? 'Retried' : 'Blocked' :
        event.real_script && event.real_check ? 'Real script & check' : event.real_script ? 'Real script' :
        event.real_check ? 'Real check' : 'Simulated'
      summary.querySelector('.muted').replaceWith(el('span', differs || event.error ? 'problem' : 'pass', badge))
      block.append(summary)
      const details = el('div', 'mock-event')
      const show = (name, value) => details.append(el('b', '', name), el('pre', '', JSON.stringify(value)))
      if (differs) {
        show('Expected call', example.expect.calls[index])
        const received = {...actual.calls[index]}
        if ('stdout' in example.expect.calls[index] && 'stdout' in event) received.stdout = event.stdout
        show('Actual call', received)
      }
      if (Object.keys(event.inputs).length) show('Inputs in argument order', event.inputs)
      if ('previous' in event) show('Previous result', event.previous)
      if ('stdout' in event) show(event.real_script ? 'Real script output' : 'Mock output', event.stdout)
      if ('answer' in event) show('Model answer', event.answer || 'Acknowledged')
      if ('check' in event) show((event.real_check ? 'Real' : 'Mock') + ' check ' +
        (event.check ? 'passed' : 'failed') + ' with stdin', event.stdin)
      if (event.error) details.append(el('p', 'problem', event.error))
      if (event.real_script) {
        const capture = el('button', 'link', 'Use results as mocks')
        capture.title = 'Replace this script’s recorded visits with their outputs and failures. Keep checks unchanged.'
        capture.onclick = () => captureScript(event.step, trace)
        details.append(capture)
      }
      const edit = el('button', 'link', 'Edit response')
      edit.onclick = () => {
        card.body.parentElement.open = true
        card.body.parentElement.querySelector('summary').focus()
        card.body.parentElement.scrollIntoView({block:'nearest'})
      }
      details.append(edit)
      block.append(details)
      events.append(block)
    }
    id('mock-results').scrollTop = 0
    if (focus) id('mock-results').focus({preventScroll:true})
  }

  function suiteData() {
    return {tests:tests.map(test => ({name:test.name.trim(), case:test.original ?? test.case}))}
  }

  function working(value) {
    locked = value
    dialog.querySelector('header').inert = value
    dialog.querySelector('.mock-body').inert = value
    for (const name of ['mock-run','suite-run','suite-store']) id(name).hidden = value
    id('mock-stop').hidden = !value || !job
    id('mock-stop').disabled = false
  }

  async function finishRun(result) {
    while (result.job) {
      job = result.job
      id('mock-stop').hidden = false
      message('Running ' + Math.max(result.number, 1) + ' of ' + result.total + ' · ' + (result.current || 'Starting Python…'))
      await new Promise(resolve => setTimeout(resolve, 100))
      result = await api('/mock/status', {job})
    }
    return result
  }

  async function runSelection(all) {
    const cases = all ? tests : [tests[active]]
    const approved = realNames(cases)
    if (approved.length) {
      const saveNote = dirty || !state.id ? 'Your current board will be saved as a local draft first.\n\n' : ''
      const modules = state.steps.flatMap(step => Object.keys(step.modules).map(name => 'shared/' + name + '.py'))
      const files = approved.map(path => path.slice('scripts/'.length)).concat(modules)
      const warning = 'Run real Python for ' + (all ? 'this suite' : 'this test') + '?\n\n' + saveNote +
        'Only run trusted code. Real Python can read and change local files. Each test uses a temporary folder. ' +
        'Standard network calls and child processes are blocked.\n\n' + files.join(', ')
      if (!confirm(warning)) return
      if (dirty || !state.id) await save('draft')
    }
    const mock = JSON.stringify(all ? suiteData() : example)
    for (const test of cases) delete test.report
    clearResults(false)
    suiteControls()
    message('Running ' + (all ? 'suite…' : 'test…'))
    let result
    try {
      const started = await api('/mock/run', {...draft, ...identity(), mock, approved})
      result = await finishRun(started)
    } catch (error) {
      id('mock-status').replaceChildren(labeled('mock-title problem', 'alert', 'Test stopped'), el('p', 'hint', error.message))
      throw error
    }
    if (all) {
      result.tests.forEach(({result}, i) => { tests[i].report = result })
      const failure = tests.findIndex(test => !test.report.passed)
      selectTest(failure >= 0 ? failure : active)
      message('Suite complete · ' + result.passed_count + ' passed · ' + result.failed_count + ' failed')
      return
    }
    tests[active].report = result
    suiteControls()
    message()
    showReport(result)
  }

  async function storeSuite() {
    const mock = JSON.stringify(suiteData())
    if (tests.length) await api('/mock/load', {...draft, mock})
    if (!state.id || dirty) await save('draft')
    const result = await api('/mock/store', {...draft, ...identity(), version, mock, clear:!tests.length})
    version = result.version
    edited = false
    for (const test of tests) test.name = test.name.trim()
    id('test-name').value = tests[active]?.name ?? ''
    suiteControls()
    message(tests.length ? 'Suite saved locally. Published skill files are unchanged.' : 'Suite removed.')
  }

  async function importTests(contents) {
    const result = await api('/mock/load', {...draft, mock:contents})
    if (!result.tests) return replaceCase(result)
    if ((edited || version) && !confirm('Replace the tests in this window? Choose Save suite to keep the new tests.')) return
    tests = result.tests
    edited = true
    selectTest(0)
  }

  async function exportTests(all) {
    const sample = all ? suiteData() : tests[active].original ?? example
    if (!tests.some(test => test.problem)) {
      await api('/mock/load', {...draft, mock:JSON.stringify(sample)})
    }
    download(sample, all)
  }

  async function submit(action) {
    if (locked) return
    working(true)
    try {
      await action()
    } catch (error) {
      message(error.message, true)
    } finally {
      job = ''
      working(false)
    }
  }
  function download(sample, all) {
    let blob = new Blob([JSON.stringify(sample, null, 2) + '\n'], {type:'application/json'})
    if (blob.size > fileLimit) blob = new Blob([JSON.stringify(sample)], {type:'application/json'})
    const link = el('a')
    link.href = URL.createObjectURL(blob)
    link.download = plan.slug + (all ? '.suite.json' : '.mock.json')
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 1000)
  }

  onClick('mock-run', () => submit(() => runSelection(false)))
  onClick('suite-run', () => submit(() => runSelection(true)))
  onClick('suite-store', () => submit(storeSuite))
  onClick('suite-export', () => submit(() => exportTests(true)))
  onClick('mock-save', () => submit(() => exportTests(false)))
  onClick('mock-stop', async () => {
    if (!job) return
    id('mock-stop').disabled = true
    try {
      await api('/mock/stop', {job})
    } catch (error) {
      message(error.message, true)
    }
  })
  onClick('mock-reset', () => {
    if (confirm('Replace the current responses and expected result with fresh samples?')) replaceCase(structuredClone(defaults))
  })
  onClick('mock-load', () => {
    id('mock-file').value = ''
    id('mock-file').click()
  })
  id('mock-file').onchange = async event => {
    const file = event.target.files[0]
    if (!file) return
    try {
      const contents = await readText(file)
      await submit(() => importTests(contents))
    } catch (error) {
      message(error.message, true)
    }
  }
})()
