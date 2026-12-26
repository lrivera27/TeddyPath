// Positions are just a view of the ordered steps. Only the inspector changes order.
const CARD = {width: 254, height: 174}
const GAP = {x: 82, y: 86}
const clamp = (value, min, max) => Math.max(min, Math.min(value, max))

function arrangement(count) {
  const columns = count <= 3 ? count : count === 4 ? 2 : Math.ceil(Math.sqrt(count * 1.25))
  return Array.from({length: count}, (_, i) => {
    const row = Math.floor(i / columns)
    const col = row % 2 ? columns - 1 - i % columns : i % columns
    return {x: col * (CARD.width + GAP.x), y: row * (CARD.height + GAP.y)}
  })
}

function flowLink(a, b, active) {
  const dx = b.x - a.x, dy = b.y - a.y
  const horizontal = Math.abs(dx / CARD.width) >= Math.abs(dy / CARD.height)
  const sx = horizontal ? Math.sign(dx) : 0
  const sy = horizontal ? 0 : Math.sign(dy)
  const x = a.x + (1 + sx) * CARD.width / 2
  const y = a.y + (1 + sy) * CARD.height / 2
  const u = b.x + (1 - sx) * CARD.width / 2 - 5 * sx
  const v = b.y + (1 - sy) * CARD.height / 2 - 5 * sy
  const bend = Math.max(6, Math.abs(horizontal ? u - x : v - y) * .52)
  const path = 'M' + [x,y] + ' C' + [x + sx*bend, y + sy*bend, u - sx*bend, v - sy*bend, u, v]
  const arrow = 'M' + [u - sx*7 - sy*5, v - sy*7 - sx*5] + ' L' + [u,v,u - sx*7 + sy*5,v - sy*7 + sx*5]
  const group = svg('g', {class: active ? 'active' : ''})
  group.append(svg('path', {d: path}), svg('circle', {cx: x, cy: y, r: 4}), svg('path', {d: arrow}))
  return group
}

function cardContent(step, index, invalid) {
  const top = kindLabel(step.kind)
  top.append(el('span', 'rank', String(index + 1).padStart(2, '0')))
  const body = el('span', 'card-body')
  const title = step.title.trim()
  const text = step.text.trim()
  const script = step.kind === 'script'
  const empty = script ? !step.script.trim() : !text
  const first = script ? 'step-' + (index + 1) + '.py' : step.kind === 'python' ? 'Describe a task' : 'Write an instruction'
  const lines = step.script.trim().split('\n').length
  const description = script ? (title ? first + ' · ' : '') + lines + (lines === 1 ? ' line' : ' lines') : text
  if (!title && !script && text) body.classList.add('no-title')
  body.append(el('strong', '', title || (script || empty ? first : text)))
  if (empty) body.append(el('span', 'snippet', script ? 'Paste or import a .py file' : 'Select this card to edit the step.'))
  else if (title || script) body.append(el('span', 'snippet', description))

  const footer = el('span', 'port-info')
  const inputs = inputNames(step)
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
    id('arrange').onclick = () => {
      this.arrange()
      this.draw()
      this.fit()
      this.onLayout()
    }
    new ResizeObserver(() => this.resize()).observe(this.viewport)
  }

  load(steps, layout) {
    this.steps = steps
    this.selected = this.invalid = -1
    this.tool(false)
    this.arrange()
    if (layout) {
      this.custom = steps.some(({point}, i) => point.x !== layout[i].x || point.y !== layout[i].y)
      steps.forEach((step, i) => { step.point = {...layout[i]} })
    }
    this.draw()
    this.fit()
  }

  arrange() {
    const points = arrangement(this.steps.length)
    this.steps.forEach((step, i) => { step.point = points[i] })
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
      last.point = point
    }
    this.selected = selected
    this.invalid = -1
    this.draw()
    this.fit()
  }

  draw() {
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
    button.classList.toggle('blank', !(step.kind === 'script' ? step.script : step.text).trim())
    button.classList.toggle('selected', this.selected === i)
    button.classList.toggle('invalid', this.invalid === i)
    button.setAttribute('aria-pressed', this.selected === i)
    button.setAttribute('aria-label', 'Step ' + (i + 1) + ', ' + kinds[step.kind].label + ', ' + stepName(step, i))
    button.style.transform = 'translate(' + step.point.x + 'px,' + step.point.y + 'px)'
    button.replaceChildren(...cardContent(step, i, this.invalid === i))
  }

  link(i) {
    return flowLink(this.steps[i].point, this.steps[i+1].point, i === this.selected || i+1 === this.selected)
  }

  lines() {
    id('flow').replaceChildren(...this.steps.slice(1).map((_, i) => this.link(i)))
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
    if (this.fitted || !this.width) return this.fit()
    this.x += (w - this.width) / 2
    this.y += (h - this.height) / 2
    this.transform()
  }

  transform() {
    this.width = this.viewport.clientWidth
    this.height = this.viewport.clientHeight
    this.world.style.transform = 'translate(' + this.x + 'px,' + this.y + 'px) scale(' + this.zoom + ')'
    const grid = 22 * (this.zoom < .55 ? this.zoom * 2 : this.zoom)
    this.viewport.style.backgroundSize = grid + 'px ' + grid + 'px'
    this.viewport.style.backgroundPosition = this.x + 'px ' + this.y + 'px'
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

  position(i, x, y) {
    this.custom = true
    this.fitted = false
    const point = {x: clamp(Math.round(x), -1e6, 1e6), y: clamp(Math.round(y), -1e6, 1e6)}
    this.steps[i].point = point
    id('cards').children[i].style.transform = 'translate(' + point.x + 'px,' + point.y + 'px)'
    for (const neighbor of [i-1,i]) id('flow').children[neighbor]?.replaceWith(this.link(neighbor))
  }

  arrows(e) {
    const direction = {ArrowUp:[0,-1], ArrowDown:[0,1], ArrowLeft:[-1,0], ArrowRight:[1,0]}[e.key]
    if (!direction || e.altKey || e.ctrlKey || e.metaKey) return
    e.preventDefault()
    const [dx, dy] = direction.map(v => v * (e.shiftKey ? 48 : 12))
    const i = Number(e.target.closest('.card')?.dataset.index)
    if (this.steps[i] && !this.pan) {
      const point = this.steps[i].point
      this.position(i, point.x + dx, point.y + dy)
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
    if (g.index >= 0) return this.position(g.index, g.origin.x + dx / this.zoom, g.origin.y + dy / this.zoom)
    this.x = g.origin.x + dx
    this.y = g.origin.y + dy
    this.fitted = false
    this.transform()
  }

  up(e, cancelled = false) {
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
