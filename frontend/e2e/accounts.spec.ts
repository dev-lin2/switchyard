import { expect, test } from '@playwright/test'
import { admin, signIn } from './helpers'

test.describe('signed out', () => {
  test.use({ storageState: { cookies: [], origins: [] } })

  test('pages need a sign-in, and a wrong password is explained', async ({ page }) => {
    await page.goto('/logs')
    await expect(page).toHaveURL(/\/login$/)
    await signIn(page, { ...admin, password: 'not-the-password' })
    await expect(page.getByRole('alert')).toBeVisible()
    await expect(page).toHaveURL(/\/login$/)
  })

  test('signing out ends the session', async ({ page }) => {
    await signIn(page)
    await page.getByRole('button', { name: 'Sign out' }).click()
    await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible()
    await page.goto('/')
    await expect(page).toHaveURL(/\/login$/)
  })
})

test('a new viewer can use the tools but not change settings', async ({ page, browser }) => {
  const viewer = { email: 'viewer@example.com', password: 'only-for-browser-tests-2' }
  await page.goto('/access?tab=people')
  await page.getByRole('button', { name: 'Add person' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('Email').fill(viewer.email)
  await dialog.getByLabel('Password').fill(viewer.password)
  await dialog.getByRole('button', { name: 'Add person' }).click()
  await expect(page.getByRole('cell', { name: viewer.email })).toBeVisible()

  const context = await browser.newContext({ storageState: { cookies: [], origins: [] } })
  const theirs = await context.newPage()
  await signIn(theirs, viewer)
  const menu = theirs.getByRole('navigation', { name: 'Main' })
  await expect(menu.getByRole('link', { name: 'Chat' })).toBeVisible()
  await expect(menu.getByRole('link', { name: 'Access' })).toBeHidden()
  await theirs.goto('/access')
  await expect(theirs.getByRole('heading', { name: 'Overview' })).toBeVisible()
  await theirs.goto('/endpoints?tab=models')
  await expect(theirs.getByRole('cell', { name: 'test-chat' })).toBeVisible()
  await expect(theirs.getByRole('button', { name: 'Add model' })).toBeHidden()
  await context.close()
})
