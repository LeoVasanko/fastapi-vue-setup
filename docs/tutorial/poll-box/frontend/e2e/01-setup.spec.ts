import { mkdir } from 'node:fs/promises'
import path from 'node:path'
import process from 'node:process'
import { expect, test } from '@playwright/test'

test('the example page connects to FastAPI', async ({ page }, testInfo) => {
  test.skip(process.env.POLL_BOX_TEST_STAGE !== '01', 'Requires the generated starter page')
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'You did it!' })).toBeVisible()
  await expect(page.locator('#app')).toContainText('FastAPI: ✅')

  const screenshotDir = process.env.SCREENSHOT_DIR
    ? path.resolve(process.env.SCREENSHOT_DIR)
    : testInfo.outputPath()
  await mkdir(screenshotDir, { recursive: true })
  await page.evaluate(() => document.fonts.ready)
  for (const colorScheme of ['light', 'dark'] as const) {
    await page.emulateMedia({ colorScheme })
    await page.screenshot({
      path: path.join(screenshotDir, `01-setup-home.${colorScheme}.png`),
      animations: 'disabled',
      fullPage: true,
    })
  }
})

test('the health endpoint responds through the frontend server', async ({ request }) => {
  const response = await request.get('/api/health')
  expect(response.ok()).toBe(true)
  expect(await response.json()).toEqual({ status: 'ok' })
})
