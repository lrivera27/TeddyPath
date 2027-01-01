// These fixture responses never write a real skill. The browser runs the packaged editor controls.
window.fetch = async path => ({ok:true, json:async () => {
  if (path === '/location') return {saved:'folder:local'}
  if (path === '/plan') return {error:'Step 3: Broken check', field:'verify', step:3}
  if (path === '/skill/files') {
    const contents = {'SKILL.md':'Start', 'scripts/run.py':'pass', 'scripts/01-notes/GUIDE.md':'Read once',
      'scripts/01-notes/step-1.py':'print(42)', 'scripts/02-check/check-2.py':'assert True'}
    return {files:Object.keys(contents), contents, folders:{0:'scripts/01-notes', 1:'scripts/02-check'}}
  }
  return {root:'local', items:[], external:[], state:'offline'}
}})
window.addEventListener('error', e => { document.title = e.message })
window.addEventListener('unhandledrejection', e => { document.title = String(e.reason) })
window.addEventListener('load', async () => {
  const edit = (field, value) => {
    id(field).value = value
    id(field).dispatchEvent(new Event('input'))
  }
  const card = i => id('cards').children[i]
  const report = values => { document.title = values.join('|') }
  const group = (i, count, name) => {
    card(i).click()
    id('group-end').value = count
    id('group').click()
    edit('section-name', name)
    id('to-parent').click()
  }
  const ungroup = i => {
    card(i).click()
    id('to-parent').click()
    id('ungroup').click()
  }
  if (location.search === '?files') {
    openSkill({mode:'edit', name:'Notes', description:'', steps:['Read', 'Check']})
    id('show-files').click()
    await new Promise(resolve => setTimeout(resolve, 0))
    const tree = id('file-tree')
    const folded = tree.querySelectorAll('[data-folder][aria-expanded=false]').length
    tree.querySelector('[data-folder="scripts/01-notes"]').click()
    tree.querySelector('[data-path="scripts/01-notes/GUIDE.md"]').click()
    const guide = id('file-text').textContent
    edit('file-filter', 'check-2')
    tree.querySelector('[data-path]').click()
    report([folded, guide, id('file-count').textContent, id('file-path').textContent])
    return
  }
  if (location.search === '?opposite') {
    openSkill({mode:'edit', name:'Review', description:'', steps:[
      {id:'read', instruction:'Read.', section:{name:'Draft', count:1}},
      {script:'print("ok")', routes:{ok:'END', retry:'read'}, section:{name:'Check', count:1}},
    ], layout:[{x:0,y:0,section:{x:0,y:0}}, {x:0,y:0,section:{x:0,y:300}}]})
    const [down, up] = id('flow').children
    const x = group => group.querySelector('circle').getAttribute('cx')
    report([x(down) !== x(up), up.classList.contains('retry'), !down.classList.contains('retry')])
    return
  }
  if (location.search === '?cross') {
    openSkill({mode:'edit', name:'Route review', description:'', steps:[
      {id:'start', script:'print("fast")', routes:{fast:'middle', full:'first', skip:'done'}},
      {id:'first', instruction:'Compare.', next_step:'done'},
      {id:'middle', instruction:'Choose evidence.', next_step:'proof'},
      {id:'revise', instruction:'Correct.', next_step:'first'},
      {id:'proof', script:'print("ok")', routes:{ok:'done', retry:'revise'}},
      {id:'done', instruction:'Finish.'},
    ]})
    const original = JSON.stringify(definition())
    group(1, 2, 'Inspect')
    group(2, 2, 'Evidence')
    openSkill({...draftData(), mode:'edit'}, 0)
    const edges = id('flow').childElementCount
    const target = id('routes').querySelector('select').selectedOptions[0].text
    card(1).click()
    const links = id('section-targets')
    const count = links.childElementCount
    links.lastElementChild.click()
    const destination = [id('section-crumb').textContent, current().stepId]
    id('section-crumb').click()
    links.firstElementChild.click()
    const reverse = [id('section-crumb').textContent, current().stepId, id('next_step').value]
    const options = Array.from(id('next_step').options, item => item.text)
    id('to-parent').click()
    ungroup(2)
    ungroup(1)
    report([edges, target, count, ...destination, ...reverse, options.includes('Evidence · proof'),
      JSON.stringify(definition()) === original])
    return
  }
  if (location.search === '?loop') {
    openSkill({mode:'edit', name:'Repeat', description:'', steps:[
      'Prepare', 'Read', {instruction:'Check', loop_from:2, passes:3}, 'Report',
    ]})
    const before = JSON.stringify(definition())
    group(0, 2, 'Notes')
    group(1, 1, 'Review')
    card(1).click()
    card(0).click()
    const start = id('loop_from').selectedOptions[0].text
    id('section-crumb').click()
    id('section-targets').lastElementChild.click()
    const selected = current().number
    id('to-parent').click()
    ungroup(1)
    ungroup(0)
    report([start, selected, JSON.stringify(definition()) === before])
    return
  }
  if (location.search === '?flat') {
    const original = ['Read', {instruction:'Edit'}, {python:'Check'}, {script:'print(1)', verify:'pass'}]
    openSkill({mode:'edit', name:'Notes', description:'', steps:[...original]}, 0)
    const saved = draftData()
    report([JSON.stringify(saved.steps) === JSON.stringify(original), id('section-path').hidden,
      saved.layout.every(point => !('section' in point))])
    return
  }
  if (location.search === '?forms') {
    const original = ['Read', {instruction:'Edit'}, {python:'Check'}]
    openSkill({mode:'edit', name:'Notes', description:'', steps:[...original]})
    group(0, 1, 'Read')
    group(1, 2, 'Polish')
    openSkill({...draftData(), mode:'edit'})
    ungroup(1)
    ungroup(0)
    report([JSON.stringify(definition().steps) === JSON.stringify(original)])
    return
  }
  const steps = [
    {id:'start', script:'print("edit")', routes:{edit:'ask', skip:'done'}},
    {id:'ask', instruction:'Ask', output:'choice'},
    {id:'check', script:'print("ready")', inputs:['choice'], verify:'pass', routes:{ready:'done', retry:'ask'}},
    {id:'done', instruction:'Finish'},
  ]
  openSkill({mode:'edit', name:'Review', description:'', steps}, 1)
  if (location.search === '?new') {
    id('add-section').click()
    edit('section-name','Summary')
    edit('section-instruction','Use plain language.')
    card(0).click()
    edit('instruction','Write a note.')
    id('add').click()
    edit('instruction','Review it.')
    id('to-parent').click()
    const draft = draftData()
    openSkill({...draft, mode:'edit'})
    const count = id('cards').childElementCount
    card(4).click()
    report([count, id('section-crumb').textContent, id('section-instruction').value,
      id('add-section').hidden, id('cards').childElementCount, card(1).querySelector('strong').textContent])
    return
  }
  const before = JSON.stringify(definition())
  id('group-end').value = '2'
  id('group').click()
  const inside = id('flow').childElementCount
  id('to-parent').click()
  if (location.search === '?refresh') {
    const changed = definition()
    changed.steps.push('New step')
    const point = {x:90,y:230}
    board.position(1, point)
    refreshBoard({...changed, mode:'edit'})
    const kept = current()?.children && id('section-path').hidden && current().point.y === point.y
    card(1).click()
    refreshBoard({...definition(), mode:'edit'})
    report([kept, !id('section-path').hidden, id('cards').childElementCount, id('section-name').value])
    return
  }
  if (location.search === '?ungroup') {
    const draft = draftData()
    draft.layout = [{x:0,y:0}, {x:0,y:0,section:{x:400,y:64}}, {x:400,y:0}, {x:800,y:64}]
    openSkill({...draft, mode:'edit'})
    card(1).click()
    id('details').click()
    id('ungroup').click()
    const [, first, second, end] = layoutData().layout
    report([first.x, first.y, end.x, end.y, Math.abs(second.y - end.y) >= CARD.height,
      JSON.stringify(definition()) === before])
    return
  }
  if (location.search === '?group') {
    const outside = id('flow').childElementCount
    const hidden = !id('cards').textContent.includes('Ask')
    id('ungroup').click()
    report([inside, outside, hidden, id('cards').childElementCount, JSON.stringify(definition()) === before])
    return
  }
  if (location.search === '?validation') {
    await checkPlan(true)
    report([id('section-path').hidden, selected, id('problem').textContent, document.activeElement.id])
    return
  }
  const grouped = JSON.stringify(definition())
  const move = i => card(i).dispatchEvent(new KeyboardEvent('keydown', {key:'ArrowDown', bubbles:true}))
  move(1)
  board.scale(.85)
  const camera = id('world').style.transform
  const parent = card(1).style.transform
  card(1).click()
  move(0)
  const child = card(0).style.transform
  id('name-crumb').click()
  const returned = camera === id('world').style.transform && parent === card(1).style.transform
  openSkill({...draftData(), mode:'edit'})
  const reopened = parent === card(1).style.transform
  card(1).click()
  report([returned, reopened, child === card(0).style.transform, JSON.stringify(definition()) === grouped])
})
