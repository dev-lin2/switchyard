import type { Page } from '@playwright/test'

// Exist only in the test database, which is created for each run.
export const admin = { email: 'admin@example.com', password: 'only-for-browser-tests' }
export const signedIn = 'test-results/signed-in.json'

export async function signIn(page: Page, user = admin) {
  await page.goto('/login')
  await page.getByLabel('Email').fill(user.email)
  await page.getByLabel('Password').fill(user.password)
  await page.getByRole('button', { name: 'Sign in' }).click()
}
