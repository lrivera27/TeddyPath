// Positions are just a view of the ordered steps. Only the inspector changes order.
const CARD = {width: 254, height: 174}
const GAP = {x: 82, y: 86}
const GRID = 22
const SNAP_RADIUS_PX = 10
const clamp = (value, min, max) => Math.max(min, Math.min(value, max))

function destinationsFor(steps) {
  // A section projects every incoming and outgoing edge onto its card.
  // IDs and decisions still belong to the individual steps.
  const groups = steps.map(step => step.children || [step])
  const ids = new Map()
  groups.forEach((group, i) => group.forEach(({stepId}) => {
    if (stepId && stepId !== 'END' && !ids.has(stepId)) ids.set(stepId, i)
  }))
  return groups.map((group, i) => {
    const targets = new Set()
    for (const step of group) {
      const names = step.routes.length ? step.routes.map(pair => pair[1]) : [step.next_step]
      for (const name of names) {
        const target = name ? ids.get(name) : step === group.at(-1) ? i + 1 : i
        if (steps[target] && target !== i) targets.add(target)
      }
    }
    return [...targets]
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

// Place the shortest spans closest to the cards. Disjoint spans can reuse a row.
const LANE_GAP = 22
const OUTER_MARGIN = 28

function outsidePort(card, outgoing, direction, span, length) {
  const stack = span.filter(p => (p.y-card.y)*direction > 0 && Math.abs(p.x-card.x) < CARD.width)
  const clear = !stack.some(p => Math.abs(p.x-card.x) <= CARD.width/2)
  const side = clear ? [0,direction] : outgoing ? sides.right : sides.left
  let turn = card.x + CARD.width/2
  if (side[0] > 0) turn = Math.max(card.x, ...stack.map(p => p.x)) + CARD.width
  if (side[0] < 0) turn = Math.min(card.x, ...stack.map(p => p.x))
  return {side, turn, outgoing, direction, length, y:card.y, dx:0, dy:0}
}

function planRoutes(edges, points) {
  const ports = new Map(), lanes = [], splits = new Map(), joins = new Map()
  function collect(groups, key, item) {
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key).push(item)
  }
  for (const edge of edges) {
    if (!edge.layered || edge.style === 'hidden') continue
    const a = edge.from.point, b = edge.to.point
    // Two sections can share a column even when one routes into the other.
    const adjacent = edge.change > 1 && (edge.from.children || edge.to.children) &&
      !points.some(p => p.x >= a.x + CARD.width && p.x <= b.x - CARD.width)
    if (edge.change === 1 || adjacent) {
      collect(splits,edge.from,edge)
      collect(joins,edge.to,edge)
      continue
    }
    const direction = Math.sign(edge.change)
    const span = points.filter(p => p.x + CARD.width > Math.min(a.x,b.x) &&
      p.x < Math.max(a.x,b.x) + CARD.width)
    const row = direction < 0 ? Math.min(...span.map(p => p.y)) - OUTER_MARGIN :
      Math.max(...span.map(p => p.y)) + CARD.height + OUTER_MARGIN
    const length = Math.abs(a.x-b.x)
    const exit = outsidePort(a,true,direction,span,length)
    const entry = outsidePort(b,false,direction,span,length)
    for (const port of [exit,entry]) {
      const key = [direction,port.side[0],port.turn].join(',')
      collect(ports,key,port)
    }
    edge.exit = exit
    edge.entry = entry
    edge.route = {direction, row, length, exit, entry}
    lanes.push(edge.route)
  }

  for (const group of splits.values()) spreadBranches(group,'to','exit')
  for (const group of joins.values()) spreadBranches(group,'from','entry')
  for (const group of ports.values()) spreadPorts(group)

  const occupied = []
  for (const route of lanes.sort((a,b) => a.length-b.length)) {
    const left = Math.min(route.exit.turn,route.entry.turn)
    const right = Math.max(route.exit.turn,route.entry.turn)
    const conflicts = occupied.filter(p => left <= p.right + LANE_GAP && right >= p.left - LANE_GAP)
    conflicts.sort((a,b) => route.direction*(a.row-b.row))
    for (const p of conflicts) {
      if (Math.abs(route.row-p.row) < LANE_GAP) route.row = p.row + route.direction*LANE_GAP
    }
    occupied.push({left,right,row:route.row})
  }
}

// Match the vertical order at both ends of a fan so adjacent branches don't cross at the tip.
function spreadBranches(group, neighbor, port) {
  if (group.length < 2) return
  group.sort((a,b) => a[neighbor].point.y-b[neighbor].point.y)
  const gap = Math.min(24, CARD.height*.65/(group.length-1))
  group.forEach((edge,i) => { edge[port] = {dx:0,dy:(i-(group.length-1)/2)*gap} })
}

function spreadPorts(group) {
  const {side:[side], direction} = group[0]
  const intervals = Math.max(1,group.length-1)
  if (side) {
    // Keep the shortest vertical runs nearest the stack and leave the center for forward links.
    group.sort((a,b) => direction*(b.y-a.y) || a.length-b.length)
    const gap = Math.min(16, (GAP.x-40)/intervals)
    group.forEach((p,i) => {
      p.turn += side*(20+i*gap)
      p.dy = direction*(24 + (group.length-1-i)*Math.min(18,40/intervals))
    })
    return
  }
  const order = p => p.length * direction * (p.outgoing ? -1 : 1)
  group.sort((a,b) => order(a)-order(b))
  const gap = Math.min(26, (CARD.width/2)/intervals)
  group.forEach((p,i) => {
    p.dx = (i-(group.length-1)/2)*gap
    p.turn += p.dx
  })
}

// Decision sides slope inward by 26px from the center tip to the top or bottom.
function portInset(step, dy) {
  return step.routes.length && !step.children ? Math.abs(dy)*26/(CARD.height/2) : 0
}

function outsidePath(x, y, u, v, {exit,entry,row}, straight) {
  const corners = [[exit.turn,row],[entry.turn,row]]
  if (exit.side[0]) corners.unshift([exit.turn,y])
  if (entry.side[0]) corners.push([entry.turn,v])
  if (straight) return ' L' + [...corners,[u,v]]
  const route = [[x,y], ...corners, [u,v]]
  const toward = (p,q) => p.map((n,i) => n + 12 * Math.sign(q[i]-n))
  return corners.map((p,i) => ' L' + toward(p,route[i]) + ' Q' + [p,toward(p,route[i+2])]).join('') + ' L' + [u,v]
}

const TRACE_PERIOD_MS = 1400
const TRACE_SPACING_PX = 360

// Walk incoming links once. A retry into the selection is a possible arrival,
// but following it backwards through the cycle would light up downstream steps.
function traceIncoming(edges, depth, selected, elapsed) {
  const incoming = depth.map(() => [])
  for (const edge of edges) {
    if (edge.style !== 'hidden') incoming[edge.target].push(edge)
  }
  const visited = new Set([selected])
  for (const step of visited) {
    for (const edge of incoming[step]) {
      const retry = depth[edge.source] >= depth[step]
      if (retry && step !== selected) continue
      if (!retry) visited.add(edge.source)
      edge.traced = true
      if (elapsed === null) continue
      const start = retry ? Math.max(0,depth[step]-1) : depth[edge.source]
      // Start every link immediately, including distant links on a long workflow.
      const phase = (start%2)*TRACE_PERIOD_MS/2
      edge.motion = {delay:-phase-elapsed, span:depth[step]-start || 1}
    }
  }
}

function movingTrace(path, motion) {
  const line = svg('path', {d:path, class:'trace'})
  // Each card advances the pulse by half a cycle. Add only whole cycles on
  // longer links so different branches still reach their join together.
  const length = line.getTotalLength()
  const phase = motion.span%2 ? .5 : 1
  const cycles = phase + Math.max(0,Math.round(length/TRACE_SPACING_PX-phase))
  const spacing = length/cycles
  const pulse = spacing*(cycles === .5 ? .5 : .32)
  line.style.strokeDasharray = [pulse,spacing-pulse].join(' ')
  line.style.setProperty('--pulse-start',pulse)
  line.style.setProperty('--pulse-end',pulse-spacing)
  line.style.animationDelay = motion.delay + 'ms'
  line.style.animationDuration = TRACE_PERIOD_MS + 'ms'
  return line
}

function flowLink({from, to, style, traced, motion, layered, route, exit, entry, pair}) {
  const group = svg('g', {class: traced ? 'traced' : ''})
  if (style === 'hidden') return group
  const a = from.point, b = to.point
  const dx = b.x - a.x, dy = b.y - a.y
  const horizontal = Math.abs(dx / CARD.width) >= Math.abs(dy / CARD.height)
  const auto = layered ? sides.right : horizontal ? [Math.sign(dx) || 1,0] : [0,Math.sign(dy)]
  if (route?.direction < 0 || pair < 0) group.classList.add('retry')
  // Separate opposite arrows between stacked section cards.
  if (pair) {
    const offset = 12 * pair
    exit = entry = horizontal ? {dx:0,dy:offset} : {dx:offset,dy:0}
  }
  const [sx,sy] = exit?.side || sides[from.connectors.outgoing] || auto
  const [tx,ty] = entry?.side || sides[to.connectors.incoming] || auto.map(v => -v)
  const x = a.x + (1 + sx) * CARD.width / 2 + (exit ? exit.dx - sx*portInset(from,exit.dy) : 0)
  const y = a.y + (1 + sy) * CARD.height / 2 + (exit?.dy || 0)
  const u = b.x + (1 + tx) * CARD.width / 2 + 6 * tx + (entry ? entry.dx - tx*portInset(to,entry.dy) : 0)
  const v = b.y + (1 + ty) * CARD.height / 2 + 6 * ty + (entry?.dy || 0)
  const bend = layered ? (u-x)/2 : clamp(Math.hypot(u-x,v-y) * .52, 24, 160)
  const start = 'M' + [x,y]
  let path = start + ' C' + [x+sx*bend,y+sy*bend,u+tx*bend,v+ty*bend,u,v]
  let ax = tx, ay = ty
  const straight = style === 'straight'
  if (straight) group.classList.add('straight')
  const blocked = (u-x)*sx + (v-y)*sy <= 0 || (x-u)*tx + (y-v)*ty <= 0
  if (route) {
    path = start + outsidePath(x,y,u,v,route,straight)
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
  if (motion) group.append(movingTrace(path,motion))
  return group
}

function sectionContent(section, invalid) {
  const steps = section.children
  const top = kindLabel('section')
  top.append(el('span', 'rank', cardRank(section)))
  const body = el('span', 'card-body')
  const checks = steps.filter(s => s.verify !== null).length
  const summary = stepCount(steps.length) + (checks ? ' · ' + checks + (checks === 1 ? ' check' : ' checks') : '')
  body.append(el('strong', '', section.title.trim() || 'Untitled section'), el('span', 'snippet', summary))
  const footer = el('span', 'port-info')
  if (invalid) footer.append(labeled('warning', 'alert', 'Needs attention'))
  else footer.append(stepPreviewIcons(steps.slice(0,3).map(step => step.kind), steps.length))
  const open = el('span', 'enter-section', 'Open')
  open.append(icon('arrow'))
  footer.append(open)
  return [top, body, footer]
}

function cardRank(step) {
  const number = String(step.number).padStart(2, '0')
  if (!step.children || step.children.length === 1) return number
  return number + '–' + String(step.children.at(-1).number).padStart(2, '0')
}

function cardContent(step, invalid) {
  if (step.children) return sectionContent(step, invalid)
  const top = kindLabel(step.kind)
  if (step.kind !== 'script' && step.tools?.length) {
    const tools = labeled('repeat tools-badge', 'tool', String(step.tools.length))
    tools.title = step.tools.map(tool => tool.name).join(', ')
    tools.setAttribute('aria-label', step.tools.length === 1 ? '1 tool' : step.tools.length + ' tools')
    top.append(tools)
  }
  if (step.routes?.length) top.append(labeled('repeat', 'line', String(step.routes.length)))
  if (step.loopStart) {
    const start = step.loopStart.number
    top.append(labeled('repeat', 'loop', (start === step.number ? '' : start + '–' + step.number + ' ') + '×' + step.passes))
  }
  top.append(el('span', 'rank', cardRank(step)))
  const body = el('span', 'card-body')
  const title = step.title.trim()
  const brief = step.kind === 'script' && step.describe
  const text = (brief ? step.brief : step.text).trim()
  const script = step.kind === 'script' && !brief
  const empty = script ? !step.script.trim() : !text
  const first = brief ? 'Explain to agent' : script ? 'step-' + step.number + '.py' : step.kind === 'python' ? 'Describe a task' : 'Write an instruction'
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

  load(steps, layout, snap = false, style = 'curved', camera = null) {
    this.snap = snap
    this.style = id('lines').value = style
    id('snap').setAttribute('aria-pressed', snap)
    this.steps = steps
    this.selected = this.invalid = -1
    this.traceStart = null
    this.tool(false)
    this.custom = this.place(steps, layout)
    this.draw()
    if (!camera || camera.fitted) return this.fit()
    Object.assign(this, camera)
    this.transform()
  }

  camera() {
    return {x:this.x, y:this.y, zoom:this.zoom, fitted:this.fitted}
  }

  point(x, y, snap = this.snap) {
    const unit = snap ? GRID : 1
    const align = n => clamp(Math.round(n/unit)*unit, -1e6, 1e6)
    return {x:align(x), y:align(y)}
  }

  arrange() {
    this.place(this.steps)
    this.custom = false
  }

  place(steps, layout) {
    const pitch = this.point(CARD.width + GAP.x, CARD.height + GAP.y)
    const targets = destinationsFor(steps)
    const points = isSequence(targets) ? arrangement(steps.length, pitch) : branchArrangement(targets, pitch)
    let custom = false
    steps.forEach((step, i) => {
      step.point = this.point(points[i].x, points[i].y)
      if (!layout?.[i]) return
      const {x,y,section,...connectors} = layout[i]
      if (x !== step.point.x || y !== step.point.y) custom = true
      step.point = {x,y}
      step.connectors = connectors
    })
    return custom
  }

  freePoint(x, y, occupied, snap = this.snap) {
    const point = this.point(x, y, snap)
    const pitch = CARD.height + GAP.y
    const direction = point.y + pitch * occupied.length > 1e6 ? -1 : 1
    while (occupied.some(s => s.point && Math.abs(s.point.x - point.x) < CARD.width + 10 &&
           Math.abs(s.point.y - point.y) < CARD.height + 10)) point.y += direction * pitch
    return this.point(point.x, point.y, snap)
  }

  // Adding a card must not reset a hand-arranged map.
  structure(selected) {
    this.traceStart = null
    if (!this.custom) this.arrange()
    const last = this.steps.at(-1)
    if (!last.point) {
      const previous = this.steps.at(-2).point
      last.point = this.freePoint(previous.x + CARD.width + GAP.x, previous.y, this.steps)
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
    button.classList.toggle('decision', !step.children && step.routes.length > 0)
    button.classList.toggle('blank', !step.children && !(step.kind === 'script' ? step.describe ? step.brief : step.script : step.text).trim())
    button.classList.toggle('selected', this.selected === i)
    button.classList.toggle('invalid', this.invalid === i)
    button.setAttribute('aria-pressed', this.selected === i)
    const routing = step.routes.length ? ', branches by result' : ''
    const label = step.children ? 'Open section, ' + step.title + ', ' + stepCount(step.children.length) :
      'Step ' + step.number + ', ' + kinds[step.kind].label + routing + ', ' + stepName(step, step.number - 1)
    button.setAttribute('aria-label', label)
    button.style.transform = 'translate(' + step.point.x + 'px,' + step.point.y + 'px)'
    button.replaceChildren(...cardContent(step, this.invalid === i))
  }

  lines() {
    const edges = []
    const targets = destinationsFor(this.steps)
    const sequence = isSequence(targets)
    const depth = sequence ? targets.map((_,i) => i) : branchColumns(targets).depth
    targets.forEach((next, i) => {
      for (const target of next) {
        const from = this.steps[i], to = this.steps[target]
        const change = sequence ? 0 : depth[target] - depth[i]
        const automatic = !sides[from.connectors.outgoing] && !sides[to.connectors.incoming]
        const layered = automatic && (to.point.x-from.point.x)*Math.sign(change) > CARD.width + 6
        const pair = automatic && !layered && (from.children || to.children) && targets[target].includes(i) ?
          Math.sign(change) : 0
        edges.push({from, to, source:i, target, change, layered, pair, style:from.connectors.line || this.style})
      }
    })
    planRoutes(edges, this.steps.map(step => step.point))
    if (this.selected >= 0) {
      const animate = this.traceStart !== null && !matchMedia('(prefers-reduced-motion: reduce)').matches
      traceIncoming(edges, depth, this.selected, animate ? document.timeline.currentTime-this.traceStart : null)
    }
    id('flow').replaceChildren(...edges.map(flowLink))
  }

  highlight(selected, invalid, replay = false) {
    if (selected === this.selected && invalid === this.invalid && !replay) return
    if (selected !== this.selected || replay) this.traceStart = replay && selected >= 0 ? document.timeline.currentTime : null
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
    this.world.style.setProperty('--wire-width', clamp(1.2/this.zoom, 2, 6))
    const grid = GRID * (!this.snap && this.zoom < .55 ? this.zoom * 2 : this.zoom)
    this.viewport.style.backgroundSize = grid + 'px ' + grid + 'px'
    this.viewport.style.backgroundPosition = (this.x-grid/2) + 'px ' + (this.y-grid/2) + 'px'
    id('percent').textContent = Math.round(this.zoom * 100) + '%'
  }

  fit() {
    const xs = this.steps.map(s => s.point.x), ys = this.steps.map(s => s.point.y)
    const flow = id('flow').getBBox()
    const left = Math.min(...xs, flow.width ? flow.x : Infinity)
    const top = Math.min(...ys, flow.height ? flow.y : Infinity)
    const width = Math.max(Math.max(...xs)+CARD.width, flow.width ? flow.x+flow.width : -Infinity) - left
    const height = Math.max(Math.max(...ys)+CARD.height, flow.height ? flow.y+flow.height : -Infinity) - top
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
