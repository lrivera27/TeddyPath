// These fixture responses never write a real skill. The browser runs the packaged editor controls.
window.fetch = async path => ({ok:true, json:async () => {
  if (path === '/location') return {saved:'folder:local'}
  if (path === '/plan') return {error:'Step 3: Broken check', field:'verify', step:3}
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
  if (location.search === '?flat') {
    const original = ['Read', {instruction:'Edit'}, {python:'Check'}, {script:'print(1)', verify:'pass'}]
    openSkill({mode:'edit', name:'Notes', description:'', steps:[...original]}, 0)
    const saved = draftData()
    report([JSON.stringify(saved.steps) === JSON.stringify(original), id('section-path').hidden,
      saved.layout.every(point => !('section' in point))])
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
