import { expect, test, type Page } from '@playwright/test'

test.beforeEach(({ page }) => page.goto('/tools/chat'))

async function send(page: Page, text: string) {
  await page.getByRole('textbox', { name: 'Message' }).fill(text)
  await page.getByRole('button', { name: 'Send' }).click()
}

test('an answer appears, and the chat is still there after a reload', async ({ page }) => {
  await page.getByRole('textbox', { name: 'Message' }).fill('Hello from the test')
  await page.keyboard.press('Enter')
  const answer = page.getByRole('article')
  await expect(answer).toContainText('You said: Hello from the test')
  await expect(answer.locator('strong')).toHaveText('You said:')  // Markdown is shown as formatting.
  await expect(answer).toContainText('test-chat')
  await expect(page).toHaveURL(/\/tools\/chat\/\d+$/)
  await page.reload()
  await expect(page.getByRole('article')).toContainText('You said: Hello from the test')
  await expect(page.getByRole('navigation', { name: 'Chats' }).getByRole('link', { name: 'Hello from the test' })).toBeVisible()
})

test('Stop ends a long answer and keeps what was written', async ({ page }) => {
  await send(page, 'SLOW please')
  await expect(page.getByRole('status')).toHaveText('Writing')
  await expect(page.getByRole('article')).toContainText('word3')
  await page.getByRole('button', { name: 'Stop' }).click()
  await expect(page.getByRole('button', { name: 'Send' })).toBeVisible()
  await expect(page.getByRole('article')).toContainText(/word3.*stopped/s)
  await send(page, 'Next question')
  await expect(page.getByRole('article').last()).toContainText('You said: Next question')
})

test('thinking is kept apart from the answer', async ({ page }) => {
  await send(page, 'THINK about it')
  const answer = page.getByRole('article')
  await expect(answer).toContainText('Here is my conclusion.')
  await expect(answer.getByText('Weighing both sides.')).toBeHidden()
  await answer.locator('summary').click()
  await expect(answer.getByText('Weighing both sides.')).toBeVisible()
})

test('a failing model is explained', async ({ page }) => {
  await send(page, 'BREAK now')
  await expect(page.getByRole('alert')).toContainText('the test model broke')
  await expect(page.getByRole('button', { name: 'Send' })).toBeVisible()
})

test('code hidden in an answer never runs', async ({ page }) => {
  await send(page, 'HOSTILE')
  await expect(page.getByRole('article')).toContainText(/Before.*after/s)
  await expect(page.getByRole('article').locator('script, [onerror]')).toHaveCount(0)
  expect(await page.evaluate(() => 'hacked' in window)).toBe(false)
})

test('a chat can be renamed and deleted', async ({ page }) => {
  await send(page, 'Temporary chat')
  await expect(page.getByRole('article')).toContainText('You said:')
  await page.getByRole('button', { name: 'Rename' }).click()
  await page.getByRole('dialog').getByLabel('Name').fill('Better name')
  await page.getByRole('dialog').getByRole('button', { name: 'Save' }).click()
  const link = page.getByRole('navigation', { name: 'Chats' }).getByRole('link', { name: 'Better name' })
  await expect(link).toBeVisible()
  page.once('dialog', (confirm) => confirm.accept())
  await page.getByRole('button', { name: 'Delete' }).click()
  await expect(link).toBeHidden()
  await expect(page).toHaveURL(/\/tools\/chat$/)
})
