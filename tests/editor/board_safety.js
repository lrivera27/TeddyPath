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
    if (path === '/skill/inspect') return reply({revision:JSON.parse(options.body).since})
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

  async function attachTool() {
    openSkill({...board(), steps:[{instruction:'Inspect builds.', inputs:['project']}, 'Finish']}, 0)
    id('add-tool').click()
    const transfer = new DataTransfer()
    transfer.items.add(new File(["print('sample')"], 'build_details.py'))
    id('tool-file').files = transfer.files
    await id('tool-file').onchange()
    id('tool-description').value = 'Look up a build.'
    id('tool-arguments').value = 'build_id'
    id('tool-input-list').querySelector('button').click()
    id('apply-tool').click()
  }

  async function editTools() {
    await attachTool()
    if (scenario === 'toolDraft') document.querySelector('[data-type=script]').click()
    await id('save-draft').onclick()
    const active = saved.steps[0]
    openSkill(saved, 0)
    if (scenario === 'toolDraft') {
      const hidden = id('tools').hidden
      document.querySelector('[data-type=instruction]').click()
      return {hidden, active, restored:definition().steps[0].tools[0].name}
    }
    if (scenario === 'toolCopy') {
      selectStep(1)
      id('copy-tool').selectedIndex = 1
      id('copy-tool').dispatchEvent(new Event('change'))
      const missing = id('tool-binding-hint').textContent.includes('project')
      id('tool-input-list').querySelector('button').click()
      id('tool-script').value = "print('second')"
      id('apply-tool').click()
      const [first, second] = definition().steps
      return {missing, original:first.tools[0].script, copy:second.tools[0]}
    }
    if (scenario === 'toolRemove') {
      window.confirm = () => true
      id('tool-list').querySelector('.danger').click()
      return {step:definition().steps[0], count:id('tool-list').childElementCount}
    }
    id('tool-list').querySelector('.grow').click()
    const signature = id('tool-signature').textContent
    const code = id('tool-script').value
    id('expand-tool').click()
    id('code-text').value = 'print(42)'
    id('apply-code').click()
    id('apply-tool').click()
    id('later').click()
    return {signature, code, tool:definition().steps[1].tools[0],
            badge:id('cards').children[1].querySelector('.tools-badge').textContent}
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
    const result = scenario.startsWith('tool') ? await editTools() :
      scenario === 'draft' ? await saveAndReopen() : await importScripts()
    document.title = JSON.stringify(result)
  })
})()
