// Drive the shipped editor over its real loopback API in a disposable browser.
(() => {
  const scenario = '{{scenario}}'
  const fail = error => { document.title = 'Failed ' + String(error) }
  window.addEventListener('error', e => fail(e.message))
  window.addEventListener('unhandledrejection', e => fail(e.reason))
  const edit = (field, value, event = 'input') => {
    field.value = value
    field.dispatchEvent(new Event(event))
  }
  const status = () => id('mock-status').querySelector('.mock-title').textContent
  const first = selector => id('mock-steps').querySelector(selector)
  const run = () => id('mock-run').onclick()
  const open = () => id('test-offline').onclick()
  async function load(text) {
    const file = new File([text], 'example.json')
    await id('mock-file').onchange({target:{files:[file]}})
  }

  async function test() {
    while (busy) await new Promise(resolve => setTimeout(resolve, 10))
    openSkill({mode:'edit', name:'Review an order', description:'', steps:[
      {title:'Read order', id:'read', script:"print('live')", verify:"print('checked')",
       inputs:['order'], output:'total'},
      {title:'Choose a path', script:"print('review')", inputs:['total'],
       routes:{review:'review', skip:'END'}},
      {id:'review', title:'Review the total', instruction:'Review this order.', inputs:['total']}
    ]}, 0)
    edit(id('script'), "print('unsaved')")
    const before = JSON.stringify(draftData())
    await open()
    if (!id('mock-dialog').open) throw Error(id('message').textContent)
    edit(id('mock-inputs').querySelector('textarea'), 'A-104')
    edit(first('textarea'), '42\n')
    if (scenario === 'output') {
      const file = new DataTransfer()
      file.items.add(new File(['Café 🍐\r\n'], 'previous-output.txt'))
      const picker = first('.mock-output input')
      picker.files = file.files
      await picker.onchange()
      await run()
      const event = id('mock-trace').children[1]
      return Array.from(event.querySelectorAll('pre')).slice(-2).map(pre => JSON.parse(pre.textContent))
    }
    if (scenario === 'mismatch') {
      await run()
      id('mock-status').querySelector('button').click()
      edit(first('textarea'), '43\n')
      await run()
      const firstEvent = id('mock-trace').querySelector('details')
      return [status(), firstEvent.open, firstEvent.querySelector('summary .problem').textContent,
              Array.from(firstEvent.querySelectorAll('pre')).slice(0, 2).map(pre => JSON.parse(pre.textContent).stdin)]
    }
    if (scenario === 'failure') {
      const mode = () => first('select[aria-label="Script result"]')
      edit(mode(), 'error', 'change')
      edit(first('textarea'), 'Cannot read order')
      await run()
      const error = id('mock-status').querySelector(':scope > p').textContent
      edit(mode(), 'stdout', 'change')
      return [error, first('textarea').value, first('.mock-source pre').textContent]
    }
    if (scenario === 'retry') {
      edit(first('select[aria-label="Python check"]'), 'fail', 'change')
      await run()
      const blocked = status()
      first('.mock-responses > button').click()
      edit(first('.mock-reply:last-of-type textarea'), 'corrected\n')
      await run()
      const events = id('mock-trace').children
      return [blocked, status(), events.length - 1, events[1].querySelector('summary .problem').textContent,
              events[3].querySelector('pre').textContent]
    }
    if (scenario === 'compare') {
      await run()
      id('mock-status').querySelector('button').click()
      await run()
      const matched = status()
      edit(first('select[aria-label="Fill from result route"]'), 'skip', 'change')
      await run()
      return [matched, status(), id('mock-trace').childElementCount - 1, id('mock-status').querySelector('pre').textContent]
    }
    if (scenario === 'load') {
      await load('{"inputs":{},"steps":{}}')
      const error = id('mock-note').textContent
      const preserved = first('textarea').value
      await load(JSON.stringify({inputs:{order:'B-304'}, steps:{
        read:[{stdout:'<img src=x>', check:true}], '2':[{stdout:'skip'}], review:[{answer:''}]
      }}))
      await run()
      return [error, preserved, first('textarea').value, status(), id('mock-trace').querySelectorAll('img').length]
    }
    if (scenario === 'save') {
      await run()
      id('mock-status').querySelector('button').click()
      let blob, name
      const create = URL.createObjectURL
      URL.createObjectURL = value => { blob = value; return create(value) }
      HTMLAnchorElement.prototype.click = function () { name = this.download }
      await id('mock-save').onclick()
      return [name, JSON.parse(await blob.text())]
    }
    await run()
    const result = [status(), id('mock-trace').children[2].querySelector('pre').textContent]
    const closed = new Promise(resolve => id('mock-dialog').addEventListener('close', resolve, {once:true}))
    id('mock-dialog').close()
    await closed
    await open()
    return [...result, first('textarea').value, dirty, JSON.stringify(draftData()) === before]
  }
  window.addEventListener('load', async () => {
    document.title = JSON.stringify(await test())
  })
})()
