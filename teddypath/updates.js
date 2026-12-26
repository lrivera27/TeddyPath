// Check only while this window is open. Installation always requires a reviewed revision.
function updateControls() {
  const dialog = id('update-dialog'), button = id('updates')
  const auto = id('automatic'), check = id('check-update'), install = id('install-update')
  const labels = {
    offline:'Update checks are disabled',
    local:'Local source copy',
    current:'TeddyPath is up to date',
    different:'Different revision',
    unrecognized:'Unpublished or modified build',
    available:'Update available',
    installed:'Update installed'
  }
  const interval = 10 * 60 * 1000
  let info, timer, pending = false, installing = false, announced = ''

  function explain() {
    if (info.state === 'offline') return 'Reopen TeddyPath without --no-update-check to enable updates.'
    if (info.state === 'local') return 'Use a portable build or the original TeddyPath main checkout with Git installed.'
    if (info.action === 'install') return 'Verifying the selected revision. Keep this window open.'
    if (info.state === 'installed') return info.reopen ? 'Opening your updated app…' : 'Close and reopen TeddyPath to finish.'
    if (info.state === 'different') return 'This version is ahead of or separate from main. It will stay unchanged.'
    if (info.state === 'unrecognized') return 'This app does not match a recent published build. Local changes are protected. Check again after they are published.'
    if (info.state === 'available' && (dirty || pendingLayout || busy)) return 'Save your draft and finish pending changes before updating.'
    if (info.state === 'available') return (info.portable ? 'Replaces this portable app.' :
      'Fast-forwards only a clean TeddyPath main checkout.') + ' Your skills, history and preferences stay in place.'
    if (info.portable && !info.current) return 'Check now compares this copy with recent builds from TeddyPath on GitHub. Only a matching build can be updated.'
    return 'Checks TeddyPath’s main branch on GitHub. You decide when to install. Your skills stay on this computer.'
  }

  function render() {
    const available = info.state === 'available'
    const fixed = ['offline','local','installed'].includes(info.state)
    const working = Boolean(info.action) || pending
    const label = installing ? 'Updating…' : available ? 'Update available' : 'Updates'
    button.classList.toggle('available', available)
    button.querySelector('span').textContent = label
    button.title = 'TeddyPath ' + label.toLowerCase()
    button.setAttribute('aria-label', button.title)
    const idle = info.auto ? 'Automatic checks are on' : 'Check for a newer version'
    id('update-state').textContent = installing ? 'Updating TeddyPath…' : info.action === 'check' ?
      'Checking for updates…' : info.message && !available ? 'Check failed' : labels[info.state] || idle
    id('update-subject').hidden = !available
    id('update-subject').textContent = info.subject || ''
    const current = info.current ? 'main · ' + info.current.slice(0,8) : info.portable ? 'Portable app · Local build' : ''
    id('update-version').textContent = current + (available ? ' → ' + info.latest.slice(0,8) : '')
    id('update-time').textContent = info.checked ? new Date(info.checked*1000).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'}) : ''
    id('update-help').textContent = explain()
    id('update-error').textContent = info.message || ''
    id('update-error').hidden = !info.message
    id('compare-update').hidden = !available || installing
    if (available) id('compare-update').href = info.compare
    id('automatic-row').hidden = fixed
    auto.checked = Boolean(info.auto)
    auto.disabled = check.disabled = working
    check.hidden = fixed || installing
    install.hidden = !available
    install.disabled = working || dirty || pendingLayout > 0 || busy
    install.textContent = installing ? 'Updating…' : info.restart ? 'Update and restart' : 'Update'
    id('close-updates').disabled = installing
    if (available && announced !== info.latest) {
      announced = info.latest
      if (!dialog.open) notify('TeddyPath update available. Open Updates to review it.')
    }
  }

  async function request(action = '', data = {}) {
    if (pending) return
    clearTimeout(timer)
    pending = true
    if (action === 'install') installing = true
    if (info) render()
    try {
      info = await api('/updates' + (action ? '/' + action : ''), action ? data : undefined)
      installing = info.action === 'install'
      if (info.reopen) {
        location.replace(info.reopen + (state?.id ? '/' + state.id : ''))
        return
      }
      if (info.action) timer = setTimeout(() => request(), 450)
      else if (info.auto && !['local','installed'].includes(info.state)) {
        const delay = info.checked ? Math.max(0,info.checked*1000 + interval - Date.now()) : 10000
        timer = setTimeout(() => request('check'),delay)
      }
    } catch (error) {
      if (action === 'install') installing = false
      info = {...info, message:error.message}
      timer = setTimeout(() => request(), 3000)
    } finally {
      pending = false
      render()
    }
  }

  button.onclick = () => {
    dialog.showModal()
    if (info) render()
    request()
  }
  dialog.oncancel = e => { if (installing) e.preventDefault() }
  check.onclick = () => request('check')
  auto.onchange = () => request('auto',{enabled:auto.checked})
  install.onclick = () => {
    if (!dirty && !pendingLayout && !busy && info?.state === 'available') request('install',{revision:info.latest})
  }
  window.addEventListener('beforeunload', e => {
    if (installing) {
      e.preventDefault()
      e.returnValue = true
    }
  })
  request()
}
updateControls()
