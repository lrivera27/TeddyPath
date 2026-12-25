// An interactive test harness. The skill itself only needs Python.
import express from 'express'
import { execFileSync } from 'node:child_process'
import { readFileSync, rmSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

const path = relative => fileURLToPath(new URL(relative, import.meta.url))
const runner = path('../duplicate-check/runner.py')
const sample = path('orders.csv')
const app = express()
let directory
let stage = 'start'

function call(...args) {
  return execFileSync('python', [runner, ...args], {
    encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'], timeout: 35000, windowsHide: true
  }).trim()
}

function run(action) {
  if (action === 'start') {
    const [folder, ...lines] = call('start').split(/\r?\n/)
    if (directory) rmSync(directory, {recursive:true, force:true})
    directory = folder
    stage = 'input'
    return {stage, output: lines.join('\n')}
  }
  if (stage === 'input' && action === 'missing') {
    try {
      call('next', directory)
    } catch (error) {
      if (!error.stderr?.startsWith('BLOCKED:')) throw error
      return {stage, output: error.stderr.trim(), blocked:true}
    }
    throw Error('Missing input was accepted.')
  }
  if (stage === 'input' && action === 'sample') {
    const output = call('next', directory, sample)
    const {result} = JSON.parse(readFileSync(directory + '/state.json', 'utf8'))
    stage = 'report'
    return {stage, output, result}
  }
  if (stage === 'report' && action === 'finish') {
    const output = call('next', directory)
    stage = 'done'
    return {stage, output}
  }
  throw Error('Restart the example to try again.')
}

app.get('/', (_, res) => res.sendFile(path('index.html')))
app.get('/sample', (_, res) => res.type('text/plain').send(readFileSync(sample, 'utf8')))
app.post('/:action', (req, res) => {
  const host = '127.0.0.1:' + req.socket.localPort
  if (req.headers.host !== host || req.headers.origin !== 'http://' + host) return res.sendStatus(403)
  try {
    res.json(run(req.params.action))
  } catch (error) {
    res.status(400).json({error:error.message})
  }
})
const server = app.listen(0, '127.0.0.1', () => console.log('http://127.0.0.1:' + server.address().port))
