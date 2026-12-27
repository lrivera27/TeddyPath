// Positions are just a view of the ordered steps. Only the inspector changes order.
const CARD = {width: 254, height: 174}
const GAP = {x: 82, y: 86}
const GRID = 22
const SNAP_RADIUS_PX = 10
const clamp = (value, min, max) => Math.max(min, Math.min(value, max))

function destinationsFor(steps) {
  const ids = new Map()
  steps.forEach(({stepId}, i) => {
    if (stepId && stepId !== 'END' && !ids.has(stepId)) ids.set(stepId, i)
  })
  return steps.map((step, i) => {
    const names = step.routes.length ? step.routes.map(pair => pair[1]) : [step.next_step]
    const targets = names.map(name => name ? ids.get(name) : i + 1)
    return [...new Set(targets)].filter(target => steps[target] && target !== i)
  })
}

function isSequence(targets) {
  return targets.every((next, i) => i === targets.length - 1 ? !next.length :
    next.length === 1 && next[0] === i + 1)
}

function arrangement(count, pitch) {
  const columns = count <= 3 ? count : count === 4 ? 2 : Math.ceil(Math.sqrt(count * 1.25))
  return Array.from({length: count}, (_, i) => {
    const row = Math.floor(i / columns)
    const col = row % 2 ? columns - 1 - i % columns : i % columns
    return {x: col * pitch.x, y: row * pitch.y}
  })
}

function branchColumns(targets) {
  // Keep route order within each column. A retry points to an ancestor and
  // must not push that ancestor into a later column.
  const visited = new Set(), active = new Set(), finished = []
  const forward = targets.map(() => [])
  function visit(i) {
    if (visited.has(i)) return
    visited.add(i)
    active.add(i)
    for (const target of targets[i]) {
      if (active.has(target)) continue
      forward[i].push(target)
      visit(target)
    }
    active.delete(i)
    finished.push(i)
  }
  targets.forEach((_, i) => visit(i))

  // A join belongs one column beyond its longest incoming path.
  const depth = targets.map(() => 0)
  for (const i of finished.reverse()) {
    for (const target of forward[i]) depth[target] = Math.max(depth[target], depth[i] + 1)
  }
  return {depth, visited}
}

function branchArrangement(targets, pitch) {
  const {depth, visited} = branchColumns(targets)
  const columns = []
  for (const i of visited) (columns[depth[i]] ??= []).push(i)
  const height = Math.max(...columns.map(column => column.length))
  const points = []
  columns.forEach((column, x) => {
    const offset = (height - column.length) / 2
    column.forEach((i, row) => { points[i] = {x:x * pitch.x, y:(offset + row) * pitch.y} })
  })
  return points
}

// Compare only immediate neighbors in the same row or column. Card order is irrelevant.
function equalSpacing(points, raw, axis, zoom) {
  const across = axis === 'x' ? 'y' : 'x'
  const size = axis === 'x' ? CARD.width : CARD.height
  const radius = Math.min(SNAP_RADIUS_PX / zoom, 32)
  const lane = points.filter(p => Math.abs(p[across] - raw[across]) <= radius)
    .sort((a,b) => a[axis] - b[axis])
  if (lane.length < 2) return null
  const before = lane.filter(p => p[axis] < raw[axis])
  const after = lane.slice(before.length)
  const candidates = []
  function consider(a, b, slot) {
    const pitch = (b[axis] - a[axis]) / (slot === 1 ? 2 : 1)
    if (pitch <= size || Math.abs(a[across]-b[across]) > radius) return
    const start = slot === 0 ? a[axis]-pitch : a[axis]
    const value = start + slot*pitch
    if (Math.abs(value) > 1e6 || Math.abs(value-raw[axis]) > radius) return
    const lanePosition = (a[across] + b[across])/2
    const point = {[axis]:value,[across]:lanePosition}
    if (points.some(p => Math.abs(p.x-point.x) < CARD.width && Math.abs(p.y-point.y) < CARD.height)) return
    candidates.push({axis, point, start, pitch, gap:pitch-size, distance:Math.hypot(raw.x-point.x, raw.y-point.y)})
  }
  const left = before.at(-1), right = after[0]
  if (before.length >= 2) consider(before.at(-2), left, 2)
  if (left && right) consider(left, right, 1)
  if (after.length >= 2) consider(right, after[1], 0)
  return candidates.sort((a,b) => a.distance-b.distance)[0]
}

