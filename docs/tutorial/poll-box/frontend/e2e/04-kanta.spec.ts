import { mkdir } from 'node:fs/promises'
import path from 'node:path'
import process from 'node:process'
import { expect, test } from '@playwright/test'
import type { Page, TestInfo } from '@playwright/test'

test.skip(Number(process.env.POLL_BOX_TEST_STAGE) < 4, 'Requires Kanta-backed voting')

async function capture(page: Page, testInfo: TestInfo, name: string) {
  const screenshotDir = process.env.SCREENSHOT_DIR
    ? path.resolve(process.env.SCREENSHOT_DIR)
    : testInfo.outputPath()
  await mkdir(screenshotDir, { recursive: true })
  await page.evaluate(() => document.fonts.ready)
  for (const colorScheme of ['light', 'dark'] as const) {
    await page.emulateMedia({ colorScheme })
    await page.locator('#app').screenshot({
      path: path.join(screenshotDir, `${name}.${colorScheme}.png`),
      animations: 'disabled',
    })
  }
}

test('two connected browsers log poll creation and voting', async ({ browser, baseURL }) => {
  const first = await browser.newContext()
  const second = await browser.newContext()
  try {
    const page1 = await first.newPage()
    const page2 = await second.newPage()
    const secondBrowserURL = new URL(baseURL!)
    secondBrowserURL.hostname = '127.0.0.2'
    await page1.goto('/new')
    await page2.goto(secondBrowserURL.href)

    await page1.getByLabel('Question', { exact: true }).fill('What should we eat?')
    await page1.getByLabel('Option 1', { exact: true }).fill('Pizza')
    await page1.getByLabel('Option 2', { exact: true }).fill('Pasta')
    await page1.getByLabel('Option 3', { exact: true }).fill('Salad')
    await page1.getByRole('button', { name: 'Create poll' }).click()
    await expect(page2.locator('main article').filter({ hasText: 'What should we eat?' })).toBeVisible()

    const votes: [string, string][] = [
      ['192.0.2.1', 'Pizza'],
      ['192.0.2.2', 'Pasta'],
      ['192.0.2.3', 'Pasta'],
      ['192.0.2.4', 'Pasta'],
      ['192.0.2.5', 'Salad'],
      ['192.0.2.6', 'Salad'],
    ]
    for (const [ip, option] of votes) {
      const context = await browser.newContext({ extraHTTPHeaders: { 'X-Forwarded-For': ip } })
      const voterPage = await context.newPage()
      await voterPage.goto('/')
      const card = voterPage.locator('main article').filter({ hasText: 'What should we eat?' })
      await card.getByRole('button', { name: option, exact: true }).click()
      await expect(card.locator('.result')).toHaveCount(3)
      await context.close()
    }
  } finally {
    await first.close()
    await second.close()
  }
})

test('voter records produce proportional result bars', async ({ browser, page }, testInfo) => {
  await page.goto('/new')
  await page.getByLabel('Question', { exact: true }).fill('What should we eat?')
  await page.getByLabel('Option 1', { exact: true }).fill('Pizza')
  await page.getByLabel('Option 2', { exact: true }).fill('Pasta')
  await page.getByLabel('Option 3', { exact: true }).fill('Salad')
  await page.getByRole('button', { name: 'Create poll' }).click()

  const votes: [string, string][] = [
    ['192.0.2.1', 'Pizza'],
    ['192.0.2.2', 'Pasta'],
    ['192.0.2.3', 'Pasta'],
    ['192.0.2.4', 'Pasta'],
    ['192.0.2.5', 'Salad'],
    ['192.0.2.6', 'Salad'],
  ]
  for (const [ip, option] of votes) {
    const context = await browser.newContext({ extraHTTPHeaders: { 'X-Forwarded-For': ip } })
    const voterPage = await context.newPage()
    await voterPage.goto('/')
    const card = voterPage.locator('main article').filter({ hasText: 'What should we eat?' }).last()
    await card.getByRole('button', { name: option, exact: true }).click()
    await expect(card.locator('.result')).toHaveCount(3)
    if (ip === '192.0.2.6') {
      await expect(card.locator('.result').nth(0)).toHaveText('Pizza · 1')
      await expect(card.locator('.result').nth(1)).toHaveText('Pasta · 3')
      await expect(card.locator('.result').nth(2)).toHaveText('Salad · 2')
      await expect(card.locator('.bar').nth(0)).toHaveAttribute('style', /width: 33\.3333/)
      await expect(card.locator('.bar').nth(1)).toHaveAttribute('style', 'width: 100%;')
      await expect(card.locator('.bar').nth(2)).toHaveAttribute('style', /width: 66\.6667/)
      await expect(card.locator('.bar').nth(1)).toHaveClass('bar winner')
      await expect(card.locator('.bar').nth(1)).toHaveCSS('border-radius', '6px')
      await capture(voterPage, testInfo, '04-01-vote')
    }
    await context.close()
  }
})

test('a voter can change their vote after a browser reload', async ({ page }) => {
  const question = `Reload ${crypto.randomUUID().slice(0, 8)}`
  await page.goto('/new')
  await page.getByLabel('Question', { exact: true }).fill(question)
  await page.getByLabel('Option 1', { exact: true }).fill('One')
  await page.getByLabel('Option 2', { exact: true }).fill('Two')
  await page.getByRole('button', { name: 'Create poll' }).click()
  await page.getByRole('link', { name: 'Home', exact: true }).click()

  const card = page.locator('main article').filter({ hasText: question })
  await card.getByRole('button', { name: 'One', exact: true }).click()
  await expect(card.locator('.result').first()).toHaveText('One · 1')
  await page.reload()
  await expect(card.getByRole('button', { name: 'Two', exact: true })).toBeVisible()

  await card.getByRole('button', { name: 'Two', exact: true }).click()
  await expect(card.locator('.result').first()).toHaveText('One · 0')
  await expect(card.locator('.result').nth(1)).toHaveText('Two · 1')
})

test('poll creation accepts initial voter records', async ({ browser, request }) => {
  const id = crypto.randomUUID()
  const poll = {
    question: 'Initial votes',
    options: ['A', 'B'],
    votes: { AAECAwQF: 0, BgcICQoL: 0 },
  }
  const created = await request.post(`/api/polls/${id}`, { data: poll })
  expect(created.status()).toBe(201)

  const page = await browser.newPage()
  await page.goto('/')
  const card = page.locator('main article').filter({ hasText: 'Initial votes' }).last()
  await card.getByRole('button', { name: 'A', exact: true }).click()
  await expect(card.locator('.result').first()).toHaveText('A · 3')
})
