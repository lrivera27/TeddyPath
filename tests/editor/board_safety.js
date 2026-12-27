// Keep all requests in this disposable page. Release the import only after testing both fields.
(() => {
  window.addEventListener('unhandledrejection', e => { document.title = String(e.reason) })
  window.addEventListener('error', e => { document.title = e.message })
  const scenario = location.search.slice(1)
  const failed = scenario === 'fail'
  const board = () => ({
    name:'Receipt', description:'Existing description', mode:'edit', installed:'receipt',
    steps:[{brief:'Print receipt'}], id:'receipt', revision:'before'
  })
  let started, finish, saved
  const pending = new Promise(resolve => { started = resolve })
  const response = new Promise(resolve => { finish = resolve })
  const reply = (data, ok = true) => ({ok, json:async () => data})
  window.fetch = async (path, options) => {
    if (path === '/location') return reply({saved:'folder:local'})
    if (path.startsWith('/skills?')) return reply({root:'local', items:[], external:[]})
    if (path === '/plan') return reply({files:[], format:'Guided workflow'})
    if (path === '/skill/save') {
      saved = {...JSON.parse(options.body), mode:'edit'}
      return reply(saved)
    }
    if (path !== '/skill/sync') return reply({state:'offline'})
    started()
    await response
    if (failed) return reply({error:'Missing implementation'}, false)
    return reply({...board(), revision:'after', steps:[{script:'print(42)'}]})
  }

  async function saveAndReopen() {
    openSkill({...board(), steps:[{script:"print('initial')"}]}, 0)
    id('script').value = "print('new code')\n"
    id('script').dispatchEvent(new Event('input'))
    id('describe').click()
    id('brief').value = 'New brief'
    id('brief').dispatchEvent(new Event('input'))
    await id('save-draft').onclick()
    const active = saved.steps[0]
    openSkill(saved, 0)
    const brief = id('brief').value
    id('write').click()
    return {active, brief, script:id('script').value}
  }

  async function importScripts() {
    openSkill(board(), 0)
    const request = id('sync').onclick()
    await pending
    id('brief').focus()
    const briefBlocked = document.activeElement !== id('brief')
    id('name-crumb').click()
    id('description').focus()
    const blocked = briefBlocked && document.activeElement !== id('description')
    document.body.dispatchEvent(new KeyboardEvent('keydown', {key:'Escape', bubbles:true}))
    finish()
    await request
    const source = id(failed ? 'brief' : 'script')
    source.focus()
    const editable = document.activeElement === source && !id('name-crumb').disabled && !id('save').disabled
    return {blocked, editable, source:source.value}
  }

  window.addEventListener('load', async () => {
    const result = scenario === 'draft' ? await saveAndReopen() : await importScripts()
    document.title = JSON.stringify(result)
  })
})()