function gapGuide(match, zoom) {
  const horizontal = match.axis === 'x'
  const group = svg('g', {})
  const across = horizontal ? match.point.y + CARD.height*.28 : match.point.x + CARD.width*.28
  const tick = 5 / zoom
  for (const n of [1,2]) {
    const end = match.start + n*match.pitch, start = end-match.gap
    const xy = (along, offset=0) => horizontal ? [along,across+offset] : [across+offset,along]
    const d = 'M'+xy(start)+' L'+xy(end)+' M'+xy(start,-tick)+' L'+xy(start,tick)+
      ' M'+xy(end,-tick)+' L'+xy(end,tick)
    group.append(svg('path',{d}))
    const [x,y] = xy((start+end)/2,-15/zoom)
    const label = svg('text',{x,y,'font-size':12/zoom,'stroke-width':4/zoom})
    label.textContent = Number(match.gap.toFixed(2))
    group.append(label)
  }
  return group
}

const sides = {top:[0,-1], bottom:[0,1], left:[-1,0], right:[1,0]}

// Route a pinned connection through the gap or around the two outside edges.
function detour(a, b, start, end, curved) {
  const [x,y] = start, [u,v] = end
  const routes = [[[x,v]], [[u,y]]]
  for (const col of [(x+u)/2, Math.min(a.x,b.x)-24, Math.max(a.x,b.x)+CARD.width+24])
    routes.push([[col,y],[col,v]])
  for (const row of [(y+v)/2, Math.min(a.y,b.y)-24, Math.max(a.y,b.y)+CARD.height+24])
    routes.push([[x,row],[u,row]])

  function clear([left,top], [right,bottom]) {
    return [a,b].every(card => Math.max(left,right) <= card.x || Math.min(left,right) >= card.x+CARD.width ||
      Math.max(top,bottom) <= card.y || Math.min(top,bottom) >= card.y+CARD.height)
  }
  const turns = routes.find(points => [...points,end].every((p,i) => clear(i ? points[i-1] : start,p))) || []
  if (!curved) return ' L' + [start,...turns,end]
  const points = [start,...turns,end]
  const midpoint = (p,q) => p.map((n,i) => (n+q[i])/2)
  return points.slice(1).map((p,i) => ' Q' + [points[i],midpoint(points[i],p)]).join('') + ' Q' + end + ' '
}

// Long jumps and retries use the space outside the occupied rows. Keep
// corners tight so the curves stay in the gaps between columns.
function outsidePath(x, y, u, v, span, straight, topExit, topEntry) {
  // Separate retries above the flow from forward shortcuts below it.
  const row = u < x ? Math.min(...span.map(p => p.y)) - 28 :
    Math.max(...span.map(p => p.y)) + CARD.height + 28
  // A card above a retry may have been dragged past the original column edge.
  const right = u < x ? Math.max(x, ...span.filter(p => p.y < y).map(p => p.x + CARD.width)) : x
  const left = u < x ? Math.min(u, ...span.filter(p => p.y < v).map(p => p.x - 6)) : u
  const exit = topExit ? x : right + 28, entry = topEntry ? u : left - 22
  const corners = [[exit,row],[entry,row]]
  if (!topExit) corners.unshift([exit,y])
  if (!topEntry) corners.push([entry,v])
  if (straight) return ' L' + [...corners,[u,v]]
  const route = [[x,y], ...corners, [u,v]]
  const toward = (p,q) => p.map((n,i) => n + 12 * Math.sign(q[i]-n))
  return corners.map((p,i) => ' L' + toward(p,route[i]) + ' Q' + [p,toward(p,route[i+2])]).join('') + ' L' + [u,v]
}

function columnTop(card, points) {
  return !points.some(p => Math.abs(p.x - card.x) < CARD.width / 2 && p.y < card.y)
}

