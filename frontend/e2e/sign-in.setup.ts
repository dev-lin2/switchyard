import { expect, test } from '@playwright/test'
import { signedIn, signIn } from './helpers'

test('sign in once for the other tests', async ({ page }) => {
  await signIn(page)
  await expect(page.getByRole('heading', { name: 'Overview' })).toBeVisible()
  await page.context().storageState({ path: signedIn })
})
