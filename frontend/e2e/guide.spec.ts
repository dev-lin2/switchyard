import { expect, test } from '@playwright/test'

test.describe('signed out', () => {
  test.use({ storageState: { cookies: [], origins: [] } })

  test('the guide opens from the sign-in page, and search finds a page', async ({ page }) => {
    await page.goto('/login')
    const opened = page.waitForEvent('popup')
    await page.getByRole('link', { name: 'Read the guide' }).click()
    const guide = await opened
    await expect(guide.getByRole('heading', { name: 'What Switchyard does' })).toBeVisible()
    await guide.getByRole('button', { name: 'Search' }).click()
    await guide.getByRole('searchbox').fill('chatbox')
    await guide.getByRole('option', { name: /Chatbox/ }).first().click()
    await expect(guide).toHaveURL(/\/guide\/connect\/chatbox\.html/)
  })

  test('examples show the address people really use', async ({ page, baseURL }) => {
    await page.goto('/guide/connect/chatbox.html')
    await expect(page.getByRole('cell', { name: baseURL!, exact: true })).toBeVisible()
    await page.getByRole('link', { name: 'Your own code' }).first().click()  // Changes page without reloading.
    await expect(page.getByRole('heading', { name: 'Your own code' })).toBeVisible()
    await expect(page.locator('.vp-doc')).toContainText(`curl ${baseURL}/v1/models`)
    await expect(page.locator('.vp-doc')).not.toContainText('localhost:8000')
  })

  test('the API reference opens, and a missing page says so', async ({ page }) => {
    await page.goto('/guide')
    await expect(page.getByRole('link', { name: 'API reference' }).first()).toHaveAttribute('href', '/docs')
    const missing = await page.goto('/guide/no-such-page.html')
    expect(missing!.status()).toBe(404)
    await expect(page.getByText('PAGE NOT FOUND')).toBeVisible()
  })
})

test('the guide is in the sidebar', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('link', { name: 'Guide' })).toHaveAttribute('href', '/guide/')
  const reply = await page.request.get('/guide/')
  expect(reply.headers()['cache-control']).toBe('no-cache')
})