function flowLink(from, to, style, active, points, columnChange) {
  const group = svg('g', {class: active ? 'active' : ''})
  if (style === 'hidden') return group
  const a = from.point, b = to.point
  const dx = b.x - a.x, dy = b.y - a.y
  const horizontal = Math.abs(dx / CARD.width) >= Math.abs(dy / CARD.height)
  // Use the arranged ports while these two cards still have a gap in the expected direction.
  const layered = dx * Math.sign(columnChange) > CARD.width + 6 &&
    !sides[from.connectors.outgoing] && !sides[to.connectors.incoming]
  const auto = layered ? sides.right : horizontal ? [Math.sign(dx) || 1,0] : [0,Math.sign(dy)]
  // A retry can go directly over the flow unless another branch is stacked above its port.
  const retry = layered && dx < 0
  const topExit = retry && columnTop(a, points)
  const topEntry = retry && columnTop(b, points)
  if (retry) group.classList.add('retry')
  const [sx,sy] = topExit ? sides.top : sides[from.connectors.outgoing] || auto
  const [tx,ty] = topEntry ? sides.top : sides[to.connectors.incoming] || auto.map(v => -v)
  const x = a.x + (1 + sx) * CARD.width / 2
  const y = a.y + (1 + sy) * CARD.height / 2
  const u = b.x + (1 + tx) * CARD.width / 2 + 6 * tx
  const v = b.y + (1 + ty) * CARD.height / 2 + 6 * ty
  const bend = layered ? (u-x)/2 : clamp(Math.hypot(u-x,v-y) * .52, 24, 160)
  const start = 'M' + [x,y]
  let path = start + ' C' + [x+sx*bend,y+sy*bend,u+tx*bend,v+ty*bend,u,v]
  let ax = tx, ay = ty
  const straight = style === 'straight'
  if (straight) group.classList.add('straight')
  const blocked = (u-x)*sx + (v-y)*sy <= 0 || (x-u)*tx + (y-v)*ty <= 0
  if (layered && (retry || columnChange > 1)) {
    const span = points.filter(p => p.x + CARD.width > Math.min(a.x,b.x) &&
      p.x < Math.max(a.x,b.x) + CARD.width)
    path = start + outsidePath(x,y,u,v,span,straight,topExit,topEntry)
  } else if (blocked) {
    const route = detour(a,b,[x+sx*24,y+sy*24],[u+tx*18,v+ty*18],!straight)
    path = start + route + (straight ? ' L' : '') + [u,v]
  } else if (straight) {
    const length = Math.hypot(x-u,y-v)
    ax = (x-u)/length
    ay = (y-v)/length
    path = start + ' L' + [u,v]
  }
  const arrow = 'M' + [u+ax*7-ay*5,v+ay*7+ax*5] + ' L' + [u,v,u+ax*7+ay*5,v+ay*7-ax*5]
  group.append(svg('path', {d:path}), svg('circle', {cx:x, cy:y, r:4}), svg('path', {d:arrow}))
  return group
}

function cardContent(step, index, invalid, steps) {
  const top = kindLabel(step.kind)
  if (step.routes?.length) top.append(labeled('repeat', 'line', String(step.routes.length)))
  if (step.loopStart) {
    const start = steps.indexOf(step.loopStart) + 1
    top.append(labeled('repeat', 'loop', (start === index+1 ? '' : start + '–' + (index+1) + ' ') + '×' + step.passes))
  }
  top.append(el('span', 'rank', String(index + 1).padStart(2, '0')))
  const body = el('span', 'card-body')
  const title = step.title.trim()
  const brief = step.kind === 'script' && step.describe
  const text = (brief ? step.brief : step.text).trim()
  const script = step.kind === 'script' && !brief
  const empty = script ? !step.script.trim() : !text
  const first = brief ? 'Explain to agent' : script ? 'step-' + (index + 1) + '.py' : step.kind === 'python' ? 'Describe a task' : 'Write an instruction'
  const lines = step.script.trim().split('\n').length
  const description = script ? (title ? first + ' · ' : '') + lines + (lines === 1 ? ' line' : ' lines') : text
  if (!title && !script && text) body.classList.add('no-title')
  body.append(el('strong', '', title || (script || empty ? first : text)))
  if (empty) body.append(el('span', 'snippet', script ? 'Paste or import a .py file' : 'Select this card to edit the step.'))
  else if (title || script) body.append(el('span', 'snippet', description))

  const footer = el('span', 'port-info')
  const inputs = inputNames(step)
  if (brief && !invalid) footer.append(labeled('refine', 'python', 'Agent'))
  if (invalid) footer.append(labeled('warning', 'alert', 'Needs attention'))
  if (!invalid && inputs.length) {
    const port = el('span')
    port.title = 'Inputs: ' + inputs.join(', ')
    port.append(icon('incoming'), el('code', '', inputs[0] + (inputs.length > 1 ? ' +' + (inputs.length-1) : '')))
    footer.append(port)
  }
  if (!invalid && step.output.trim()) {
    const port = el('span')
    port.title = 'Output: ' + step.output.trim()
    port.append(icon('outgoing'), el('code', '', step.output.trim()))
    footer.append(port)
  }
  if (step.verify !== null) footer.append(labeled('verified', 'shield', 'Check'))
  else footer.append(labeled('grip', 'grip', ''))
  return [top, body, footer]
}

