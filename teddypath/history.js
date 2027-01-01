const historyDialog = id('history-dialog')
let versions = [], chosen = 0

function stepChanged(draft, previous, i) {
  return JSON.stringify(draft.steps[i]) !== JSON.stringify(previous.steps[i]) ||
    JSON.stringify(draft.alternates?.[i] ?? {}) !== JSON.stringify(previous.alternates?.[i] ?? {})
}

function versionChanges(draft, previous) {
  if (!previous) return [stepCount(draft.steps.length)]
  const changes = []
  if (draft.name !== previous.name) changes.push('Renamed skill')
  if (draft.description !== previous.description) changes.push('Updated description')
  if (draft.model_invocable !== previous.model_invocable) changes.push('Changed who can start the skill')
  const delta = draft.steps.length - previous.steps.length
  if (delta) changes.push(stepCount(Math.abs(delta)) + (delta > 0 ? ' added' : ' removed'))
  const changed = []
  draft.steps.forEach((step, i) => {
    if (i >= previous.steps.length || !stepChanged(draft, previous, i)) return
    const item = editable(step)
    changed.push('Step ' + (i+1) + ' · ' + stepName(item, i).slice(0,54))
  })
  if (changed.length > 2) changes.push(changed.length + ' steps changed')
  else changes.push(...changed)
  if (draft.snap !== previous.snap || draft.lines !== previous.lines ||
      (!delta && JSON.stringify(draft.layout) !== JSON.stringify(previous.layout))) changes.push('Board layout')
  return changes.length ? changes : ['Same content']
}

function versionRow(version) {
  const button = el('button', 'version')
  const top = el('span', 'row')
  top.append(el('b', '', 'v' + version.number), el('span', 'muted', version.date))
  if (version.number === versions.length) top.append(el('span', 'latest', 'Latest'))
  button.append(top, el('strong','', version.label), el('span','muted',version.changes.join(' · ')))
  button.dataset.version = version.number
  button.setAttribute('aria-pressed', chosen === version.number)
  button.onclick = () => previewVersion(version)
  return button
}

function stepPreview(draft, index, previous) {
  const raw = draft.steps[index]
  const step = editable(raw)
  const details = el('details','version-step ' + step.kind)
  const summary = el('summary','row')
  summary.append(el('span','emblem',index + 1), el('strong','grow',stepName(step,index)), icon('down'))
  details.append(summary)
  const source = step.kind === 'script' && !step.describe
  const body = source ? step.script : step.kind === 'script' ? step.brief : step.text
  const info = [step.kind === 'script' && step.describe ? 'Instructions for agent' : kinds[step.kind].label]
  if (raw.section) info.unshift('Section ' + raw.section.name + ' · ' + stepCount(raw.section.count))
  if (step.inputs) info.push('Inputs ' + step.inputs)
  if (step.output) info.push('Output ' + step.output)
  if (raw.passes) info.push('Repeat from ' + raw.loop_from + ' ×' + raw.passes)
  details.append(el('div','hint',info.join(' · ')))
  if (raw.section?.instruction) details.append(el('div', 'version-text', raw.section.instruction))
  details.append(el(source ? 'pre' : 'div','version-text', body || 'Empty step'))
  if (step.verify !== null) details.append(el('b','','Python check'),el('pre','version-text',step.verify))
  for (const tool of step.tools) details.append(toolDetails(tool))
  const other = draft.alternates?.[index]
  for (const tool of other?.tools || []) details.append(toolDetails(tool, true))
  if (other?.script) details.append(el('b', '', 'Python code · draft only'), el('pre', 'version-text', other.script))
  if (other?.brief) details.append(el('b', '', 'Brief · draft only'), el('div', 'version-text', other.brief))
  if (other?.text) details.append(el('b', '', 'Instruction · draft only'), el('div', 'version-text', other.text))
  details.open = previous ? stepChanged(draft, previous, index) : index === 0
  return details
}

