import { spawn } from 'node:child_process'
import path from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'

const projectDir = fileURLToPath(new URL('../..', import.meta.url))
const python = fileURLToPath(new URL('../../.venv/Scripts/python.exe', import.meta.url))
const child = spawn(python, [path.join(projectDir, 'frontend/e2e/run_server.py')], {
  cwd: path.join(projectDir, '.e2e-server'),
  env: {
    ...process.env,
    POLL_BOX_APP: process.env.POLL_BOX_TUTORIAL === '03' ? 'fastapi_app:app' : 'poll_box.app:app',
    PYTHONPATH: [
      path.join(projectDir, 'backend'),
      path.join(projectDir, 'frontend/e2e'),
    ].join(path.delimiter),
  },
  stdio: 'inherit',
})

let stopping = false
function stop() {
  if (stopping) return
  stopping = true
  spawn('taskkill', ['/pid', String(child.pid), '/T', '/F'], { stdio: 'ignore' })
}

process.on('SIGINT', stop)
process.on('SIGTERM', stop)
process.on('SIGHUP', stop)
process.on('exit', stop)
child.on('exit', code => {
  process.exitCode = code || 0
  stop()
})
