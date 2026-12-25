import { homedir } from 'node:os'
import { join, resolve, isAbsolute, basename, dirname } from 'node:path'
import { randomUUID } from 'node:crypto'
import { lstatSync, mkdirSync, readdirSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs'

function stat(path) {
  return lstatSync(path, { throwIfNoEntry: false })
}

export function skillsFolder(project = '') {
  const exact = project.startsWith('folder:')
  const base = exact ? project.slice('folder:'.length) : project || homedir()
  if (!isAbsolute(base) || /^[\\/]{2}/.test(base) || !stat(base)?.isDirectory()) {
    throw Error('Choose an existing local folder using its full path.')
  }
  if (exact) return resolve(base)
  const claude = resolve(base, '.claude')
  const root = join(claude, 'skills')
  for (const path of [claude, root]) {
    const info = stat(path)
    if (info && !info.isDirectory()) throw Error('Expected a regular directory at ' + path)
  }
  return root
}

export function locationKey(value, personal) {
  if (!value) return ''
  let base = value
  if (!value.startsWith('folder:') && basename(value) === 'skills' && basename(dirname(value)) === '.claude') {
    base = dirname(dirname(value))
  }
  const root = skillsFolder(base)
  if (root === resolve(personal || homedir(), '.claude', 'skills')) return ''
  if (basename(root) === 'skills' && basename(dirname(root)) === '.claude') return dirname(dirname(root))
  return 'folder:' + root
}

// Share the exact entry text with the generator so older and copied skills
// can be identified without a local draft or additional files.
export const skillInstructions = [
  'Read [step 1](references/step-1.md) and follow it.',
  'Open only the current step. Wait for required answers and resolve failures before following the next link.',
  'Resolve each link relative to the file containing it.'
].join('\n')

function isTeddyPathSkill(path) {
  const references = join(path, 'references')
  if (!stat(references)?.isDirectory() || !stat(join(references, 'step-1.md'))?.isFile()) return false
  const entry = join(path, 'SKILL.md')
  const info = stat(entry)
  if (!info?.isFile() || info.size > 8192) return false
  const content = readFileSync(entry, 'utf8').replaceAll('\r\n', '\n').trimEnd()
  const [header, name, description, separator, blank, ...body] = content.split('\n')
  return header === '---' && name?.startsWith('name: "') && description?.startsWith('description: "') &&
    separator === '---' && blank === '' && body.join('\n') === skillInstructions
}

export function discover(root) {
  if (!stat(root)) return []
  return readdirSync(root, { withFileTypes: true })
    .filter(dir => dir.isDirectory() && !dir.name.startsWith('.') && isTeddyPathSkill(join(root, dir.name)))
    .map(dir => dir.name)
}

export function readInstalled(root, folder) {
  if (!discover(root).includes(folder)) throw Error('Skill not found.')
  return readFileSync(join(root, folder, 'SKILL.md'), 'utf8')
}

// Only replace a folder that still matches the complete output of our last save.
function unchanged(path, files) {
  if (!files || !stat(path)?.isDirectory() || !stat(join(path, 'references'))?.isDirectory()) return false
  if (readdirSync(path).length !== 2 || readdirSync(join(path, 'references')).length !== Object.keys(files).length - 1) return false
  return Object.entries(files).every(([relative, text]) => {
    const file = join(path, relative)
    return stat(file)?.isFile() && readFileSync(file, 'utf8') === text
  })
}

export function install(root, output, previous, commit) {
  const { slug, files } = output
  const destination = join(root, slug)
  const exists = stat(destination)
  if (exists && !unchanged(destination, previous?.files)) {
    throw Error('This folder already exists or has external edits. Nothing was replaced. Choose a new skill name.')
  }
  mkdirSync(root, { recursive: true })
  const stage = join(root, '.stage-' + randomUUID())
  const backup = join(root, '.previous-' + randomUUID())
  mkdirSync(stage)
  let moved = false
  let written = false
  let result
  try {
    mkdirSync(join(stage, 'references'))
    for (const [relative, text] of Object.entries(files)) {
      writeFileSync(join(stage, relative), text, { flag: 'wx' })
    }
    if (exists) {
      renameSync(destination, backup)
      moved = true
      if (!unchanged(backup, previous.files)) throw Error('Files changed during save.')
    }
    renameSync(stage, destination)
    written = true
    result = commit()
  } catch (error) {
    if (written) renameSync(destination, stage)
    if (moved) renameSync(backup, destination)
    throw error
  } finally {
    if (stat(stage)) rmSync(stage, { recursive: true, force: true })
  }
  if (moved) rmSync(backup, { recursive: true, force: true, maxRetries: 2 })
  return result
}