function previewVersion(version) {
  chosen = version?.number || 0
  for (const row of id('versions').children) row.setAttribute('aria-pressed', Number(row.dataset.version) === chosen)
  const preview = id('revision-preview')
  preview.replaceChildren()
  preview.scrollTop = 0
  id('restore').disabled = !version
  id('restore').textContent = version ? 'Restore v' + chosen + ' as draft' : 'Restore as draft'
  id('history-note').textContent = 'Restoring keeps your current work in history. Save the draft to update the installed skill.'
  if (!version) {
    preview.append(el('h3','',versions.length ? 'No matching versions' : 'Save your first checkpoint'),
      el('p','',versions.length ? 'Try a different name, version number or step.' :
        'Name this version above. TeddyPath also records changes when you save or preview.'))
    id('history-note').textContent = 'Checkpoints are private to this editor.'
    return
  }
  const {draft, label, date} = version
  const previous = versions[chosen-2]?.draft
  preview.append(el('div','muted','Version ' + chosen + ' · ' + date), el('h2','',label),
    el('div','revision-changes',version.changes.join(' · ')), el('h3','', draft.name))
  if (draft.description) preview.append(el('p','hint', draft.description))
  preview.append(el('p','hint', draft.model_invocable ? 'You or the model can start this skill.' : 'Only you can start this skill.'))
  preview.append(el('div','board-info',stepCount(draft.steps.length) + ' · ' +
    (draft.snap ? 'Snap on' : 'Snap off') + ' · ' + draft.lines + ' lines'))
  draft.steps.forEach((_,i) => preview.append(stepPreview(draft,i,previous)))
}

function filterVersions() {
  const query = id('find-version').value.trim().toLowerCase()
  const matches = versions.filter(v => v.search.includes(query)).reverse()
  id('versions').replaceChildren(...matches.map(versionRow))
  id('versions').scrollTop = 0
  previewVersion(matches[0])
}
id('find-version').oninput = filterVersions

async function showHistory() {
  const entries = state.id ? (await send('history',identity())).entries : []
  versions = entries.map((entry,i) => {
    const date = entry.saved ? new Date(entry.saved).toLocaleString(undefined,
      {dateStyle:'medium',timeStyle:'short'}) : 'Before history'
    const changes = versionChanges(entry.draft, entries[i-1]?.draft)
    const search = ['v'+(i+1),entry.label,date,...changes,JSON.stringify(entry.draft)].join(' ').toLowerCase()
    return {...entry, date, number:i+1, changes, search}
  })
  id('find-version').value = id('commit-label').value = ''
  filterVersions()
  if (!historyDialog.open) historyDialog.showModal()
  if (!versions.length) id('commit-label').focus()
}

onClick('history', () => perform(showHistory))
historyDialog.onclose = () => {
  versions = []
  id('versions').replaceChildren()
  id('revision-preview').replaceChildren()
}
async function historyAction(action) {
  if (busy) return
  historyDialog.inert = true
  busy = true
  try {
    await action()
  } catch (error) {
    id('history-note').textContent = error.message
  } finally {
    busy = false
    historyDialog.inert = false
  }
}

id('checkpoint').onsubmit = e => {
  e.preventDefault()
  const label = id('commit-label').value.trim()
  if (!label) return id('commit-label').focus()
  if (!state.name.trim()) {
    id('history-note').textContent = 'Give the skill a name in Skill details first.'
    return
  }
  historyAction(async () => {
    await save('draft', label)
    await showHistory()
  })
}
onClick('restore', () => {
  if (!chosen || !discardTestEdits()) return
  historyAction(async () => {
    const data = {...identity(), version:chosen}
    if (dirty) data.working = draftData()
    const restored = await send('restore',data)
    historyDialog.close()
    openSkill(restored)
    notify('Restored version ' + chosen + ' as a draft. Your previous work is in History.')
  })
})
