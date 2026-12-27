window.fetch = async path => ({ok:true, json:async () => path === '/location' ?
  {saved:'folder:local'} : {root:'local', items:[], external:[], state:'offline'}})
window.addEventListener('error', e => { document.title = e.message })
window.addEventListener('load', () => {
  // Fixed seed so failures replay with the same joins, retries and skips.
  let seed = 2718
  const pick = n => (seed = seed * 16807 % 2147483647) % n
  const steps = []
  for (let i = 0; i < 6; i++) {
    const routes = {}
    steps.push({id:'gate'+i, title:'Review stage '+(i+1), script:'print(1)', routes})
    for (const name of ['Design','Build','Test','Publish']) {
      const id = name+i
      routes[name] = id
      const paths = {next:'gate'+(i+1)}
      if (pick(3)) paths.retry = 'gate'+pick(i+1)
      steps.push({id, title:name+' '+(i+1), script:'print(1)', routes:paths})
    }
    routes.skip = 'gate'+(i+1+pick(6-i))
  }
  steps.push({id:'gate6', instruction:'Finish'})
  openSkill({mode:'edit',name:'Release',description:'',steps})
  id('arrange').click()
  const cards = layoutData().layout
  const bottom = Math.max(...cards.map(p => p.y+CARD.height))
  const paths = Array.from(id('flow').children, group => group.firstChild)
  const retries = paths.filter(path => path.getBBox().y < 0)
  const skips = paths.filter(path => path.getBBox().y+path.getBBox().height > bottom)
  function separated(routes, above) {
    const bounds = routes.map(path => path.getBBox())
    const lane = box => above ? box.y : box.y+box.height
    return bounds.every((a,i) => bounds.slice(i+1).every(b =>
      a.x+a.width <= b.x || b.x+b.width <= a.x || Math.abs(lane(a)-lane(b)) >= 12))
  }
  const ends = paths.map(path => {
    const p = path.getPointAtLength(path.getTotalLength())
    return [Math.round(p.x),Math.round(p.y)].join(',')
  })
  document.title = [cards.length,retries.length,skips.length,separated(retries,true),
                    separated(skips,false),new Set(ends).size === ends.length].join('|')
})
