import { expect, test } from '@playwright/test'

test.skip(Number(process.env.POLL_BOX_TEST_STAGE) < 3, 'Requires the FastAPI poll API and WebSocket')

test('a created poll is broadcast to every connected browser', async ({ browser, baseURL }) => {
  const first = await browser.newContext()
  const second = await browser.newContext()
  try {
    const page1 = await first.newPage()
    const page2 = await second.newPage()
    const secondBrowserURL = new URL(baseURL!)
    secondBrowserURL.hostname = '127.0.0.2'
    await page1.goto('/new')
    await page2.goto(secondBrowserURL.href)

    await page1.getByLabel('Question', { exact: true }).fill('Where should we meet?')
    await page1.getByLabel('Option 1', { exact: true }).fill('Library')
    await page1.getByLabel('Option 2', { exact: true }).fill('Community hall')
    await page1.getByLabel('Option 3', { exact: true }).fill('Makerspace')
    await page1.getByRole('button', { name: 'Create poll' }).click()
    await page1.getByRole('link', { name: 'Home', exact: true }).click()

    const card1 = page1.locator('main article').filter({ hasText: 'Where should we meet?' }).last()
    const card2 = page2.locator('main article').filter({ hasText: 'Where should we meet?' }).last()
    await expect(card1).toBeVisible()
    await expect(card2).toBeVisible()
    await expect(card2.getByRole('button')).toHaveCount(3)

    await page2.reload()
    await expect(card2).toBeVisible()
  } finally {
    await first.close()
    await second.close()
  }
})

test('the HTTP endpoint rejects invalid UUIDs', async ({ request }) => {
  const id = crypto.randomUUID()
  const poll = { question: 'Duplicate check', options: ['A', 'B'], votes: {} }
  const created = await request.post(`/api/polls/${id}`, { data: poll })
  expect(created.status()).toBe(201)
  expect(await created.json()).toEqual({ id })

  const invalid = await request.post('/api/polls/not-a-uuid', { data: poll })
  expect(invalid.status()).toBe(422)
})