class Board {
  constructor(onSelect, onLayout) {
    this.onSelect = onSelect
    this.onLayout = onLayout
    this.viewport = id('viewport')
    this.world = id('world')
    this.world.style.setProperty('--card-width', CARD.width + 'px')
    this.world.style.setProperty('--card-height', CARD.height + 'px')
    this.steps = []
    this.zoom = 1
    this.x = this.y = 0
    this.touches = new Map()
    this.viewport.onpointerdown = e => this.down(e)
    this.viewport.onpointermove = e => this.move(e)
    this.viewport.onpointerup = e => this.up(e)
    this.viewport.onpointercancel = e => this.up(e, true)
    this.viewport.onkeydown = e => this.arrows(e)
    this.viewport.addEventListener('wheel', e => {
      e.preventDefault()
      const rect = this.viewport.getBoundingClientRect()
      const delta = e.deltaY * (e.deltaMode ? 16 : 1)
      this.scale(this.zoom * Math.exp(-clamp(delta, -200, 200) * (e.ctrlKey ? .009 : .0016)),
                 e.clientX - rect.left, e.clientY - rect.top)
    }, {passive: false})
    id('select').onclick = () => this.tool(false)
    id('hand').onclick = () => this.tool(true)
    id('in').onclick = () => this.scale(this.zoom * 1.2)
    id('out').onclick = () => this.scale(this.zoom / 1.2)
    id('percent').onclick = () => this.scale(1)
    id('fit').onclick = () => this.fit()
    id('snap').onclick = () => {
      this.snap = !this.snap
      id('snap').setAttribute('aria-pressed', this.snap)
      this.transform()
      this.onLayout()
    }
    id('lines').onchange = e => {
      this.style = e.target.value
      this.lines()
      this.onLayout()
    }
    id('arrange').onclick = () => {
      this.arrange()
      this.draw()
      this.fit()
      this.onLayout()
    }
    new ResizeObserver(() => this.resize()).observe(this.viewport)
  }

  load(steps, layout, snap = false, style = 'curved') {
    this.snap = snap
    this.style = id('lines').value = style
    id('snap').setAttribute('aria-pressed', snap)
    this.steps = steps
    this.selected = this.invalid = -1
    this.tool(false)
    this.arrange()
    if (layout) {
      this.custom = steps.some(({point}, i) => point.x !== layout[i].x || point.y !== layout[i].y)
      steps.forEach((step, i) => {
        const {x,y,...connectors} = layout[i]
        step.point = {x,y}
        step.connectors = connectors
      })
    }
    this.draw()
    this.fit()
  }

  point(x, y, snap = this.snap) {
    const unit = snap ? GRID : 1
    const align = n => clamp(Math.round(n/unit)*unit, -1e6, 1e6)
    return {x:align(x), y:align(y)}
  }

  arrange() {
    const pitch = this.point(CARD.width + GAP.x, CARD.height + GAP.y)
    const targets = destinationsFor(this.steps)
    const points = isSequence(targets) ? arrangement(this.steps.length, pitch) : branchArrangement(targets, pitch)
    this.steps.forEach((step, i) => { step.point = this.point(points[i].x, points[i].y) })
    this.custom = false
  }

  // Adding a card must not reset a hand-arranged map.
  structure(selected) {
    if (!this.custom) this.arrange()
    const last = this.steps.at(-1)
    if (!last.point) {
      const previous = this.steps.at(-2).point
      const point = {x: previous.x + CARD.width + GAP.x, y: previous.y}
      while (this.steps.some(s => s.point && Math.abs(s.point.x - point.x) < CARD.width + 10 &&
              Math.abs(s.point.y - point.y) < CARD.height + 10)) point.y += CARD.height + GAP.y
      last.point = this.point(point.x, point.y)
    }
    this.selected = selected
    this.invalid = -1
    this.draw()
    this.fit()
  }

  draw() {
    id('guides').replaceChildren()
    const nodes = this.steps.map((step, i) => {
      const button = el('button', 'card')
      button.dataset.index = i
      button.onclick = e => { if (e.detail === 0) this.onSelect(i, true) }
      button.onfocus = () => { if (!this.gesture) this.reveal(i) }
      this.renderCard(i, button)
      return button
    })
    id('cards').replaceChildren(...nodes)
    this.lines()
  }

