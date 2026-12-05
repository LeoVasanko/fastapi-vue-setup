import { existsSync, mkdirSync, readFileSync, rmSync } from 'node:fs'
import net from 'node:net'
import path from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'
import { defineConfig } from '@playwright/test'

if (!process.env.POLL_BOX_STATE_INITIALIZED) {
  const stateDir = fileURLToPath(new URL('../.e2e-server', import.meta.url))
  rmSync(stateDir, { recursive: true, force: true })
  mkdirSync(stateDir, { recursive: true })
  process.env.POLL_BOX_STATE_INITIALIZED = '1'
}

async function availablePort(): Promise<number> {
  return new Promise((resolve, reject) => {
    const server = net.createServer()
    server.unref()
    server.on('error', reject)
    server.listen(0, '127.0.0.1', () => {
      const address = server.address()
      if (address && typeof address === 'object') {
        server.close(() => resolve(address.port))
      }
    })
  })
}

const frontendSource = readFileSync(new URL('src/App.vue', import.meta.url), 'utf8')
const backendSource = readFileSync(new URL('../backend/poll_box/app.py', import.meta.url), 'utf8')
const detectedStage = !frontendSource.includes('Poll Box')
  ? '01'
  : !backendSource.includes('@app.websocket')
    ? '02'
    : existsSync(fileURLToPath(new URL('../backend/poll_box/db.py', import.meta.url))) ? '04' : '03'
process.env.POLL_BOX_TEST_STAGE = process.env.POLL_BOX_TUTORIAL || detectedStage

process.env.POLL_BOX_BACKEND_PORT ||= String(await availablePort())
const backendPort = Number(process.env.POLL_BOX_BACKEND_PORT)
const baseURL = `http://127.0.0.1:${backendPort}`
const projectDir = fileURLToPath(new URL('..', import.meta.url))
const python = fileURLToPath(new URL(
  process.platform === 'win32' ? '../.venv/Scripts/python.exe' : '../.venv/bin/python',
  import.meta.url,
))
const backendApp = process.env.POLL_BOX_TUTORIAL === '03' ? 'fastapi_app:app' : 'poll_box.app:app'
const backendCommand = `PYTHONPATH=../backend:../frontend/e2e POLL_BOX_APP=${backendApp} ${python} ../frontend/e2e/run_server.py`
const logFile = process.env.POLL_BOX_SERVER_LOG
const loggedBackendCommand = logFile
  ? `env -u NO_COLOR FORCE_COLOR=1 ${backendCommand} > ${JSON.stringify(path.resolve(logFile))} 2>&1`
  : backendCommand
const command = process.platform === 'win32'
  ? 'uv build && node frontend/e2e/server.mjs'
  : `uv build && cd .e2e-server && ${loggedBackendCommand}`

export default defineConfig({
  testDir: './e2e',
  outputDir: 'test-results',
  globalTeardown: './e2e/global.teardown.ts',
  fullyParallel: false,
  workers: 1,
  reporter: 'list',
  expect: {
    timeout: 10_000,
  },
  use: {
    baseURL,
    browserName: 'chromium',
    headless: true,
    viewport: { width: 1100, height: 760 },
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
  webServer: {
    command,
    cwd: projectDir,
    url: `${baseURL}/api/health?source=playwright`,
    reuseExistingServer: false,
    timeout: 60_000,
    ...(process.platform === 'win32'
      ? {}
      : { gracefulShutdown: { signal: 'SIGTERM' as const, timeout: 5000 } }),
    env: {
      POLL_BOX_BACKEND_PORT: String(backendPort),
    },
  },
})
