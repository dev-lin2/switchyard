import { readFile } from 'node:fs/promises'
import { expect, test } from '@playwright/test'

const page_ = (id: number) => `${id} 0 obj <</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]>> endobj\n`
const pdf = {
  name: 'invoice.pdf',
  mimeType: 'application/pdf',
  buffer: Buffer.from(`%PDF-1.4\n1 0 obj <</Type/Catalog/Pages 2 0 R>> endobj\n2 0 obj <</Type/Pages/Kids[3 0 R 4 0 R]/Count 2>> endobj\n${page_(3)}${page_(4)}trailer <</Root 1 0 R>>\n%%EOF`),
}
test.beforeEach(({ page }) => page.goto('/tools/image-to-text'))

test('every page of a PDF is read and can be downloaded', async ({ page }) => {
  const extract = page.getByRole('button', { name: 'Extract text' })
  await expect(extract).toBeDisabled()
  await page.locator('input[type=file]').setInputFiles(pdf)
  await extract.click()
  await expect(page.getByText('Finished. Read 2 of 2 pages')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Page 2' })).toBeVisible()
  await expect(page.getByText('INVOICE 1042')).toHaveCount(2)

  const downloading = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Download as text' }).click()
  const download = await downloading
  expect(download.suggestedFilename()).toBe('invoice.txt')
  expect(await readFile(await download.path(), 'utf8')).toBe('INVOICE 1042\nTotal 179.85\n\nINVOICE 1042\nTotal 179.85')
})

test('unsuitable and damaged files are explained', async ({ page }) => {
  const input = page.locator('input[type=file]')
  await input.setInputFiles({ name: 'notes.docx', mimeType: 'application/msword', buffer: Buffer.from('x') })
  await expect(page.getByRole('alert')).toContainText('Choose a PDF or a picture')
  await expect(page.getByRole('button', { name: 'Extract text' })).toBeDisabled()
  await input.setInputFiles({ name: 'broken.png', mimeType: 'image/png', buffer: Buffer.from('not a picture') })
  await page.getByRole('button', { name: 'Extract text' }).click()
  await expect(page.getByRole('alert')).toContainText('Send a PDF, PNG')
})

test('a PDF made on a computer is instant, unless images are asked for', async ({ page }) => {
  const maker = await page.context().newPage()
  await maker.setContent('<h1>Quarterly report</h1><p>Revenue grew to 1,250.00 in March.</p>')
  const report = { name: 'report.pdf', mimeType: 'application/pdf', buffer: await maker.pdf() }
  await maker.close()
  await page.locator('input[type=file]').setInputFiles(report)
  await page.getByRole('button', { name: 'Extract text' }).click()
  await expect(page.getByText('Text taken from the PDF')).toBeVisible()
  await expect(page.getByRole('article')).toContainText('Revenue grew to 1,250.00 in March.')
  await page.getByLabel('Read PDF pages as images').check()
  await page.getByRole('button', { name: 'Extract text' }).click()
  await expect(page.getByText('Read by test-ocr')).toBeVisible()
})