  renderCard(i, button = id('cards').children[i]) {
    const step = this.steps[i]
    button.className = 'card ' + step.kind
    button.classList.toggle('decision', step.routes.length > 0)
    button.classList.toggle('blank', !(step.kind === 'script' ? step.describe ? step.brief : step.script : step.text).trim())
    button.classList.toggle('selected', this.selected === i)
    button.classList.toggle('invalid', this.invalid === i)
    button.setAttribute('aria-pressed', this.selected === i)
    const routing = step.routes.length ? ', branches by result' : ''
    button.setAttribute('aria-label', 'Step ' + (i + 1) + ', ' + kinds[step.kind].label + routing + ', ' + stepName(step, i))
    button.style.transform = 'translate(' + step.point.x + 'px,' + step.point.y + 'px)'
    button.replaceChildren(...cardContent(step, i, this.invalid === i, this.steps))
  }

  link(i, target, points, columnChange) {
    const style = this.steps[i].connectors.line || this.style
    return flowLink(this.steps[i], this.steps[target], style, i === this.selected || target === this.selected,
                    points, columnChange)
  }

  lines() {
    const links = []
    const targets = destinationsFor(this.steps)
    // Dragging changes coordinates, not which edges are retries or shortcuts.
    const depth = isSequence(targets) ? null : branchColumns(targets).depth
    const points = this.steps.map(step => step.point)
    targets.forEach((next, i) => {
      for (const target of next) links.push(this.link(i, target, points, depth ? depth[target] - depth[i] : 0))
    })
    id('flow').replaceChildren(...links)
  }

  highlight(selected, invalid) {
    if (selected === this.selected && invalid === this.invalid) return
    const redraw = new Set([this.selected, this.invalid, selected, invalid])
    this.selected = selected
    this.invalid = invalid
    for (const i of redraw) if (this.steps[i]) this.renderCard(i)
    this.lines()
  }

  tool(pan) {
    this.pan = pan
    this.viewport.classList.toggle('hand', pan || this.space)
    id('select').setAttribute('aria-pressed', !pan)
    id('hand').setAttribute('aria-pressed', pan)
  }

  resize() {
    const {clientWidth: w, clientHeight: h} = this.viewport
    if (!w || !h || !this.steps.length) return
    if (w === this.width && h === this.height) return
    if (this.fitted || !this.width) return this.fit()
    this.x += (w - this.width) / 2
    this.y += (h - this.height) / 2
    this.transform()
  }

  transform() {
    this.width = this.viewport.clientWidth
    this.height = this.viewport.clientHeight
    this.world.style.transform = 'translate(' + this.x + 'px,' + this.y + 'px) scale(' + this.zoom + ')'
    const grid = GRID * (!this.snap && this.zoom < .55 ? this.zoom * 2 : this.zoom)
    this.viewport.style.backgroundSize = grid + 'px ' + grid + 'px'
    this.viewport.style.backgroundPosition = (this.x-grid/2) + 'px ' + (this.y-grid/2) + 'px'
    id('percent').textContent = Math.round(this.zoom * 100) + '%'
  }

  fit() {
    const xs = this.steps.map(s => s.point.x), ys = this.steps.map(s => s.point.y)
    const left = Math.min(...xs), top = Math.min(...ys)
    const width = Math.max(...xs) - left + CARD.width, height = Math.max(...ys) - top + CARD.height
    const w = this.viewport.clientWidth, h = this.viewport.clientHeight
    if (!w || !h) return
    this.zoom = Math.min(Math.max(w - 74, w * .7) / width, Math.max(h - 180, h * .5) / height, 1)
    this.x = Math.round((w - width * this.zoom) / 2 - left * this.zoom)
    this.y = Math.round((h - height * this.zoom) / 2 - top * this.zoom)
    this.fitted = true
    this.transform()
  }

  scale(value, x = this.width / 2, y = this.height / 2) {
    const zoom = clamp(value, .08, 2.5)
    this.x = x - (x - this.x) * zoom / this.zoom
    this.y = y - (y - this.y) * zoom / this.zoom
    this.zoom = zoom
    this.fitted = false
    this.transform()
  }

  reveal(i) {
    // Opening the inspector can shrink the board before ResizeObserver fires.
    if (this.width !== this.viewport.clientWidth) this.resize()
    const point = this.steps[i].point
    const x = this.x + point.x * this.zoom, y = this.y + point.y * this.zoom
    if (x >= 8 && x + CARD.width * this.zoom <= this.width - 8 &&
        y >= 68 && y + CARD.height * this.zoom <= this.height - 68) return
    this.x = this.width / 2 - (point.x + CARD.width / 2) * this.zoom
    this.y = this.height / 2 - (point.y + CARD.height / 2) * this.zoom
    this.fitted = false
    this.transform()
  }

