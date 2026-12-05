import { mkdir } from 'node:fs/promises'
import path from 'node:path'
import process from 'node:process'
import { expect, test } from '@playwright/test'
import type { Locator, Page, TestInfo } from '@playwright/test'

test.skip(process.env.POLL_BOX_TEST_STAGE === '01', 'Requires the Poll Box interface')

async function capture(page: Page, testInfo: TestInfo, name: string, root: Locator = page.locator('#app')) {
  const screenshotDir = process.env.SCREENSHOT_DIR
    ? path.resolve(process.env.SCREENSHOT_DIR)
    : testInfo.outputPath()
  await mkdir(screenshotDir, { recursive: true })
  await page.evaluate(() => document.fonts.ready)
  for (const colorScheme of ['light', 'dark'] as const) {
    await page.emulateMedia({ colorScheme })
    await root.screenshot({
      path: path.join(screenshotDir, `${name}.${colorScheme}.png`),
      animations: 'disabled',
    })
  }
}

test('a poll can be created, opened by route and voted on once', async ({ page }, testInfo) => {
  test.skip(process.env.POLL_BOX_TEST_STAGE === '03', 'Voting is enabled in the Kanta chapter')
  await page.goto('/new')

  const heading = page.getByRole('heading', { level: 2 })
  const question = page.getByLabel('Question', { exact: true })
  const createButton = page.getByRole('button', { name: 'Create poll' })
  await expect(page.getByRole('heading', { name: 'Poll Box', exact: true })).toBeVisible()
  await expect(heading).toHaveText('Create a poll')
  await expect(question).toHaveValue('')
  await expect(createButton).toBeDisabled()

  await question.fill('Where should we meet?')
  await expect(heading).toHaveText('Where should we meet?')
  await capture(page, testInfo, '02-01-question')

  await question.clear()
  await expect(heading).toHaveText('Create a poll')

  await question.fill('Where should we meet?')
  await page.getByLabel('Option 1', { exact: true }).fill('Library')
  await page.getByLabel('Option 2', { exact: true }).fill('Community hall')
  await page.getByLabel('Option 3', { exact: true }).fill('Makerspace')
  await expect(page.getByLabel('Option 4', { exact: true })).toHaveValue('')
  await expect(createButton).toBeEnabled()
  await capture(page, testInfo, '02-02-options')

  await page.getByLabel('Option 3', { exact: true }).clear()
  await expect(page.getByLabel('Option 3', { exact: true })).toHaveValue('')
  await expect(page.getByLabel('Option 4', { exact: true })).toHaveCount(0)

  await page.getByLabel('Option 1', { exact: true }).clear()
  await expect(page.getByLabel('Option 1', { exact: true })).toHaveValue('')
  await expect(page.getByLabel('Option 2', { exact: true })).toHaveValue('Community hall')
  await expect(createButton).toBeEnabled()

  await page.getByLabel('Option 1', { exact: true }).fill('Library')
  await page.getByLabel('Option 3', { exact: true }).fill('Makerspace')
  await createButton.click()

  await expect(page).toHaveURL('/new')
  await expect(question).toHaveValue('')
  await page.getByRole('link', { name: 'Home', exact: true }).click()
  const card = page.locator('main article').filter({ hasText: 'Where should we meet?' })
  await expect(card).toHaveCount(1)
  await expect(card.getByRole('button')).toHaveCount(3)

  await card.getByRole('button', { name: 'Community hall', exact: true }).click()
  await expect(card.locator('.result').nth(0)).toHaveText('Library · 0')
  await expect(card.locator('.result').nth(1)).toHaveText('Community hall · 1')
  await expect(card.locator('.result').nth(2)).toHaveText('Makerspace · 0')

  await page.getByRole('link', { name: 'New poll', exact: true }).click()
  await page.getByLabel('Question', { exact: true }).fill('Where should we travel?')
  await page.getByLabel('Option 1', { exact: true }).fill('Train')
  await page.getByLabel('Option 2', { exact: true }).fill('Plane')
  await page.getByRole('button', { name: 'Create poll' }).click()
  await page.getByRole('link', { name: 'Home', exact: true }).click()
  await capture(page, testInfo, '02-03-created')

  const secondCard = page.locator('main article').filter({ hasText: 'Where should we travel?' })
  await secondCard.getByRole('link', { name: 'Where should we travel?' }).click()
  await expect(page).toHaveURL(/\/poll\/[0-9a-f-]{36}$/)
  await expect(page.getByRole('heading', { name: 'Where should we travel?' })).toBeVisible()

  await page.getByRole('button', { name: 'Plane', exact: true }).click()
  await expect(page.locator('main article .result').nth(0)).toHaveText('Train · 0')
  await expect(page.locator('main article .result').nth(1)).toHaveText('Plane · 1')
  await capture(page, testInfo, '02-04-vote')

  await page.getByRole('link', { name: 'Home', exact: true }).click()
  await expect(card.locator('.result').nth(1)).toHaveText('Community hall · 1')

  await page.goto('/poll/not-a-poll')
  await expect(page.locator('main article')).toHaveCount(0)
})

test('browser pages share state that survives reload', async ({ browser }) => {
  const first = await browser.newPage()
  const second = await browser.newPage()
  await first.goto('/new')
  await second.goto('/')
  await first.getByLabel('Question', { exact: true }).fill('Shared poll')
  await first.getByLabel('Option 1', { exact: true }).fill('One')
  await first.getByLabel('Option 2', { exact: true }).fill('Two')
  await first.getByRole('button', { name: 'Create poll' }).click()
  const card = second.locator('main article').filter({ hasText: 'Shared poll' })
  await expect(card).toHaveCount(1)
  await first.getByRole('link', { name: 'Home', exact: true }).click()
  await expect(first.locator('main article').filter({ hasText: 'Shared poll' })).toHaveCount(1)
  await first.reload()
  await expect(first.locator('main article').filter({ hasText: 'Shared poll' })).toHaveCount(1)
})
