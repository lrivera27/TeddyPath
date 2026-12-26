// Generated files live at the root or one folder below it.
{
  const dialog = id('files-dialog')
  const tree = id('file-tree')
  const filter = id('file-filter')
  const reader = id('file-text')
  const narrow = matchMedia('(max-width:700px)')
  const tokens = /#[^\n]*|"(?:[^"\\]|\\.)*(?:"|$)|'(?:[^'\\]|\\.)*(?:'|$)|[\p{L}_][\p{L}\p{N}_]*|\b\d+(?:\.\d+)?\b|\s+|./gu
  let plan, current, visible
  const folded = new Set()

  function role(word, before, after) {
    if (word.startsWith('#')) return 'comment'
    if (/^["']/.test(word)) return 'string'
    if (/^\d|^(True|False|None|true|false)$/.test(word)) return 'literal'
    if (/^(break|case|continue|else|elif|except|finally|for|from|if|import|match|return|try|while|yield|await|raise|with)$/.test(word)) return 'control'
    if (/^(as|async|class|def|and|or|in|is|lambda|not|pass|self|int|str|bool|assert|del|global|nonlocal)$/.test(word)) return 'keyword'
    if (!/^[\p{L}_]/u.test(word)) return ''
    if (after === '(' || before === 'def') return 'method'
    if (before === '.' || after === ':' || after === '=') return 'property'
    return /^\p{Lu}/u.test(word) ? 'type' : ''
  }

  function sourceLine(value, index) {
    const row = el('div', 'file-line')
    row.dataset.line = index + 1
    const code = el('code')
    row.append(code)
    if (current.endsWith('.md') || value.length > 3500) {
      code.textContent = value
      return row
    }
    const words = value.match(tokens) || []
    let previous = ''
    words.forEach((word, i) => {
      const kind = role(word, previous, words[i+1]?.trim() || words[i+2])
      code.append(kind ? el('span', kind, word) : word)
      if (word.trim()) previous = word
    })
    return row
  }

  function sidebar(open) {
    id('file-list').hidden = !open
    id('file-toggle').setAttribute('aria-expanded', open)
  }

  function selection() {
    const index = visible.indexOf(current)
    id('file-prev').disabled = index <= 0
    id('file-next').disabled = index >= visible.length - 1
    for (const button of tree.querySelectorAll('[data-path]')) {
      button.setAttribute('aria-current', button.dataset.path === current)
    }
  }

  function show(path) {
    current = path
    const split = path.lastIndexOf('/') + 1
    id('file-path').replaceChildren(el('span', '', path.slice(0, split)), path.slice(split))
    const lines = plan.contents[path].split(/\r\n?|\n/)
    if (lines.at(-1) === '') lines.pop()
    const language = {py:'Python', toml:'TOML', yaml:'YAML', md:'Markdown'}[path.split('.').pop()]
    id('file-info').textContent = [language, lines.length + (lines.length === 1 ? ' line' : ' lines'), 'Read only'].join('  ·  ')
    const content = el('div', 'file-lines')
    content.replaceChildren(...lines.map(sourceLine))
    reader.replaceChildren(content)
    reader.scrollTo(0, 0)
    selection()
    tree.querySelector('[aria-current=true]')?.scrollIntoView({block:'nearest'})
    if (narrow.matches) sidebar(false)
  }

  function item(path) {
    const nested = path.includes('/')
    const button = el('button', nested ? 'file-child' : '', path.split('/').pop())
    button.dataset.path = path
    button.title = path
    button.prepend(icon(path.endsWith('.py') ? 'script' : 'file'))
    button.onclick = () => show(path)
    return button
  }

  function list() {
    const query = filter.value.trim().toLowerCase()
    const matches = plan.files.filter(path => path.toLowerCase().includes(query))
    const docs = matches.filter(path => !path.includes('/'))
    const folders = new Map()
    for (const path of matches) {
      if (!path.includes('/')) continue
      const name = path.split('/')[0]
      if (!folders.has(name)) folders.set(name, [])
      folders.get(name).push(path)
    }
    id('file-count').textContent = matches.length
    tree.replaceChildren(...docs.map(item))
    visible = [...docs]
    for (const [name, files] of folders) {
      const closed = folded.has(name)
      const folder = el('button', 'file-folder')
      folder.dataset.folder = name
      folder.append(icon(closed ? 'right' : 'down'), icon('folder'), name, el('span', '', files.length))
      folder.setAttribute('aria-expanded', !closed)
      folder.onclick = () => {
        if (closed) folded.delete(name)
        else folded.add(name)
        list()
        tree.querySelector('[data-folder="' + name + '"]').focus()
      }
      tree.append(folder)
      if (closed) continue
      tree.append(...files.map(item))
      visible.push(...files)
    }
    if (!matches.length) tree.append(el('p', '', 'No matching files'))
    selection()
  }

  filter.oninput = () => { folded.clear(); list() }
  onClick('file-toggle', () => sidebar(id('file-list').hidden))
  onClick('file-prev', () => show(visible[visible.indexOf(current) - 1]))
  onClick('file-next', () => show(visible[visible.indexOf(current) + 1]))
  onClick('file-wrap', () => id('file-wrap').setAttribute('aria-pressed', reader.classList.toggle('wrapped')))
  dialog.onkeydown = event => {
    if (event.ctrlKey || event.altKey || event.metaKey) return
    if (event.target === filter) {
      if (event.key === 'Enter' && visible.length) show(visible[0])
      return
    }
    if (event.key === '/') {
      event.preventDefault()
      sidebar(true)
      filter.focus()
      return
    }
    const action = {ArrowLeft:'prev', ArrowRight:'next', b:'toggle', w:'wrap'}[event.key]
    if (action) {
      event.preventDefault()
      id('file-' + action).click()
    }
  }
  dialog.onclose = () => {
    plan = null
    reader.replaceChildren()
    tree.replaceChildren()
  }
  onClick('show-files', () => perform(async () => {
    plan = await send('files', identity())
    filter.value = ''
    folded.clear()
    sidebar(!narrow.matches)
    list()
    show('SKILL.md')
    dialog.showModal()
    reader.focus()
  }))
}