  dragPoint(index, raw, free) {
    const guides = id('guides')
    guides.replaceChildren()
    if (free) return this.point(raw.x,raw.y,false)
    if (!this.snap || this.steps.length < 3) return this.point(raw.x,raw.y)
    const points = this.steps.filter((_,i) => index !== i).map(step => step.point)
    const matches = ['x','y'].map(axis => equalSpacing(points, raw, axis, this.zoom))
      .filter(Boolean).sort((a,b) => a.distance-b.distance)
    if (!matches.length) return this.point(raw.x,raw.y)
    const target = matches[0].point
    for (const match of matches) {
      if (match.point.x === target.x && match.point.y === target.y) guides.append(gapGuide(match,this.zoom))
    }
    return target
  }

  position(i, point) {
    this.custom = true
    this.fitted = false
    this.steps[i].point = point
    id('cards').children[i].style.transform = 'translate(' + point.x + 'px,' + point.y + 'px)'
    this.lines()
  }

  arrows(e) {
    const direction = {ArrowUp:[0,-1], ArrowDown:[0,1], ArrowLeft:[-1,0], ArrowRight:[1,0]}[e.key]
    if (!direction || e.altKey || e.ctrlKey || e.metaKey) return
    e.preventDefault()
    const [dx, dy] = direction.map(v => v * (e.shiftKey ? 48 : 12))
    const i = Number(e.target.closest('.card')?.dataset.index)
    if (this.steps[i] && !this.pan) {
      const point = this.steps[i].point
      const unit = this.snap ? GRID/12 : 1
      this.position(i, this.point(point.x + dx*unit, point.y + dy*unit))
      this.reveal(i)
      this.onLayout()
      return
    }
    this.x -= dx * 3
    this.y -= dy * 3
    this.fitted = false
    this.transform()
  }

  down(e) {
    if (e.button !== 0 && e.button !== 1) return
    e.preventDefault()
    this.viewport.setPointerCapture(e.pointerId)
    this.touches.set(e.pointerId, e)
    if (this.touches.size > 1) {
      id('guides').replaceChildren()
      if (this.gesture?.moved && this.gesture.index >= 0) this.onLayout()
      this.gesture = null
      this.pinch = this.distance()
      return
    }
    const card = e.target.closest('.card')
    const index = card && !this.pan && !this.space && e.button === 0 ? Number(card.dataset.index) : -1
    const origin = index < 0 ? {x:this.x, y:this.y} : {...this.steps[index].point}
    this.gesture = {index, origin, x:e.clientX, y:e.clientY, moved:false, background:!card && !this.space && !this.pan}
    const target = index < 0 ? this.viewport : card
    target.focus({preventScroll:true})
  }

  distance() {
    const [a,b] = this.touches.values()
    return Math.max(1, Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY))
  }

  move(e) {
    if (!this.touches.has(e.pointerId)) return
    this.touches.set(e.pointerId, e)
    if (this.touches.size === 2) {
      const [a,b] = this.touches.values()
      const rect = this.viewport.getBoundingClientRect()
      const distance = this.distance()
      this.scale(this.zoom * distance / this.pinch,
                 (a.clientX+b.clientX)/2 - rect.left, (a.clientY+b.clientY)/2 - rect.top)
      this.pinch = distance
      return
    }
    const g = this.gesture
    if (!g) return
    const dx = e.clientX - g.x, dy = e.clientY - g.y
    if (!g.moved && Math.hypot(dx, dy) < 4) return
    g.moved = true
    this.viewport.classList.add('moving')
    if (g.index >= 0) {
      const raw = {x:g.origin.x + dx / this.zoom, y:g.origin.y + dy / this.zoom}
      return this.position(g.index, this.dragPoint(g.index,raw,e.altKey))
    }
    this.x = g.origin.x + dx
    this.y = g.origin.y + dy
    this.fitted = false
    this.transform()
  }

  up(e, cancelled = false) {
    id('guides').replaceChildren()
    this.touches.delete(e.pointerId)
    this.viewport.classList.remove('moving')
    const g = this.gesture
    this.gesture = null
    if (!g) return
    if (g.moved && g.index >= 0) this.onLayout()
    if (cancelled || g.moved) return
    if (g.index >= 0 || (g.background && !id('inspector').hidden)) this.onSelect(g.index, false)
  }
}
