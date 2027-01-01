import { expect, test } from '@playwright/test'

test('an installed model can be added and given a task', async ({ page }) => {
  await page.goto('/endpoints?tab=models')
  await page.getByRole('button', { name: 'Add model' }).click()
  const dialog = page.getByRole('dialog')
  const choice = dialog.getByRole('combobox', { name: /^Model/ })
  await expect(choice.locator('option:enabled')).toHaveText(['brand-new'])  // The others are already added.
  await choice.selectOption('brand-new')
  await dialog.getByRole('button', { name: 'Save' }).click()
  await expect(page.getByRole('cell', { name: 'brand-new' })).toBeVisible()

  await page.getByRole('navigation', { name: 'Endpoints' }).getByRole('link', { name: 'Tasks' }).click()
  await page.getByRole('row', { name: /Coding/ }).getByRole('button', { name: 'Edit' }).click()
  await dialog.getByLabel('Model').selectOption('brand-new')
  await dialog.getByLabel('Accept requests').check()
  await dialog.getByRole('button', { name: 'Save' }).click()
  await expect(page.getByRole('row', { name: /Coding/ })).toContainText('Active')

  await page.goto('/')
  await expect(page.getByRole('link', { name: /Coding Ready.*answered by brand-new/ })).toBeVisible()
})

test('context length is chosen from a list, and an unusual saved size is kept', async ({ page }) => {
  const headers = { 'X-Requested-With': 'test' }
  const [server] = await (await page.request.get('/api/providers')).json()
  const made = await page.request.post('/api/models', { headers, data: { provider_id: server.id, name: 'odd-size', num_ctx: 12000 } })
  expect(made.ok()).toBe(true)
  await page.goto('/endpoints?tab=models')
  const row = page.getByRole('row', { name: /odd-size/ })
  await row.getByRole('button', { name: 'Edit' }).click()
  const length = page.getByRole('dialog').getByLabel('Context length')
  await expect(length).toHaveValue('12000')
  await length.selectOption('16384')
  await page.getByRole('dialog').getByRole('button', { name: 'Save' }).click()
  await expect(row).toContainText('16,384')
})

test('a new API key works, is shown once, and stops when revoked', async ({ page, playwright, baseURL }) => {
  // As on http://server:port, where browsers leave navigator.clipboard out.
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'clipboard', { value: undefined })
    document.addEventListener('copy', () => { (window as any).copied = getSelection()!.toString() })
  })
  await page.goto('/access')
  await page.getByRole('button', { name: 'Create API key' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('App name').fill('browser-test')
  await dialog.getByRole('button', { name: 'Create API key' }).click()
  const key = await page.getByText(/^swyd_\S{30,}$/).textContent()
  await page.getByRole('button', { name: 'Copy', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Copied' })).toBeVisible()
  expect(await page.evaluate(() => (window as any).copied)).toBe(key)

  const app = await playwright.request.newContext({ baseURL, storageState: { cookies: [], origins: [] }, extraHTTPHeaders: { Authorization: `Bearer ${key}` } })
  expect((await app.get('/v1/models')).status()).toBe(200)
  await app.post('/v1/chat/completions', { data: { messages: [{ role: 'user', content: 'Hi' }] } })
  await page.reload()
  await expect(page.getByRole('row', { name: /browser-test/ })).toBeVisible()
  await expect(page.getByText(key!)).toBeHidden()

  await page.goto('/logs')
  await page.getByLabel('App').selectOption('browser-test')
  await expect(page.getByRole('row', { name: /browser-test/ })).toHaveCount(1)
  await page.getByLabel('Result').selectOption('problem')
  await expect(page.getByRole('heading', { name: 'No requests match' })).toBeVisible()

  await page.goto('/access')
  page.once('dialog', (confirm) => confirm.accept())
  await page.getByRole('row', { name: /browser-test/ }).getByRole('button', { name: 'Revoke' }).click()
  await expect(page.getByRole('row', { name: /browser-test/ })).toContainText('Revoked')
  expect((await app.get('/v1/models')).status()).toBe(401)
  await app.dispose()
})

test('the chosen theme is remembered', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: /Change to: Light/ }).click()
  await page.getByRole('button', { name: /Change to: Dark/ }).click()
  await page.reload()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  await expect(page.locator('body')).toHaveCSS('background-color', 'rgb(14, 25, 32)')
})

test('the menu works on a phone', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 800 })
  await page.goto('/')
  const link = page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Request logs' })
  await expect(link).toBeHidden()
  await page.getByRole('button', { name: 'Menu' }).click()
  await link.click()
  await expect(page.getByRole('heading', { name: 'Request logs' })).toBeVisible()
  await expect(link).toBeHidden()  // It closes after a choice.
})
