import { rm } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

export default async function globalTeardown() {
  const stateDir = fileURLToPath(new URL('../../.e2e-server', import.meta.url))
  await rm(stateDir, { recursive: true, force: true })
}
