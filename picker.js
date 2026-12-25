import { execFile } from 'node:child_process'
import { promisify } from 'node:util'
import { join } from 'node:path'

const run = promisify(execFile)
const windows = `
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Windows.Forms
[System.Windows.Forms.Application]::EnableVisualStyles()
$owner = New-Object System.Windows.Forms.Form
$owner.TopMost = $true
$owner.ShowInTaskbar = $false
$owner.Opacity = 0
$dialog = New-Object System.Windows.Forms.FolderBrowserDialog
$dialog.Description = 'Choose your TeddyPath skills folder'
try {
  $owner.Show()
  if ($dialog.ShowDialog($owner) -eq 'OK') {
    [Console]::Write($dialog.SelectedPath)
  }
} finally {
  $dialog.Dispose()
  $owner.Dispose()
}
`

export async function chooseFolder() {
  if (process.platform === 'win32') {
    const shell = join(process.env.SystemRoot, 'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe')
    const {stdout} = await run(shell, ['-NoProfile', '-STA', '-Command', windows], {windowsHide:true})
    return stdout || null
  }
  const mac = process.platform === 'darwin'
  try {
    const {stdout} = mac
      ? await run('osascript', ['-e', 'POSIX path of (choose folder with prompt "Choose your TeddyPath skills folder")'])
      : await run('zenity', ['--file-selection', '--directory', '--title=Choose your TeddyPath skills folder'])
    return stdout.trimEnd() || null
  } catch (error) {
    if (mac ? error.stderr?.includes('(-128)') : error.code === 1) return null
    throw error
  }
}
